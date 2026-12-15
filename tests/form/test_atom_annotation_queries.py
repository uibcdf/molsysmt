"""Cross-check resident and stored annotations on their original axes."""

from pathlib import Path

import h5py
import numpy as np
import pytest

import molsysmt as msm
from molsysmt.form.molsysmt_MolSys.to_file_h5msm import to_file_h5msm as write_legacy

CHARGES = [0, 1, None, -1, None]
AROMATIC = [False, True, None, True, None]
XYZ = np.arange(15, dtype=float).reshape(1, 5, 3) / 10
SELECTED = [3, 4, 1, 3, 0]


def sample():
    builder = msm.MolSysBuilder()
    atoms = [
        builder.add_atom(atom_name="C" + str(i), atom_type="C", atom_id=str(10 + i))
        for i in range(5)
    ]
    for i, part in enumerate((atoms[:2], atoms[2:])):
        group = builder.add_group(part, group_id=str(i + 1), group_name="LIG")
        builder.add_chain([group], chain_id="AB"[i])
    builder.add_bond(0, 1, bond_order=1)
    builder.add_bond(1, 3, bond_order=2)
    builder.add_bond(2, 3)
    builder.set_coordinates(msm.pyunitwizard.quantity(XYZ.copy(), "nm"))
    system = builder.build()
    msm.set(system, element="atom", formal_charge=CHARGES, atom_is_aromatic=AROMATIC)
    return system


def check_atoms(item, *, coordinates=True, native=False):
    assert msm.get(item, formal_charge=True) == CHARGES
    assert msm.has_attribute(item, "formal_charge")
    assert "formal_charge" in msm.get_attributes(item)
    values = {
        "formal_charge": [-1, None, 1, -1, 0],
        "bond_index": [[1, 2], [], [0, 1], [1, 2], [0]],
        "inner_bond_index": [[1], [], [0, 1], [1], [0]],
        "bonded_atoms": [[1, 2], [], [0, 3], [1, 2], [1]],
        "inner_bonded_atoms": [[1], [], [0, 3], [1], [1]],
        "inner_bonded_atom_pairs": [[0, 1], [1, 3]],
    }
    if native:
        values["atom_is_aromatic"] = [True, None, True, True, False]
    else:
        assert not msm.has_attribute(item, "atom_is_aromatic")
        assert msm.get(item, element="atom", atom_is_aromatic=True) is None
    for key, expected in values.items():
        assert (
            msm.get(item, element="atom", selection=SELECTED, **{key: True}) == expected
        )
        assert msm.get(item, element="atom", selection=[], **{key: True}) == []
    fields = dict.fromkeys(values, True)
    if coordinates:
        fields["coordinates"] = True
    result = msm.get(
        item, element="atom", selection=SELECTED, output_type="dictionary", **fields
    )
    if coordinates:
        np.testing.assert_allclose(
            msm.pyunitwizard.get_value(result.pop("coordinates"), to_unit="nm"),
            XYZ[:, SELECTED],
            rtol=1e-6,
            atol=1e-8,
        )
    assert result == values


@pytest.mark.parametrize(
    "form",
    [
        "openmm.Topology",
        "openmm.Modeller",
        "pdbfixer.PDBFixer",
        "mdtraj.Topology",
        "mdtraj.Trajectory",
    ],
)
def test_live_topology_annotations(form):
    pytest.importorskip(form.split(".")[0])
    item = msm.convert(sample(), to_form=form)
    topology = getattr(item, "topology", item)
    md = form.startswith("mdtraj.")
    atoms = list(topology.atoms if md else topology.atoms())
    key = "formal_charge" if md else "formalCharge"
    check_atoms(item, coordinates=not form.endswith("Topology"))
    assert [getattr(atom, key) for atom in atoms] == CHARGES
    # The external label and integer order are independent evidence.
    assert msm.get(item, element="bond", bond_is_aromatic=True) == [False, False, None]
    assert msm.get(
        item,
        element="bond",
        selection=[2, 0, 2],
        bond_order=True,
        bond_is_aromatic=True,
    ) == [[None, 1, None], [None, False, None]]
    recovered = msm.convert(topology, to_form="molsysmt.MolSys")
    assert msm.get(recovered, element="bond", bond_is_aromatic=True) == [
        False,
        False,
        None,
    ]
    for atom in atoms:
        setattr(atom, key, None)
    assert not msm.has_attribute(item, "formal_charge")
    assert "formal_charge" not in msm.get_attributes(item)
    assert msm.has_attribute(item, "formal_charge", include_none=True)
    assert msm.get(item, formal_charge=True) == [None] * 5
    setattr(atoms[0], key, 0)
    assert msm.has_attribute(item, "formal_charge")
    assert msm.get(item, element="atom", selection=[0, 1, 0], formal_charge=True) == [
        0,
        None,
        0,
    ]


@pytest.mark.parametrize("form", ["openmm.Topology", "mdtraj.Topology"])
def test_unlabelled_bond_is_unknown(form):
    pytest.importorskip(form.split(".")[0])
    system = sample()
    msm.set(system, element="bond", bond_order=[None] * 3)
    item = msm.convert(system, to_form=form)
    for field in ("bond_order", "bond_type", "bond_is_aromatic"):
        assert msm.has_attribute(item, field, include_none=True)
        assert not msm.has_attribute(item, field)
        assert msm.get(item, element="bond", **{field: True}) == [None] * 3


