"""Verify PDBFixer's native exports against the provider's inventory and geometry."""

from io import StringIO

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import ArgumentError
from molsysmt.form import _dict_modules, load_converter

SOURCE = "pdbfixer.PDBFixer"
INVENTORIES = ("molsysmt.MolSys", "molsysmt.Topology")
GEOMETRIES = ("molsysmt.MolSys", "molsysmt.Structures")
EDGES = {(SOURCE, target) for target in (*INVENTORIES, *GEOMETRIES)}
BOX_NM = np.array([[2.4, 0, 0], [0.3, 2.3, 0], [-0.1, 0.2, 2.2]])


@pytest.fixture
def fixer(builder_pdb_text):
    pdbfixer = pytest.importorskip("pdbfixer")
    source = pdbfixer.PDBFixer(pdbfile=StringIO(builder_pdb_text))
    assert {tuple(sorted((a.index, b.index))) for a, b in source.topology.bonds()} == {
        (0, 1),
        (1, 2),
    }
    return source


def _convert(fixer, target, atoms="all", *, direct, **kwargs):
    if direct:
        module = _dict_modules[SOURCE]
        converter = load_converter(module, module._convert_to[target])
        return converter(fixer, atom_indices=atoms, **kwargs)
    return msm.convert(fixer, to_form=target, selection=atoms, **kwargs)


@pytest.mark.parametrize("direct", [False, True], ids=["public", "adapter"])
@pytest.mark.parametrize("target", INVENTORIES)
@pytest.mark.parametrize(
    "atoms,retained",
    [("all", [0, 1, 2, 3]), (1, [1]), ([3, 2, 1], [1, 2, 3]), ([], [])],
)
def test_native_inventory_and_retained_bonds(fixer, direct, target, atoms, retained):
    source_atoms = list(fixer.topology.atoms())
    result = _convert(fixer, target, atoms, direct=direct)
    assert msm.get_form(result) == target
    topology = result.topology if target == "molsysmt.MolSys" else result
    expected = [source_atoms[i] for i in retained]
    assert topology.atoms["atom_id"].tolist() == [a.id for a in expected]
    assert topology.atoms["atom_name"].tolist() == [a.name for a in expected]
    assert topology.groups["group_id"].tolist() == list(
        dict.fromkeys(a.residue.id for a in expected)
    )
    assert topology.chains["chain_id"].tolist() == list(
        dict.fromkeys(a.residue.chain.id for a in expected)
    )
    group_ids = topology.groups["group_id"].tolist()
    assert [group_ids[i] for i in topology.atoms["group_index"]] == [
        a.residue.id for a in expected
    ]
    if target == "molsysmt.MolSys":
        expected_pairs = {
            tuple(sorted((retained.index(a.index), retained.index(b.index))))
            for a, b in fixer.topology.bonds()
            if a.index in retained and b.index in retained
        }
        assert {
            tuple(sorted(pair))
            for pair in msm.get(result, element="bond", bonded_atom_pairs=True)
        } == expected_pairs


@pytest.mark.parametrize("direct", [False, True], ids=["public", "adapter"])
@pytest.mark.parametrize("target", INVENTORIES)
def test_repeated_inventory_atom_is_rejected(fixer, direct, target):
    with pytest.raises(ArgumentError):
        _convert(fixer, target, [3, 1, 3], direct=direct)


