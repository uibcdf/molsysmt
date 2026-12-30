"""Exercise the two ParmEd adapters against a known graph and resident geometry."""

from pathlib import Path

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from tests.form.parmed_Structure.test_structural_and_charge_contract import (
    _charge_assignments,
    _two_frame_structure,
)

SOURCE = Path(__file__).parents[1] / "parmed_GromacsTopologyFile/data/two_copies.top"


@pytest.fixture(params=["parmed.Structure", "parmed.GromacsTopologyFile"])
def source(request):
    item = pytest.importorskip("parmed.gromacs").GromacsTopologyFile(str(SOURCE))
    if request.param == "parmed.Structure":
        item = msm.convert(item, to_form=request.param)
    assert msm.get_form(item) == request.param
    return item


def test_inventory_atoms_and_mechanics_follow_requested_positions(source):
    positions = [7, 1, 4, 1]
    expected = [0.0, 0.25, 0.0, 0.25]
    fields = dict(
        atom_index=True,
        atom_name=True,
        atom_type=True,
        atom_ff_type=True,
        partial_charge=True,
        output_type="dictionary",
    )
    rows = msm.get(source, element="atom", selection=positions, **fields)
    assert rows["atom_index"] == positions
    assert rows["atom_name"] == ["H1", "N1", "C1", "N1"]
    assert rows["atom_type"] == ["H", "N", "C", "N"]
    assert list(rows["atom_ff_type"]) == rows["atom_name"]
    blocks = list(msm.Iterator(source, selection=positions, chunk=3, **fields))
    assert [block["atom_index"] for block in blocks] == [[7, 1, 4], [1]]
    for key in ("atom_name", "atom_type", "atom_ff_type"):
        assert [v for block in blocks for v in block[key]] == list(rows[key])
    if msm.get_form(source) == "parmed.Structure":
        np.testing.assert_equal(
            puw.get_value(rows["partial_charge"], to_unit="elementary_charge"), expected
        )
        observed = [
            puw.get_value(v, to_unit="elementary_charge")
            for block in blocks
            for v in block["partial_charge"]
        ]
    else:
        np.testing.assert_equal(rows["partial_charge"], expected)
        observed = [v for block in blocks for v in block["partial_charge"]]
    np.testing.assert_equal(observed, expected)


def test_bond_rows_and_hierarchy_agree_with_independent_native_inventory(source):
    pairs = [[0, 1], [1, 2], [2, 3], [4, 5], [5, 6], [6, 7]]
    assert msm.get(source, element="bond", bonded_atom_pairs=True) == pairs
    assert msm.select(source, 'atom_name in ["C1", "N1"]', element="bond") == [0, 3]
    assert list(
        msm.Iterator(
            source,
            element="bond",
            selection=[5, 0, 5],
            chunk=2,
            bond_index=True,
            bonded_atom_pairs=True,
        )
    ) == [[[5, 0], [pairs[5], pairs[0]]], [[5], [pairs[5]]]]
    native = msm.convert(source)
    for element in ("group", "component", "chain", "molecule", "entity"):
        query = {
            f"{element}_index": True,
            "atom_index": True,
            "output_type": "dictionary",
        }
        rows = msm.get(source, element=element, **query)
        assert rows == msm.get(native, element=element, **query)
        blocks = list(msm.Iterator(source, element=element, chunk=1, **query))
        assert [row for block in blocks for row in block["atom_index"]] == rows[
            "atom_index"
        ]
    assert msm.get(source, element="component", atom_index=True) == [
        [0, 1, 2, 3],
        [4, 5, 6, 7],
    ]
    assert msm.get(source, element="entity", atom_index=True) == [list(range(8))]


def test_structure_blocks_roundtrip_selected_positions_and_units(source):
    xyz = np.arange(72, dtype=float).reshape(3, 8, 3)
    source.coordinates = xyz.copy()
    source.box = [
        [10, 11, 12, 90, 90, 90],
        [20, 21, 22, 90, 90, 90],
        [30, 31, 32, 90, 90, 90],
    ]
    source.atoms[1].bfactor = 5.0
    atoms, structures = [7, 1, 7], [2, 0, 2]
    query = dict(
        selection=atoms,
        structure_indices=structures,
        coordinates=True,
        b_factor=True,
        box=True,
        structure_index=True,
        output_type="dictionary",
    )
    blocks = list(msm.Iterator(source, chunk=2, **query))
    assert [list(block["structure_index"]) for block in blocks] == [[2, 0], [2]]
    observed = msm.get(source, element="atom", **query)
    for key, unit, expected in (
        ("coordinates", "nm", xyz[structures][:, atoms] / 10),
        (
            "box",
            "nm",
            np.array(
                [np.diag([3, 3.1, 3.2]), np.diag([1, 1.1, 1.2]), np.diag([3, 3.1, 3.2])]
            ),
        ),
        ("b_factor", "nm**2", np.tile([0, 0.05, 0], (3, 1))),
    ):
        values = np.concatenate([puw.get_value(b[key], to_unit=unit) for b in blocks])
        np.testing.assert_allclose(values, expected, atol=1e-14)
        np.testing.assert_allclose(
            puw.get_value(observed[key], to_unit=unit), expected, atol=1e-14
        )
    assert msm.get(source, structure_indices=[], b_factor=True).shape == (0, 8)
    assert list(msm.Iterator(source, coordinates=True, structure_indices=[])) == []
    native = msm.convert(source, selection=atoms, structure_indices=structures)
    np.testing.assert_allclose(
        puw.get_value(native.structures.coordinates, to_unit="nm"),
        xyz[structures][:, [1, 7]] / 10,
    )
    np.testing.assert_allclose(
        puw.get_value(native.structures.b_factor, to_unit="nm**2"),
        np.tile([0.05, 0], (3, 1)),
    )
    np.testing.assert_equal(source.get_coordinates("all"), xyz)


