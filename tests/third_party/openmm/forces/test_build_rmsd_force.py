"""Check mapping, alignment and derivatives of the OpenMM RMSD adapter."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import ArgumentError
from molsysmt.native import Structures

openmm = pytest.importorskip("openmm")


def _structures(positions, unit="nm"):
    return Structures(coordinates=puw.quantity(np.asarray(positions)[None, :, :], unit))


def _context(force, coordinates):
    system = openmm.System()
    for _ in coordinates:
        system.addParticle(1.0)
    system.addForce(force)
    context = openmm.Context(
        system,
        openmm.VerletIntegrator(0.001),
        openmm.Platform.getPlatformByName("Reference"),
    )
    context.setPositions(coordinates)
    return context


@pytest.mark.parametrize("unit", ["nm", "angstrom"])
def test_explicit_subset_and_permutation_match_least_rmsd(unit):
    ref = np.array(
        [[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [-5.0, 8.0, 1.0], [0.0, 1.0, 0.0]]
    )
    factor = 10 if unit == "angstrom" else 1
    reference = _structures(ref * factor, unit)
    selected = [3, 0, 1]
    particles = [1, 3, 0]
    result = msm.third_party.openmm.forces.build_rmsd_force(
        reference,
        5,
        reference_selection=selected,
        particle_indices=particles,
        return_report=True,
    )
    np.testing.assert_array_equal(result["report"]["reference_atom_indices"], selected)
    np.testing.assert_array_equal(result["report"]["particle_indices"], particles)
    assert result["report"]["reference_chemical_state_index"] is None
    rotation = np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1]])
    xyz = np.full((5, 3), 9.0)
    xyz[particles] = ref[selected] @ rotation.T + [2, 3, 4]
    context = _context(result["force"], xyz)
    assert context.getState(
        getEnergy=True
    ).getPotentialEnergy()._value == pytest.approx(0.0, abs=1e-7)
    xyz[particles[0], 0] += 0.2
    context.setPositions(xyz)
    expected = msm.structure.get_least_rmsd(
        _structures(xyz),
        selection=particles,
        reference_molecular_system=reference,
        reference_selection=selected,
    )
    assert context.getState(
        getEnergy=True
    ).getPotentialEnergy()._value == pytest.approx(
        puw.get_value(expected, to_unit="nm").item(),
        abs=1e-7,
    )


def test_two_particle_derivative_inside_custom_cv_force():
    reference = _structures([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0]])
    force = msm.third_party.openmm.forces.build_rmsd_force(reference, 2)
    bias = openmm.CustomCVForce("0.5 * 8 * r^2")
    bias.addCollectiveVariable("r", force)
    context = _context(bias, [[0.0, 0.0, 0.0], [1.4, 0.0, 0.0]])
    state = context.getState(getForces=True, getEnergy=True)
    assert state.getPotentialEnergy()._value == pytest.approx(0.16)
    np.testing.assert_allclose(
        state.getForces(asNumpy=True)._value,
        [[0.8, 0, 0], [-0.8, 0, 0]],
    )


def test_rmsd_force_rejects_empty_repeated_and_inconsistent_axes():
    reference = _structures([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0]])
    build = msm.third_party.openmm.forces.build_rmsd_force
    with pytest.raises(ArgumentError, match="reference_selection"):
        build(reference, 2, reference_selection=[])
    with pytest.raises(ArgumentError, match="reference_selection"):
        build(reference, 2, reference_selection=[True, 1])
    with pytest.raises(ArgumentError, match="particle_indices"):
        build(reference, 2, particle_indices=[0, 0])
    with pytest.raises(ArgumentError, match="explicit particle map"):
        build(reference, 3)


def test_reference_state_is_reported_for_a_native_structure(alanine_molsys):
    reference = msm.extract(alanine_molsys, structure_indices=0)
    state = reference.chemical_states.append_state()
    msm.set(reference, structure_chemical_state_index=[state])
    reference_atoms = reference.get_n_atoms()
    result = msm.third_party.openmm.forces.build_rmsd_force(
        reference,
        reference_atoms,
        reference_selection=[1, 0],
        return_report=True,
    )
    assert result["report"]["reference_structure_index"] == 0
    assert result["report"]["reference_chemical_state_index"] == state
    assert len(result["force"].getReferencePositions()) == reference_atoms
    assert list(result["force"].getParticles()) == [1, 0]
