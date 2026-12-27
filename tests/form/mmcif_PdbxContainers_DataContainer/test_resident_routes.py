"""Check parsed mmCIF projections independently of the file readers."""

from copy import deepcopy
from pathlib import Path

import numpy as np
import pytest
from mmcif.api.DataCategory import DataCategory

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import (
    FormatError,
    MolecularSystemMismatchWarning,
    NotImplementedMethodError,
    NotWithThisFormError,
    StructuralInconsistencyError,
)

from .test_declared_covalent_links import source_with_link
from .test_structure_ids import source_with_labels

FORM = "mmcif.PdbxContainers.DataContainer"
EDGES = {
    (FORM, target)
    for target in (
        FORM,
        "molsysmt.MolSys",
        "molsysmt.Structures",
        "molsysmt.Topology",
        "molsysmt.MolecularMechanics",
        "openmm.Topology",
        "string:pdb_id",
        "string:pdb_text",
        "file:pdb",
    )
}


@pytest.fixture
def parsed():
    item = source_with_link(models=2)
    item.append(DataCategory("entry", attributeNameList=["id"], rowList=[["1VII"]]))
    item.append(
        DataCategory(
            "cell",
            attributeNameList=[
                "length_a",
                "length_b",
                "length_c",
                "angle_alpha",
                "angle_beta",
                "angle_gamma",
            ],
            rowList=[["20", "30", "40", "90", "90", "90"]],
        )
    )
    return item


@pytest.mark.parametrize("source,target", sorted(EDGES))
@pytest.mark.parametrize("route", ["direct", "public"])
def test_parsed_conversion(parsed, source, target, route, tmp_path):
    from tests.conversion_truth.test_declared_native_edges import _execute_direct

    if target == "openmm.Topology":
        pytest.importorskip("openmm")
    before = deepcopy(parsed.getObj("atom_site").data)
    options = {}
    if target == "file:pdb":
        options["output_filename"] = str(tmp_path / "copy.pdb")
    if target not in {FORM, "string:pdb_id", "molsysmt.Topology"}:
        options["structure_indices"] = [1, 0]
    if route == "direct":
        result = _execute_direct(source, target, parsed, **options)
    else:
        result = msm.convert(parsed, to_form=target, **options)
    assert msm.get_form(result) == target
    if target == FORM:
        assert result is not parsed
        assert result.getObj("atom_site").data == before
        result.getObj("atom_site").setValue("999", "id", 0)
    elif target == "string:pdb_id":
        assert result == "1VII"
    elif target == "openmm.Topology":
        assert [(a.name, a.id) for a in result.atoms()] == [("C1", "1"), ("O1", "2")]
        assert [(a.index, b.index) for a, b in result.bonds()] == [(0, 1)]
        from openmm import unit

        np.testing.assert_allclose(
            result.getUnitCellDimensions().value_in_unit(unit.nanometer), [2, 3, 4]
        )
    elif target == "molsysmt.Topology":
        assert result.atoms.atom_name.tolist() == ["C1", "O1"]
        assert result.atoms.atom_id.tolist() == ["1", "2"]
    elif target == "molsysmt.MolecularMechanics":
        assert result.n_parameter_sets == 0
    elif target in {"file:pdb", "string:pdb_text"}:
        text = Path(result).read_text() if target == "file:pdb" else result
        sites = [
            line for line in text.splitlines() if line.startswith(("ATOM  ", "HETATM"))
        ]
        assert [line[12:16].strip() for line in sites] == ["C1", "O1"] * 2
        assert [float(line[30:38]) for line in sites] == [20, 21, 10, 11]
        loaded = msm.convert(result, to_form="molsysmt.Structures")
        assert loaded.coordinates.shape == (2, 2, 3)
    else:
        series = result if target == "molsysmt.Structures" else result.structures
        assert list(series.structure_id) == ["2", "1"]
        np.testing.assert_allclose(
            puw.get_value(series.coordinates, to_unit="nm")[:, :, 0],
            [[2, 2.1], [1, 1.1]],
        )
        if target == "molsysmt.MolSys":
            assert msm.get(result, bonded_atom_pairs=True) == [[0, 1]]
    assert parsed.getObj("atom_site").data == before


def test_container_identity_and_missing_identifier(parsed):
    assert msm.convert(parsed, to_form=FORM, copy_if_all=False) is parsed
    with pytest.raises(NotImplementedMethodError):
        msm.convert(parsed, to_form=FORM, selection=[0])
    with pytest.raises(FormatError, match="entry"):
        msm.convert(source_with_link(), to_form="string:pdb_id")


def test_structural_projection_and_inventory_access(parsed):
    ordered = msm.convert(
        parsed,
        to_form="molsysmt.Structures",
        selection=[1, 0, 1],
        structure_indices=[1, 0, 1],
    )
    np.testing.assert_allclose(
        puw.get_value(ordered.coordinates, to_unit="angstrom")[:, :, 0],
        [[21, 20, 21], [11, 10, 11], [21, 20, 21]],
    )
    blocks = list(
        msm.Iterator(
            parsed,
            element="atom",
            selection=[1, 0, 1],
            atom_name=True,
            atom_id=True,
            output_type="dictionary",
            chunk=2,
        )
    )
    assert blocks == [
        {"atom_name": ["O1", "C1"], "atom_id": ["2", "1"]},
        {"atom_name": ["O1"], "atom_id": ["2"]},
    ]
    assert list(msm.Iterator(parsed, selection=[], atom_name=True)) == []
    with pytest.raises(NotWithThisFormError):
        msm.set(parsed, element="atom", selection=[0], atom_name=["C2"])
    with pytest.raises(NotWithThisFormError):
        msm.set(parsed, coordinates=puw.quantity(np.zeros((2, 2, 3)), "nm"))
    assert parsed.getObj("atom_site").getValue("auth_atom_id", 0) == "C1"
    assert float(parsed.getObj("atom_site").getValue("Cartn_x", 0)) == 10


