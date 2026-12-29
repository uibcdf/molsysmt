"""Use explicit AMBER molecule blocks before selecting a native inventory."""

from pathlib import Path

import numpy as np
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import FileContentError, NotWithThisFormError

pytest.importorskip("openmm")


@pytest.fixture()
def source(tmp_path):
    # Give the first solvent group an unrecognized label, leaving every
    # atom, bond, residue pointer and molecule count in the source intact.
    original = Path(msm.systems["pentalanine"]["pentalanine.prmtop"]).read_text()
    labels = "ACE ALA ALA ALA ALA ALA NME WAT WAT"
    assert original.count(labels) == 1
    path = tmp_path / "unknown.prmtop"
    path.write_text(original.replace(labels, labels.replace("WAT", "UNK", 1)))
    return str(path)


@pytest.fixture(params=["file", "reader"])
def item(request, source):
    if request.param == "file":
        return source
    return msm.convert(source, to_form="openmm.AmberPrmtopFile")


@pytest.mark.parametrize("target", ["molsysmt.MolSys", "molsysmt.Topology"])
def test_declared_owners_survive_ambiguous_group_labels_and_selection(item, target):
    full = msm.convert(item, to_form=target)
    expected = np.repeat(np.arange(1716), [62] + [3] * 1715)
    np.testing.assert_array_equal(
        msm.get(full, element="atom", molecule_index=True), expected
    )
    assert msm.select(full, 'group_name=="UNK"') == [62, 63, 64]
    assert msm.select(full, 'molecule_type=="peptide"') == list(range(62))
    assert msm.get(full, n_chains=True) == 1
    subset = msm.convert(item, to_form=target, selection=[61, 62, 64, 65])
    assert msm.get(subset, element="atom", molecule_index=True) == [0, 1, 1, 2]
    assert msm.get(subset, element="atom", molecule_type=True) == [
        "peptide",
        "unknown",
        "unknown",
        "water",
    ]


def test_get_and_iteration_expose_the_same_boundaries(item, monkeypatch):
    from molsysmt.form.openmm_AmberPrmtopFile import _inventory

    selection = [65, 62, 61, 64, 62]
    assert msm.get(item, element="atom", selection=selection, molecule_index=True) == [
        2,
        1,
        0,
        1,
        1,
    ]
    calls = []
    read = _inventory.read_inventory

    def observe(reader, atom_indices):
        calls.append(reader)
        return read(reader, atom_indices)

    monkeypatch.setattr(_inventory, "read_inventory", observe)
    rows = msm.Iterator(
        item,
        selection=selection,
        element="atom",
        chunk=3,
        atom_index=True,
        molecule_index=True,
        output_type="dictionary",
    )
    assert list(rows) == [
        {"atom_index": [65, 62, 61], "molecule_index": [2, 1, 0]},
        {"atom_index": [64, 62], "molecule_index": [1, 1]},
    ]
    assert len(calls) == 1
    with pytest.raises(NotWithThisFormError):
        msm.set(item, element="atom", selection=[62], atom_name=["Edited"])


def test_trajectory_companion_preserves_inventory_and_source_position_order(
    source, tmp_path
):
    mdtraj = pytest.importorskip("mdtraj")
    path = str(tmp_path / "two.dcd")
    xyz = np.arange(2 * 5207 * 3, dtype=np.float32).reshape(2, 5207, 3) / 1000
    with mdtraj.formats.DCDTrajectoryFile(path, mode="w") as stream:
        stream.write(xyz)
    pair = [source, path]
    assert msm.get(pair, n_molecules=True) == 1716
    assert msm.select(pair, 'group_name=="UNK"') == [62, 63, 64]
    atoms = [61, 62, 64, 65]
    assert msm.get(pair, element="atom", selection=atoms, molecule_index=True) == [
        0,
        1,
        1,
        2,
    ]
    native = msm.convert(pair, to_form="molsysmt.MolSys")
    assert msm.get(native, n_molecules=True) == 1716
    assert msm.get(native, element="atom", selection=atoms, molecule_index=True) == [
        0,
        1,
        1,
        2,
    ]
    (block,) = msm.Iterator(
        pair, selection=atoms, structure_indices=[1, 0], chunk=2, coordinates=True
    )
    np.testing.assert_allclose(block.magnitude, xyz[::-1, atoms] / 10, atol=1e-6)


def test_declared_blocks_are_independent_of_foreign_chain_and_component_counts(source):
    reader = msm.convert(source, to_form="openmm.AmberPrmtopFile")
    # Two independent components in the same declared block provide an
    # oracle that rebuilding membership from the bond graph cannot satisfy.
    data = reader._prmtop._raw_data
    data["ATOMS_PER_MOLECULE"][2:4] = ["6"]
    data["SOLVENT_POINTERS"][1] = "1715"
    native = msm.convert(reader, to_form="molsysmt.MolSys")
    assert msm.get(native, n_molecules=True) == 1715
    assert msm.get(native, n_chains=True) == 1
    assert msm.get(
        native, element="atom", selection=[65, 68, 71], molecule_index=True
    ) == [2, 2, 3]
    assert msm.get(
        native, element="atom", selection=[65, 68, 71], component_index=True
    ) == [2, 3, 4]


@pytest.mark.parametrize(
    "widths", [["0", "65"], ["-3", "68"], ["x", "3"], ["62", "4"], ["61", "4"], ["65"]]
)
def test_invalid_blocks_fail_even_outside_the_selected_atoms(source, widths):
    reader = msm.convert(source, to_form="openmm.AmberPrmtopFile")
    reader._prmtop._raw_data["ATOMS_PER_MOLECULE"][:2] = widths
    with pytest.raises(FileContentError, match="ATOMS_PER_MOLECULE"):
        msm.convert(reader, to_form="molsysmt.Topology", selection=[65])


@pytest.mark.parametrize("declared", [True, False])
def test_partition_evidence_and_fallback_are_distinct(source, tmp_path, declared):
    recorda = pytest.importorskip("recorda")
    reader = msm.convert(source, to_form="openmm.AmberPrmtopFile")
    if not declared:
        del reader._prmtop._raw_data["ATOMS_PER_MOLECULE"]
        del reader._prmtop._raw_data["SOLVENT_POINTERS"]
    with recorda.session("amber_ownership", path=tmp_path / "journal.jsonl"):
        result, view = msm.convert(reader, selection=[61, 62, 65], return_recorda=True)
    reopened = recorda.inspect_operation(view.journal_path, view.operation_id)
    (leg,) = reopened.operations[0]["outputs"]["conversion_path"]
    assert leg["amber_molecule_partition"] == {
        "membership": "ATOMS_PER_MOLECULE" if declared else "native_group_inference",
        "n_declared_molecules": 1716 if declared else None,
        "n_source_atoms": 5207,
        "n_selected_atoms": 3,
        "n_selected_molecules": 3 if declared else msm.get(result, n_molecules=True),
    }
    if not declared:
        fallback = msm.convert(reader.topology, selection=[61, 62, 65])
        for key in ["molecule_index", "molecule_type"]:
            assert msm.get(result, element="atom", **{key: True}) == msm.get(
                fallback, element="atom", **{key: True}
            )
