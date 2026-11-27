"""Qualify explicit box reduction through native to OpenMM conversion."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import (
    ArgumentChoiceError,
    ArgumentError,
    ArgumentLengthError,
)

openmm = pytest.importorskip("openmm")


def _expected_box(box):
    value = puw.get_value(box, to_unit="nm")[0].copy()
    value[1] -= value[0]
    return value


def test_openmm_topology_and_modeller_receive_the_same_periodic_lattice(alanine_molsys):
    source = msm.extract(alanine_molsys, structure_indices=0)
    box = msm.pbc.get_box_from_lengths_and_angles(
        "[2, 2, 3] nm", "[90, 90, 30] degrees"
    )
    msm.set(source, box=box)
    with pytest.raises(ValueError, match="reduced form"):
        msm.convert(source, to_form="openmm.Topology", structure_indices=0)
    with pytest.raises(ArgumentChoiceError, match="box_basis"):
        msm.convert(
            source, to_form="openmm.Topology", structure_indices=0, box_basis="guess"
        )

    # Source selection order differs from the canonical topology order.
    modeller = msm.convert(
        source,
        to_form="openmm.Modeller",
        selection=[8, 1],
        structure_indices=0,
        box_basis="reduce",
    )
    received = np.asarray(
        modeller.topology.getPeriodicBoxVectors().value_in_unit(openmm.unit.nanometer)
    )
    np.testing.assert_allclose(received, _expected_box(box))
    source_ids = np.asarray(msm.get(source, element="atom", atom_id=True))
    assert [atom.id for atom in modeller.topology.atoms()] == source_ids[
        [1, 8]
    ].tolist()
    source_xyz = puw.get_value(msm.get(source, coordinates=True), to_unit="nm")[0]
    positions = np.asarray(modeller.positions.value_in_unit(openmm.unit.nanometer))
    np.testing.assert_array_equal(positions, source_xyz[[1, 8]])
    np.testing.assert_array_equal(
        puw.get_value(msm.get(source, box=True), to_unit="nm"),
        puw.get_value(box, to_unit="nm"),
    )

    from openmm.app.internal.unitcell import reducePeriodicBoxVectors

    oracle = np.asarray(
        reducePeriodicBoxVectors(puw.get_value(box, to_unit="nm")[0]).value_in_unit(
            openmm.unit.nanometer
        )
    )
    np.testing.assert_allclose(received, oracle)

    topology = msm.convert(
        source.topology, to_form="openmm.Topology", box=box, box_basis="reduce"
    )
    exported = np.asarray(
        topology.getPeriodicBoxVectors().value_in_unit(openmm.unit.nanometer)
    )
    np.testing.assert_array_equal(exported, received)


@pytest.mark.parametrize(
    "form", ["openmm.System", "openmm.Context", "openmm.Simulation"]
)
def test_explicit_reduction_reaches_the_runtime_box(alanine_molsys, form):
    source = msm.extract(alanine_molsys, structure_indices=0)
    box = puw.quantity([[[2000, 0, 0], [1750, 1000, 0], [0, 0, 3000]]], "pm")
    msm.set(source, box=box)
    options = {} if form == "openmm.System" else {"platform": "Reference"}
    reversed_atoms = list(reversed(range(msm.get(source, n_atoms=True))))
    output = msm.convert(
        source,
        to_form=form,
        selection=reversed_atoms,
        structure_indices=0,
        box_basis="reduce",
        **options,
    )
    if form == "openmm.System":
        actual = output.getDefaultPeriodicBoxVectors()
    else:
        context = output.context if form == "openmm.Simulation" else output
        state = context.getState(getPositions=True)
        actual = state.getPeriodicBoxVectors()
        positions = state.getPositions(asNumpy=True).value_in_unit(
            openmm.unit.nanometer
        )
        np.testing.assert_array_equal(
            positions, puw.get_value(msm.get(source, coordinates=True), to_unit="nm")[0]
        )
    vectors = np.array([row.value_in_unit(openmm.unit.nanometer) for row in actual])
    np.testing.assert_allclose(vectors, _expected_box(box))


def test_reduction_keeps_existing_nonperiodic_and_structure_axis_contracts(
    alanine_molsys,
):
    source = msm.extract(alanine_molsys, structure_indices=[0, 0])
    msm.set(source, box=None)
    out = msm.convert(source, to_form="openmm.Topology", box_basis="reduce")
    assert out.getPeriodicBoxVectors() is None

    box = puw.quantity(np.repeat(np.eye(3)[None], 2, axis=0), "nm")
    msm.set(source, box=box)
    with pytest.raises(ArgumentLengthError):
        msm.convert(source, to_form="openmm.Topology", box_basis="reduce")

    rotated = puw.quantity([[[0, 2, 0], [-2, 0, 0], [0, 0, 3]]], "nm")
    with pytest.raises(ArgumentError, match="Rotate the system and box together"):
        msm.convert(
            source.topology, to_form="openmm.Topology", box=rotated, box_basis="reduce"
        )