def test_iterate_aligned_observations():
    source = source_with_labels(["017", "2", "51"])
    blocks = list(
        msm.Iterator(
            source,
            selection=[1, 0],
            structure_indices=[2, 0, 1, 0, 2],
            step=2,
            chunk=2,
            coordinates=True,
            structure_id=True,
            occupancy=True,
            output_type="dictionary",
        )
    )
    assert [list(b["structure_id"]) for b in blocks] == [["51", "017"], ["51"]]
    actual = np.concatenate(
        [puw.get_value(b["coordinates"], to_unit="angstrom") for b in blocks]
    )
    np.testing.assert_allclose(actual[:, :, 0], [[31, 30], [11, 10], [31, 30]])
    np.testing.assert_allclose(blocks[0]["occupancy"], [[1, 0.8], [1, 0.8]])
    assert list(msm.Iterator(source, structure_indices=[], coordinates=True)) == []


@pytest.mark.parametrize(
    "target",
    [
        "molsysmt.Structures",
        "molsysmt.MolecularMechanics",
        "file:pdb",
        "string:pdb_text",
        "openmm.Topology",
    ],
)
def test_refuse_incompatible_inventories_before_publishing(target, tmp_path):
    if target == "openmm.Topology":
        pytest.importorskip("openmm")
    source = source_with_labels(["5", "17"])
    for name in ("auth_atom_id", "label_atom_id"):
        source.getObj("atom_site").setValue("O2", name, 3)
    path = tmp_path / "protected.pdb"
    path.write_text("original")
    with (
        pytest.warns(MolecularSystemMismatchWarning),
        pytest.raises(StructuralInconsistencyError, match="different atom inventories"),
    ):
        msm.convert(source, to_form=path if target == "file:pdb" else target)
    assert path.read_text() == "original"


def test_openmm_selected_chemistry_and_recorda(parsed, tmp_path):
    pytest.importorskip("openmm")
    recorda = pytest.importorskip("recorda")
    atoms = parsed.getObj("atom_site")
    atoms.setValue("0", "pdbx_formal_charge", 0)
    atoms.setValue("+1", "pdbx_formal_charge", 2)
    with pytest.raises(StructuralInconsistencyError, match="multiple chemical states"):
        msm.convert(parsed, to_form="openmm.Topology")
    with recorda.session("cif_openmm", path=tmp_path / "chemistry.jsonl"):
        top, view = msm.convert(
            parsed,
            to_form="openmm.Topology",
            structure_indices=[1, 1],
            return_recorda=True,
        )
    assert next(top.atoms()).formalCharge == 1
    assert top.getNumBonds() == 1
    assert recorda.inspect_operation(view.journal_path, view.operation_id) == view
    (leg,) = view.operations[0]["outputs"]["conversion_path"]
    assert leg["chemical_state_projection"]["chemical_state_index"] == 1


def test_distinct_chains_cannot_share_a_model_axis():
    from .test_primary_occupancy import _container

    source = _container([[1.0, 1.0]] * 2)
    source.getObj("struct_asym").append(["B", "1"])
    for index in (2, 3):
        for column in ("label_asym_id", "auth_asym_id"):
            source.getObj("atom_site").setValue("B", column, index)
    with pytest.warns(MolecularSystemMismatchWarning):
        separate = msm.convert(source, get_missing_bonds=False)
    assert [system.topology.chains.chain_id.tolist() for system in separate] == [
        ["A"],
        ["B"],
    ]
    with pytest.warns(MolecularSystemMismatchWarning):
        model = msm.convert(
            source, to_form="molsysmt.Structures", structure_indices=[1]
        )
    np.testing.assert_allclose(
        puw.get_value(model.coordinates, to_unit="angstrom")[0, :, 0], [20, 21]
    )


@pytest.mark.parametrize("api", ["direct", "public"])
def test_openmm_honors_explicit_only_connectivity(parsed, api, monkeypatch):
    pytest.importorskip("openmm")
    from tests.conversion_truth.test_declared_native_edges import _execute_direct

    def no_inference(*args, **kwargs):
        pytest.fail("Explicit-only projection attempted to infer missing bonds.")

    monkeypatch.setattr(msm.build, "get_missing_bonds", no_inference)
    monkeypatch.setattr(msm.element.group, "get_bonded_atom_pairs", no_inference)
    if api == "direct":
        result = _execute_direct(
            FORM, "openmm.Topology", parsed, get_missing_bonds=False
        )
    else:
        result, report = msm.convert(
            parsed,
            to_form="openmm.Topology",
            get_missing_bonds=False,
            return_report=True,
        )
        assert "bond_evidence" in {issue.attribute for issue in report.issues}
    assert [(a.name, b.name) for a, b in result.bonds()] == [("C1", "O1")]
