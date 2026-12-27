"""Verify that RDKit positions, annotations and IDs survive resident access."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import ArgumentError, NotWithThisFormError

Chem = pytest.importorskip("rdkit.Chem")


@pytest.fixture
def molecule():
    item = Chem.MolFromSmiles("CCO")
    for i, identifier in enumerate([31, 8, 31]):
        conformer = Chem.Conformer(3)
        conformer.SetId(identifier)
        conformer.SetIntProp("origin", i)
        conformer.SetPositions(np.arange(9, dtype=float).reshape(3, 3) + 100 * i)
        item.AddConformer(conformer, assignId=False)
    return item


def positions(item):
    return np.stack([c.GetPositions() for c in item.GetConformers()])


@pytest.mark.parametrize(
    "smiles, fields",
    [
        ("", set()),
        ("[Cl-]", {"atom_id", "formal_charge"}),
        ("[13CH3]C", {"isotope", "bond_order"}),
        ("c1ccccc1", {"fractional_bond_order"}),
        ("C/C=C/C", {"bond_order", "bond_stereochemistry", "bond_stereo_atom_indices"}),
        (
            "N->[Cu+2]",
            {"bond_order", "bond_donor_atom_index", "bond_acceptor_atom_index"},
        ),
    ],
)
def test_instance_availability_matches_supplied_and_projected_fields(smiles, fields):
    item = Chem.MolFromSmiles(smiles)
    native = msm.convert(item)
    available = set(msm.get_attributes(item))
    declared = set(msm.get_attributes(item, include_none=True))
    assert available == set(msm.get_attributes(native)) & declared
    assert fields <= available
    assert not available.intersection(
        {
            "chemical_state_id",
            "chain_id",
            "group_name",
            "component_name",
            "coordinates",
            "structure_id",
            "structure_index",
            "partial_charge",
        }
    )
    assert msm.has_attribute(item, "coordinates", include_none=True)
    assert msm.get(item, n_structures=True) == 0
    assert msm.get(item, coordinates=True) is None
    assert msm.get(item, n_atoms=True, n_bonds=True) == [
        item.GetNumAtoms(),
        item.GetNumBonds(),
    ]
    if smiles == "c1ccccc1":
        assert "bond_order" not in available
        assert msm.get(item, element="bond", fractional_bond_order=True) == [1.5] * 6
    if smiles == "[Cl-]":
        assert "bond_id" not in available
        assert msm.get(item, element="atom", formal_charge=True) == [-1]


def test_optional_explicit_fractional_order_is_independent():
    item = Chem.MolFromSmiles("CC")
    assert not msm.has_attribute(item, "fractional_bond_order")
    item.GetBondWithIdx(0).SetDoubleProp("fractional_bond_order", 1.04)
    assert msm.has_attribute(item, "fractional_bond_order")
    assert msm.get(
        item,
        element="bond",
        fractional_bond_order=True,
        bond_order=True,
        output_type="dictionary",
    ) == {"fractional_bond_order": [1.04], "bond_order": [1]}


def test_reordered_and_empty_coordinate_axes(molecule):
    rows, atoms = [2, 0, 2, 1], [2, 0, 2]
    expected = positions(molecule)[np.ix_(rows, atoms)]
    original = positions(molecule)
    assert msm.get(molecule, structure_indices=rows, structure_id=True) == [
        "31",
        "31",
        "31",
        "8",
    ]
    result = msm.get(
        molecule, selection=atoms, structure_indices=rows, coordinates=True
    )
    np.testing.assert_allclose(puw.get_value(result, to_unit="angstrom"), expected)
    result.magnitude[:] = 0
    np.testing.assert_array_equal(positions(molecule), original)
    assert msm.get(molecule, structure_indices=[], coordinates=True).shape == (0, 3, 3)
    assert msm.get(molecule, selection=[], coordinates=True).shape == (3, 0, 3)
    assert msm.get(molecule, structure_indices=[], structure_id=True) == []


def test_coordinate_and_annotation_assignment(molecule, tmp_path, monkeypatch):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "journal"))
    rows, atoms = [2, 1], [2, 0]
    values = np.arange(12, dtype=float).reshape(2, 2, 3)
    expected = positions(molecule)
    expected[np.ix_(rows, atoms)] = values * 10
    molecule.GetAtomWithIdx(0).SetAtomMapNum(17)
    graph = Chem.MolToSmiles(molecule)
    msm.set(molecule, selection=atoms, atom_id=["02", 15], atom_name=["OT", "CT"])
    _, view = msm.set(
        molecule,
        selection=atoms,
        structure_indices=rows,
        coordinates=puw.quantity(values, "nm"),
        return_recorda=True,
    )
    np.testing.assert_allclose(positions(molecule), expected)
    assert Chem.MolToSmiles(molecule) == graph
    assert [(c.GetId(), c.GetIntProp("origin")) for c in molecule.GetConformers()] == [
        (31, 0),
        (8, 1),
        (31, 2),
    ]
    assert msm.get(molecule, element="atom", atom_id=True) == ["15", "1", "02"]
    assert msm.get(molecule, element="atom", atom_name=True) == ["CT", "C1", "OT"]
    op = recorda.inspect_operation(view.journal_path, view.operation_id)
    result = next(
        row["outputs"] for row in op.operations if row["name"] == "molsysmt.set"
    )
    assert result["selected_elements"] == {"atom": atoms}
    assert result["structures"] == {"structure_indices": rows}
    assert result["assignments"]["fields"]["coordinates"] == {
        "form": "rdkit.Mol",
        "element": "atom",
    }
    native, view = msm.convert(
        molecule, selection=atoms, structure_indices=rows, return_recorda=True
    )
    assert native.topology.atoms.atom_id.tolist() == ["15", "02"]
    np.testing.assert_allclose(
        puw.get_value(native.structures.coordinates, to_unit="angstrom"),
        expected[np.ix_(rows, [0, 2])],
    )
    leg = recorda.inspect_operation(view.journal_path, view.operation_id).operations[0][
        "outputs"
    ]["conversion_path"][-1]
    assert leg["rdkit_conformers"] == {
        "axis": "position",
        "source_unit": "angstrom",
        "n_source_conformers": 3,
        "n_delivered_conformers": 2,
    }


@pytest.mark.parametrize(
    "rows, atoms, width", [([2, 2], [0], 1), ([0], [2, 2], 2), ([1], [0, 2], 3)]
)
def test_ambiguous_or_malformed_edits_do_not_write(molecule, rows, atoms, width):
    original = positions(molecule)
    with pytest.raises(ArgumentError):
        msm.set(
            molecule,
            selection=atoms,
            structure_indices=rows,
            coordinates=puw.quantity(np.zeros((len(rows), width, 3)), "nm"),
        )
    np.testing.assert_array_equal(positions(molecule), original)


def test_nonfinite_late_row_and_unsupported_chemistry(molecule):
    original = positions(molecule)
    xyz = original.copy()
    xyz[-1, -1, -1] = np.nan
    with pytest.raises(ArgumentError):
        msm.set(molecule, coordinates=puw.quantity(xyz, "nm"))
    np.testing.assert_array_equal(positions(molecule), original)
    with pytest.raises(NotWithThisFormError):
        msm.set(molecule, element="atom", formal_charge=[0, 0, -1])
    assert Chem.MolToSmiles(molecule) == "CCO"
    msm.set(
        molecule,
        element="system",
        structure_indices=[1],
        coordinates=puw.quantity(xyz[:1], "angstrom"),
    )
    np.testing.assert_array_equal(positions(molecule), original[[0, 0, 2]])


def test_no_implicit_conformer_creation():
    item = Chem.MolFromSmiles("CCO")
    with pytest.raises(ArgumentError):
        msm.set(item, coordinates=puw.quantity(np.zeros((1, 3, 3)), "nm"))
    assert item.GetNumConformers() == 0


def test_inventory_snapshot_and_independent_coordinate_blocks(molecule):
    it = msm.Iterator(
        molecule,
        atom_index=True,
        atom_name=True,
        selection=[2, 0, 2, 1],
        start=1,
        step=2,
        chunk=2,
        output_type="dictionary",
    )
    msm.set(molecule, atom_name=["A", "B", "C"])
    assert list(it) == [{"atom_index": [0, 1], "atom_name": ["C0", "C1"]}]
    with puw.context(standard_units=["angstrom", "fs", "radians"]):
        blocks = list(
            msm.Iterator(
                molecule,
                structure_indices=[2, 0, 1],
                selection=[1, 0, 1],
                chunk=2,
                structure_index=True,
                structure_id=True,
                coordinates=True,
                output_type="dictionary",
            )
        )
    assert [block["structure_index"] for block in blocks] == [[2, 0], [1]]
    assert [block["structure_id"] for block in blocks] == [["31", "31"], ["8"]]
    assert [block["coordinates"].shape for block in blocks] == [(2, 3, 3), (1, 3, 3)]
    np.testing.assert_allclose(
        np.concatenate([b["coordinates"].magnitude for b in blocks]),
        positions(molecule)[np.ix_([2, 0, 1], [1, 0, 1])],
    )


@pytest.mark.parametrize(
    "output", ["rdkit.Mol", "molsysmt.Structures", "molsysmt.MolSys"]
)
def test_converted_blocks_keep_ids_and_order(molecule, output):
    blocks = list(
        msm.Iterator(molecule, structure_indices=[2, 1, 0], chunk=2, output_form=output)
    )
    assert [msm.get_form(b) for b in blocks] == [output, output]
    assert [msm.get(b, structure_id=True) for b in blocks] == [["31", "8"], ["31"]]
    np.testing.assert_allclose(
        np.concatenate(
            [
                puw.get_value(msm.get(b, coordinates=True), to_unit="angstrom")
                for b in blocks
            ]
        ),
        positions(molecule)[[2, 1, 0]],
    )
    if output == "rdkit.Mol":
        blocks[0].GetConformers()[0].SetAtomPosition(0, (0, 0, 0))
        assert positions(molecule)[2, 0, 0] == 200