@pytest.mark.parametrize("version", ["resident", "1.0", "0.4"])
def test_native_and_stored_atom_axes(version, tmp_path):
    system = sample()
    annotations = {
        "isotope": [13, 12, None, 13, None],
        "n_unpaired_electrons": [0, 1, None, 0, None],
        "n_explicit_hydrogens": [1, None, 0, 0, None],
        "n_implicit_hydrogens": [0, 1, 0, 2, None],
        "allows_implicit_hydrogens": [False, True, False, False, None],
        "atom_stereochemistry": ["R", None, None, "S", None],
    }
    msm.set(system, element="atom", **annotations)
    path = tmp_path / "stored.h5msm"
    if version == "0.4":
        write_legacy(system, output_filename=path)
    elif version == "1.0":
        msm.convert(system, to_form="file:h5msm", output_filename=str(path))
    sources = [system if version == "resident" else path]
    if version == "0.4":
        sources.append(msm.convert(path, to_form="molsysmt.H5MSMFileHandler"))
    try:
        for source in sources:
            check_atoms(source, native=True)
            columns = {
                **annotations,
                "atom_id": ["10", "11", "12", "13", "14"],
                "atom_name": ["C0", "C1", "C2", "C3", "C4"],
                "atom_type": ["C"] * 5,
                "group_index": [0, 0, 1, 1, 1],
                "component_index": [0, 0, 0, 0, 1],
                "chain_index": [0, 0, 1, 1, 1],
            }
            read = msm.get(
                source,
                element="atom",
                selection=SELECTED,
                output_type="dictionary",
                **dict.fromkeys(columns, True),
            )
            assert read == {
                name: [values[i] for i in SELECTED] for name, values in columns.items()
            }
            for key in (
                "isotope",
                "atom_id",
                "atom_name",
                "atom_type",
                "group_index",
                "component_index",
                "chain_index",
            ):
                assert (
                    msm.get(source, element="atom", selection=[], **{key: True}) == []
                )
            for element in ("group", "chain"):
                fields = dict(
                    bond_index=True,
                    inner_bonded_atom_pairs=True,
                    n_inner_bonds=True,
                    bond_order=True,
                )
                assert msm.get(
                    source, element=element, selection=[1, 0, 1], **fields
                ) == [
                    [[1, 2], [0, 1], [1, 2]],
                    [[[2, 3]], [[0, 1]], [[2, 3]]],
                    [1, 1, 1],
                    [[2, None], [1, 2], [2, None]],
                ]
                assert msm.get(source, element=element, selection=[], **fields) == [
                    [],
                    [],
                    [],
                    [],
                ]
            assert msm.get(
                source,
                element="bond",
                selection=[2, 0, 2],
                bonded_atom_pairs=True,
                bond_order=True,
            ) == [[[2, 3], [0, 1], [2, 3]], [None, 1, None]]
    finally:
        if version == "0.4":
            sources[-1].close()


def test_legacy_v03_stored_edges_and_empty_parent(tmp_path):
    path = tmp_path / "v03.h5msm"
    path.write_bytes(
        (
            Path(__file__).parent / "file_h5msm/data/alanine_dipeptide_v03.h5msm"
        ).read_bytes()
    )
    with h5py.File(path, "r+") as handle:
        # Retain the declared group axis, with no atom in its middle row.
        handle["topology/atoms/group_index"][6:16] = 2
    handler = msm.convert(path, to_form="molsysmt.H5MSMFileHandler")
    try:
        for source in (path, handler):
            assert msm.get(source, element="group", atom_index=True) == [
                list(range(6)),
                [],
                list(range(6, 22)),
            ]
            assert msm.get(source, element="group", n_inner_bonds=True) == [5, 0, 15]
            assert msm.get(
                source, element="group", selection=[1, 0, 1], inner_bond_index=True
            ) == [[], [0, 1, 2, 3, 4], []]
            assert msm.get(
                source, element="bond", selection=[2, 0, 2], bonded_atom_pairs=True
            ) == [[1, 3], [0, 1], [1, 3]]
    finally:
        handler.close()


@pytest.mark.parametrize("level", ["chain", "component", "entity", "molecule", "group"])
def test_legacy_parent_labels_match_stored_positions(level):
    from tests.legacy_h5msm import legacy_h5msm_path

    path = legacy_h5msm_path("1brs.h5msm")
    handler = msm.convert(path, to_form="molsysmt.H5MSMFileHandler")
    try:
        name = "entities" if level == "entity" else level + "s"
        data = handler.file["topology"][name]
        for field in ["id", "name", "type"]:
            key = f"{level}_{field}"
            labels = data[key].asstr()[:]
            for selected in ([2, 0, 2], []):
                assert msm.get(
                    handler, element=level, selection=selected, **{key: True}
                ) == [labels[i] for i in selected]
    finally:
        handler.close()
