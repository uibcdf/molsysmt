"""Exercise Bio.PDB on independent, asymmetric model and atom axes."""

from io import StringIO

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import (
    NotWithThisFormError,
    StructuralInconsistencyError,
)

FORM = "biopython.PDBStructure"
EDGES = {
    (FORM, "molsysmt.MolSys"),
    (FORM, "molsysmt.Structures"),
    (FORM, "molsysmt.Topology"),
    ("molsysmt.MolSys", FORM),
}

PDB = """MODEL        3
ATOM     12  CA  ALA A  10A     10.000  25.000   0.000  0.00  4.00           C
ATOM      2  N   ALA A  10A     11.000  25.000   0.000  1.00  0.00           N
ATOM     19  O   GLY B  10A     12.000  25.000   0.000  0.20  3.00           O
ENDMDL
MODEL       14
ATOM      2  N   ALA A  10A     21.000  25.000   0.000  1.00  1.00           N
ATOM     12  CA  ALA A  10A     20.000  25.000   0.000  0.50  7.00           C
ATOM     19  O   GLY B  10A     22.000  25.000   0.000  0.40  6.00           O
ENDMDL
END
"""


@pytest.fixture
def parsed():
    parser = pytest.importorskip("Bio.PDB").PDBParser(QUIET=True)
    return parser.get_structure("test", StringIO(PDB))


@pytest.mark.parametrize("source,target", sorted(EDGES))
@pytest.mark.parametrize("route", ["direct", "public"])
def test_model_axis(parsed, source, target, route):
    from tests.conversion_truth.test_declared_native_edges import _execute_direct

    item = parsed if source == FORM else msm.convert(parsed)
    options = {} if target == "molsysmt.Topology" else {"structure_indices": [1, 0, 1]}
    with puw.context(standard_units=["pm", "ps", "radians"]):
        if route == "direct":
            output = _execute_direct(
                source, target, item, atom_indices=[2, 0], **options
            )
        else:
            output = msm.convert(item, to_form=target, selection=[2, 0], **options)
        assert msm.get_form(output) == target
        if target == FORM:
            assert [model.serial_num for model in output] == [14, 3, 14]
            for model in output:
                assert [chain.id for chain in model] == ["A", "B"]
                assert [atom.get_serial_number() for atom in model.get_atoms()] == [
                    12,
                    19,
                ]
            np.testing.assert_allclose(
                [next(model.get_atoms()).coord[0] for model in output], [20, 10, 20]
            )
            output = msm.convert(output)
        if target != "molsysmt.Structures":
            top = output if target == "molsysmt.Topology" else output.topology
            assert top.atoms.atom_id.tolist() == ["12", "19"]
            assert top.groups.group_id.tolist() == ["10A", "10A"]
            assert top.atoms.chain_index.tolist() == [0, 1]
        if target != "molsysmt.Topology":
            series = output if target == "molsysmt.Structures" else output.structures
            assert list(series.structure_id) == ["14", "3", "14"]
            order = [1, 0] if target == "molsysmt.Structures" else [0, 1]
            np.testing.assert_allclose(
                puw.get_value(series.coordinates, to_unit="angstrom")[:, :, 0],
                np.array([[20, 22], [10, 12], [20, 22]])[:, order],
            )
            np.testing.assert_allclose(
                series.occupancy, np.array([[0.5, 0.4], [0, 0.2], [0.5, 0.4]])[:, order]
            )
            np.testing.assert_allclose(
                puw.get_value(series.b_factor, to_unit="angstrom**2"),
                np.array([[7, 6], [4, 3], [7, 6]])[:, order],
            )
    assert [atom.name for atom in parsed[1].get_atoms()] == ["N", "CA", "O"]


@pytest.mark.parametrize("target", ["molsysmt.MolSys", "molsysmt.Structures"])
def test_equal_sizes_do_not_establish_atom_correspondence(parsed, target):
    parsed[1]["B"].id = "Z"
    with pytest.raises(StructuralInconsistencyError):
        msm.convert(parsed, to_form=target)


def test_biopython_reads_and_traversal(parsed):
    assert msm.get(
        parsed, n_atoms=True, n_groups=True, n_chains=True, n_structures=True
    ) == [3, 2, 2, 2]
    assert msm.select(parsed, selection="all") == [0, 1, 2]
    assert list(msm.get(parsed, element="atom", atom_name=True)) == ["CA", "N", "O"]
    assert list(msm.get(parsed, element="atom", group_id=True)) == ["10A"] * 3
    blocks = list(
        msm.Iterator(
            parsed, element="atom", selection=[2, 0, 1], atom_name=True, chunk=2
        )
    )
    assert [list(row) for row in blocks] == [["O", "CA"], ["N"]]
    blocks = list(
        msm.Iterator(
            parsed,
            selection=[2, 0],
            structure_indices=[1, 0, 1],
            coordinates=True,
            occupancy=True,
            structure_id=True,
            output_type="dictionary",
            chunk=2,
        )
    )
    assert [list(row["structure_id"]) for row in blocks] == [["14", "3"], ["14"]]
    np.testing.assert_allclose(blocks[0]["occupancy"], [[0.4, 0.5], [0.2, 0]])
    assert blocks[-1]["coordinates"].shape == (1, 2, 3)
    with pytest.raises(NotWithThisFormError):
        msm.set(parsed, element="atom", selection=[0], atom_name=["ZZ"])
    with pytest.raises(NotWithThisFormError):
        msm.set(parsed, coordinates=puw.quantity(np.zeros((2, 3, 3)), "nm"))
    assert next(parsed.get_atoms()).name == "CA"
    assert next(parsed.get_atoms()).coord[0] == 10
    assert list(msm.Iterator(parsed, structure_indices=[], coordinates=True)) == []