@pytest.mark.parametrize("periodic", [True, False])
@pytest.mark.parametrize("poses,count", [("all", 1), (0, 1), ([0, 0], 2), ([], 0)])
@pytest.mark.parametrize("target", GEOMETRIES)
def test_geometry_axes_and_optional_box(fixer, periodic, poses, count, target):
    from openmm import Vec3, unit

    box = tuple(Vec3(*row) for row in BOX_NM) * unit.nanometer if periodic else None
    fixer.topology.setPeriodicBoxVectors(box)
    original = np.asarray(fixer.positions.value_in_unit(unit.nanometer)).copy()
    atoms, retained = (
        ([3, 1], [1, 3]) if target == "molsysmt.MolSys" else ([3, 1, 3], [3, 1, 3])
    )
    with puw.context(standard_units=["pm", "fs"]):
        for direct in (False, True):
            result = _convert(
                fixer, target, atoms, direct=direct, structure_indices=poses
            )
            assert msm.get_form(result) == target
            structures = result.structures if target == "molsysmt.MolSys" else result
            assert structures.n_atoms == len(retained)
            assert structures.n_structures == count
            np.testing.assert_array_equal(
                puw.get_value(structures.coordinates, to_unit="nm"),
                np.repeat(original[None, retained], count, axis=0),
            )
            if periodic:
                np.testing.assert_array_equal(
                    puw.get_value(structures.box, to_unit="nm"),
                    np.repeat(BOX_NM[None], count, axis=0),
                )
            else:
                assert structures.box is None
        assert msm.get(fixer, n_structures=True, structure_indices=poses) == count
        coords = msm.get(
            fixer,
            element="atom",
            selection=atoms,
            coordinates=True,
            structure_indices=poses,
        )
        assert puw.get_unit(coords) == puw.get_unit("1 pm")
        np.testing.assert_allclose(
            puw.get_value(coords),
            np.repeat(original[None, atoms] * 1000, count, axis=0),
        )
        cell = msm.get(fixer, box=True, structure_indices=poses)
        if periodic:
            assert puw.get_unit(cell) == puw.get_unit("1 pm")
            np.testing.assert_allclose(
                puw.get_value(cell), np.repeat(BOX_NM[None] * 1000, count, axis=0)
            )
        else:
            assert cell is None
    np.testing.assert_array_equal(
        fixer.positions.value_in_unit(unit.nanometer), original
    )


@pytest.mark.parametrize("target", GEOMETRIES)
@pytest.mark.parametrize("source_is_empty", [False, True])
def test_empty_atom_axis(fixer, target, source_is_empty):
    if source_is_empty:
        fixer.removeChains(list(range(fixer.topology.getNumChains())))
    for direct in (False, True):
        result = _convert(
            fixer, target, "all" if source_is_empty else [], direct=direct
        )
        structures = result.structures if target == "molsysmt.MolSys" else result
        assert structures.coordinates.shape == (1, 0, 3)


@pytest.mark.parametrize("target", GEOMETRIES)
def test_omitted_geometry(fixer, target):
    assert msm.get(fixer, n_structures=True, structure_indices=None) == 0
    assert (
        msm.get(fixer, element="atom", coordinates=True, structure_indices=None) is None
    )
    assert msm.get(fixer, box=True, structure_indices=None) is None
    for direct in (False, True):
        result = _convert(fixer, target, [3, 1], direct=direct, structure_indices=None)
        structures = result.structures if target == "molsysmt.MolSys" else result
        assert structures.coordinates is None and structures.box is None
        if target == "molsysmt.MolSys":
            assert result.topology.n_atoms == 2


@pytest.mark.parametrize(
    "atoms,poses", [([-1], [0]), ([4], [0]), ([1], [-1]), ([1], [1])]
)
def test_direct_and_public_structures_reject_invalid_indices(fixer, atoms, poses):
    for direct in (True, False):
        with pytest.raises(ArgumentError):
            _convert(
                fixer,
                "molsysmt.Structures",
                atoms,
                direct=direct,
                structure_indices=poses,
            )


def test_malformed_provider_positions_are_rejected(fixer):
    from openmm import unit

    # Four atoms with three scalars each can still have an invalid Cartesian axis.
    fixer.positions = np.zeros((4, 1, 3)) * unit.nanometer
    for direct in (False, True):
        with pytest.raises(ArgumentError, match="OpenMM positions must have shape"):
            _convert(fixer, "molsysmt.Structures", direct=direct)
