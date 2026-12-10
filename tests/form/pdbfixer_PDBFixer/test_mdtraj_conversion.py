"""Check PDBFixer-to-MDTraj conversions against the source OpenMM data."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import ArgumentError
from molsysmt.form import _dict_modules, load_converter

SOURCE = "pdbfixer.PDBFixer"
TARGETS = ("mdtraj.Topology", "mdtraj.Trajectory")
EDGES = {(SOURCE, target) for target in TARGETS}


@pytest.fixture(params=["direct", "public"])
def convert(request):
    pytest.importorskip("mdtraj")

    def run(source, target, atoms="all", **kwargs):
        if request.param == "direct":
            module = _dict_modules[SOURCE]
            converter = load_converter(module, module._convert_to[target])
            return converter(source, atoms, False, **kwargs)
        return msm.convert(source, to_form=target, selection=atoms, **kwargs)

    return run


@pytest.mark.parametrize("target", TARGETS)
@pytest.mark.parametrize(
    "atoms,retained",
    [
        ("all", [0, 1, 2, 3]),
        (2, [2]),
        ([3, 2, 1, 3], [1, 2, 3]),
        ([], []),
    ],
)
def test_inventory_and_coordinate_order(fixer, convert, target, atoms, retained):
    from openmm import unit

    source_atoms = list(fixer.topology.atoms())
    original = np.asarray(fixer.positions.value_in_unit(unit.nanometer)).copy()
    result = convert(fixer, target, atoms)
    assert msm.get_form(result) == target
    top = result if target == "mdtraj.Topology" else result.topology
    assert [
        (
            a.name,
            a.element.symbol,
            a.residue.name,
            a.residue.resSeq,
            a.residue.chain.chain_id,
        )
        for a in top.atoms
    ] == [
        (
            a.name,
            a.element.symbol,
            a.residue.name,
            int(a.residue.id),
            a.residue.chain.id,
        )
        for a in (source_atoms[i] for i in retained)
    ]
    assert {
        tuple(sorted((bond.atom1.index, bond.atom2.index))) for bond in top.bonds
    } == {
        tuple(sorted((retained.index(a.index), retained.index(b.index))))
        for a, b in fixer.topology.bonds()
        if a.index in retained and b.index in retained
    }
    if target == "mdtraj.Trajectory":
        np.testing.assert_array_equal(
            result.xyz, original[None, retained].astype("float32")
        )
        result.xyz[:] = -1
        np.testing.assert_array_equal(
            fixer.positions.value_in_unit(unit.nanometer), original
        )


@pytest.mark.parametrize("periodic", [True, False])
@pytest.mark.parametrize("structures,n", [(0, 1), ([0, 0], 2), ([], 0), (None, 0)])
def test_structure_selection_moves_coordinates_time_and_cell(
    fixer, convert, periodic, structures, n
):
    from openmm import Vec3, unit

    box_nm = np.array([[2.4, 0, 0], [0.3, 2.3, 0], [-0.1, 0.2, 2.2]])
    vectors = tuple(Vec3(*row) for row in box_nm) * unit.nanometer if periodic else None
    fixer.topology.setPeriodicBoxVectors(vectors)
    # Use non-default source and display units independently of MDTraj's nm.
    original = np.asarray(fixer.positions.value_in_unit(unit.nanometer))
    fixer.positions = (original * 10) * unit.angstrom
    with puw.context(standard_units=["pm", "fs"]):
        result = convert(
            fixer, "mdtraj.Trajectory", [3, 1, 3], structure_indices=structures
        )
    expected = np.repeat(original[None, [1, 3]], n, axis=0).astype("float32")
    np.testing.assert_array_equal(result.xyz, expected)
    np.testing.assert_array_equal(result.time, np.zeros(n))
    if periodic and structures is not None:
        if n:
            np.testing.assert_allclose(
                result.unitcell_vectors, np.repeat(box_nm[None], n, axis=0), atol=1e-6
            )
        else:
            assert (
                result.unitcell_lengths.shape == result.unitcell_angles.shape == (0, 3)
            )
    else:
        assert result.unitcell_vectors is None


@pytest.mark.parametrize("target", TARGETS)
@pytest.mark.parametrize("atoms", [[-1], [1, 4]])
def test_out_of_range_atoms_are_rejected(fixer, convert, target, atoms):
    with pytest.raises(ArgumentError):
        convert(fixer, target, atoms)


@pytest.mark.parametrize("structures", [[-1], [0, 1]])
def test_out_of_range_structures_are_rejected(fixer, convert, structures):
    with pytest.raises(ArgumentError):
        convert(fixer, "mdtraj.Trajectory", structure_indices=structures)


def test_partial_positions_do_not_certify_a_subset(fixer, convert):
    fixer.positions = fixer.positions[:2]
    with pytest.raises(ArgumentError, match="number of PDBFixer positions"):
        convert(fixer, "mdtraj.Trajectory", [0])


@pytest.mark.parametrize("target", TARGETS)
def test_known_bond_order_charge_and_provider_label_limits(fixer, convert, target):
    from openmm import app, unit

    chain = fixer.topology.addChain("Z")
    residue = fixer.topology.addResidue("LIG", chain, id="42", insertionCode="A")
    carbon = fixer.topology.addAtom(
        "C", app.element.carbon, residue, id="57", formalCharge=0
    )
    oxygen = fixer.topology.addAtom(
        "O", app.element.oxygen, residue, id="83", formalCharge=0
    )
    fixer.topology.addBond(carbon, oxygen, type=app.Double, order=2)
    original = np.asarray(fixer.positions.value_in_unit(unit.nanometer))
    fixer.positions = (
        np.vstack((original, [[0.32, 0.1, 0.1], [0.44, 0.1, 0.1]])) * unit.nanometer
    )
    result = convert(fixer, target, [oxygen.index, carbon.index])
    top = result if target == "mdtraj.Topology" else result.topology
    assert [(a.name, a.serial, a.formal_charge) for a in top.atoms] == [
        ("C", None, 0),
        ("O", None, 0),
    ]
    assert [(r.resSeq, r.chain.chain_id) for r in top.residues] == [(42, "Z")]
    (bond,) = top.bonds
    assert (bond.atom1.index, bond.atom2.index, bond.order, str(bond.type)) == (
        0,
        1,
        2,
        "Double",
    )
    assert residue.insertionCode == "A"


def test_atomless_source(fixer, convert):
    fixer.removeChains(list(range(fixer.topology.getNumChains())))
    result = convert(fixer, "mdtraj.Trajectory", structure_indices=[0, 0])
    assert result.topology.n_atoms == 0
    assert result.xyz.shape == (2, 0, 3)