def test_absent_coordinates_and_box_only_iteration(source):
    assert msm.get(source, n_structures=True) == 0
    assert msm.get(source, coordinates=True) is None
    assert list(msm.Iterator(source, chunk=2)) == []
    with pytest.raises(msm.NotWithThisFormError, match="coordinates"):
        msm.Iterator(source, coordinates=True)
    source.box = [10, 11, 12, 90, 90, 90]
    blocks = list(msm.Iterator(source, structure_indices=[0, 0, 0], box=True, chunk=2))
    assert [block.shape for block in blocks] == [(2, 3, 3), (1, 3, 3)]
    assert not msm.has_attribute(source, "coordinates")
    native = msm.convert(source, structure_indices=[0, 0])
    assert native.structures.n_structures == 2 and native.structures.coordinates is None


def test_getters_and_iteration_do_not_discard_a_stale_provider_cache(source):
    source.coordinates = np.arange(48, dtype=float).reshape(2, 8, 3)
    cache = source._coordinates
    before = cache.copy()
    source.atoms[0].xx += 1
    assert msm.has_attribute(source, "coordinates")
    assert msm.get(source, n_structures=True) == 1
    (first,) = msm.Iterator(source, coordinates=True)
    assert puw.get_value(first, to_unit="angstrom")[0, 0, 0] == 1.0
    assert msm.convert(source).structures.n_structures == 1
    assert source._coordinates is cache
    np.testing.assert_equal(cache, before)


def test_invalid_cell_axis_is_rejected_before_returning_a_plausible_subset(source):
    source.coordinates = np.arange(48, dtype=float).reshape(2, 8, 3)
    source.box = np.tile([10, 11, 12, 90, 90, 90], (3, 1))
    with pytest.raises(msm.StructuralInconsistencyError, match="one shared cell"):
        msm.get(source, structure_indices=[0], box=True)
    with pytest.raises(msm.StructuralInconsistencyError, match="one shared cell"):
        next(msm.Iterator(source, box=True, chunk=1))


def test_rejected_edits_preserve_the_source(source):
    source.coordinates = np.arange(24, dtype=float).reshape(1, 8, 3)
    original = source.get_coordinates("all").copy()
    for field, value in (
        ("atom_name", ["edited"]),
        ("partial_charge", puw.quantity([1.0], "elementary_charge")),
        ("coordinates", puw.quantity(np.zeros((1, 1, 3)), "nm")),
    ):
        with pytest.raises(msm.NotWithThisFormError, match=field):
            msm.set(source, element="atom", selection=[0], **{field: value})
    np.testing.assert_equal(source.get_coordinates("all"), original)
    assert source.atoms[0].name == "C1" and source.atoms[0].charge == 0.0


def test_partial_charges_are_checked_on_the_selected_inventory():
    source = _charge_assignments()
    with pytest.raises(msm.NotWithThisFormError, match="unknown partial charges"):
        msm.Iterator(source, partial_charge=True, atom_name=True)
    (first,) = msm.Iterator(source, selection=[1, 0, 1], partial_charge=True, chunk=3)
    np.testing.assert_equal(
        [puw.get_value(v, to_unit="elementary_charge") for v in first], [0.25, 0, 0.25]
    )
    assert msm.get(
        source, element="atom", selection=[2], partial_charge=True, atom_name=True
    ) == [None, ["C"]]


def test_inventory_predicates_avoid_materializing_the_ensemble(source, monkeypatch):
    import molsysmt.form.parmed_Structure as adapter

    source.coordinates = np.arange(72, dtype=float).reshape(3, 8, 3)
    original = adapter.get_coordinates_from_atom

    def bounded(item, **options):
        assert len(options["structure_indices"]) == 0
        return original(item, **options)

    monkeypatch.setattr(adapter, "get_coordinates_from_atom", bounded)
    assert msm.select(source, 'atom_name=="N1"') == [1, 5]
    assert msm.select(source, "bond_order==1", element="bond") == list(range(6))
    assert list(msm.Iterator(source, selection='atom_name=="N1"', atom_name=True)) == [
        ["N1"],
        ["N1"],
    ]


def test_native_projection_gathers_only_selected_structure_rows(monkeypatch):
    from molsysmt.form.parmed_Structure import get_structural_attributes as fields

    source, first, second = _two_frame_structure()
    original = fields._read_coordinates

    class GuardedArray(np.ndarray):
        def __getitem__(self, index):
            frames, atoms = index
            assert frames.ravel().tolist() == [1, 0, 1]
            assert atoms.ravel().tolist() == [0, 2]
            return np.asarray(self)[index]

    monkeypatch.setattr(
        fields, "_read_coordinates", lambda item: original(item).view(GuardedArray)
    )
    result = msm.convert(source, selection=[2, 0, 2], structure_indices=[1, 0, 1])
    np.testing.assert_allclose(
        puw.get_value(result.structures.coordinates, to_unit="angstrom"),
        np.stack([second, first, second])[:, [0, 2]],
    )