def test_nonmonotone_query_and_model_stride(parsed):
    observed = msm.get(
        parsed,
        selection=[2, 0, 2],
        structure_indices=[1, 0],
        atom_id=True,
        coordinates=True,
        output_type="dictionary",
    )
    assert list(observed["atom_id"]) == ["19", "12", "19"]
    np.testing.assert_allclose(
        puw.get_value(observed["coordinates"], to_unit="angstrom")[:, :, 0],
        [[22, 20, 22], [12, 10, 12]],
    )
    chunks = list(
        msm.Iterator(
            parsed,
            structure_indices=[1, 0, 0, 1, 1],
            step=2,
            chunk=2,
            structure_id=True,
        )
    )
    assert [list(chunk) for chunk in chunks] == [["14", "3"], ["14"]]


def test_label_spelling_and_absence(parsed):
    from molsysmt._private.smonitor import NotCompatibleConversionError

    for atom in parsed.get_atoms():
        atom.serial_number = None
    assert not msm.has_attribute(parsed, "atom_id")
    assert msm.has_attribute(parsed, "atom_id", include_none=True)
    native = msm.convert(parsed)
    native.topology.atoms["atom_id"] = ["003", "C2", "9"]
    native.structures.structure_id = np.asarray(["013", "B"])
    restored = msm.convert(msm.convert(native, to_form=FORM))
    assert restored.topology.atoms.atom_id.tolist() == ["003", "C2", "9"]
    assert list(restored.structures.structure_id) == ["013", "B"]
    native.topology.groups.at[0, "group_id"] = "001A"
    with pytest.raises(NotCompatibleConversionError, match="001A"):
        msm.convert(native, to_form=FORM)


def test_observation_assignment_is_nullable(parsed):
    atoms = list(parsed.get_atoms())
    atoms[1].set_bfactor(None)
    for atom in atoms:
        atom.set_occupancy(None)
    assert not msm.has_attribute(parsed, "occupancy")
    assert msm.has_attribute(parsed, "occupancy", include_none=True)
    assert msm.get(parsed, occupancy=True) is None
    observed = msm.get(parsed, b_factor=True)
    np.testing.assert_allclose(
        puw.get_value(observed, to_unit="angstrom**2")[0], [4, np.nan, 3]
    )


def test_alignment_receipt(parsed, tmp_path):
    recorda = pytest.importorskip("recorda")
    with recorda.session("bio_pdb", path=tmp_path / "bio.jsonl"):
        _, view = msm.convert(parsed, return_recorda=True)
    assert recorda.inspect_operation(view.journal_path, view.operation_id) == view
    (leg,) = view.operations[0]["outputs"]["conversion_path"]
    evidence = leg["biopython_models"]
    assert evidence["n_source_models"] == 2
    assert evidence["n_reordered_models"] == 1
    assert evidence["n_selected_atoms"] == 3


def test_all_declared_reads_match_the_deposited_axes(parsed):
    from molsysmt.form import _dict_modules

    expected = {
        "atom": {
            "atom_index": [0, 1, 2],
            "atom_name": ["CA", "N", "O"],
            "atom_type": ["C", "N", "O"],
            "atom_id": ["12", "2", "19"],
            "coordinates": puw.quantity(
                [
                    [[10, 25, 0], [11, 25, 0], [12, 25, 0]],
                    [[20, 25, 0], [21, 25, 0], [22, 25, 0]],
                ],
                "angstrom",
            ),
            "occupancy": [[0, 1, 0.2], [0.5, 1, 0.4]],
            "b_factor": puw.quantity([[4, 0, 3], [7, 1, 6]], "angstrom**2"),
        },
        "group": {
            "group_index": [0, 1],
            "group_id": ["10A", "10A"],
            "group_name": ["ALA", "GLY"],
            "group_type": ["amino acid"] * 2,
        },
        "chain": {
            "chain_index": [0, 1],
            "chain_id": ["A", "B"],
            "chain_name": ["A", "B"],
        },
        "system": {
            "n_atoms": 3,
            "n_groups": 2,
            "n_chains": 2,
            "n_structures": 2,
            "structure_id": ["3", "14"],
            "structure_index": [0, 1],
        },
    }
    declared = {k for k, v in _dict_modules[FORM].attributes.items() if v}
    assert declared == {k for fields in expected.values() for k in fields}
    for element, fields in expected.items():
        grouped = msm.get(
            parsed,
            element=element,
            output_type="dictionary",
            **dict.fromkeys(fields, True),
        )
        for key, value in fields.items():
            assert msm.has_attribute(parsed, key)
            single = msm.get(parsed, element=element, **{key: True})
            for observed in (single, grouped[key]):
                if puw.is_quantity(value):
                    np.testing.assert_allclose(
                        puw.get_value(observed, to_unit=puw.get_unit(value)),
                        puw.get_value(value),
                    )
                else:
                    np.testing.assert_equal(observed, value, err_msg=key)


def test_export_rejects_unobserved_geometry_and_owns_its_rows(parsed):
    from molsysmt._private.smonitor import NotCompatibleConversionError

    native = msm.convert(parsed)
    result = msm.convert(native, to_form=FORM)
    next(result.get_atoms()).coord[0] = -5
    assert (
        puw.get_value(native.structures.coordinates, to_unit="angstrom")[0, 0, 0] == 10
    )
    native.structures = None
    with pytest.raises(NotCompatibleConversionError, match="coordinate"):
        msm.convert(native, to_form=FORM)
