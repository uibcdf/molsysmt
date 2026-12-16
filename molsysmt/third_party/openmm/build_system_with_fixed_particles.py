import numpy as np
from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError

_CALLER = "molsysmt.third_party.openmm.build_system_with_fixed_particles"
_MASS_INDEPENDENT = frozenset(
    (
        "CMMotionRemover",
        "NonbondedForce",
        "HarmonicBondForce",
        "HarmonicAngleForce",
        "PeriodicTorsionForce",
        "RBTorsionForce",
        "CMAPTorsionForce",
        "CustomExternalForce",
        "CustomBondForce",
        "CustomAngleForce",
        "CustomTorsionForce",
        "CustomCompoundBondForce",
        "CustomNonbondedForce",
        "CustomGBForce",
        "GBSAOBCForce",
        "RMSDForce",
    )
)


def _preserve_force(force, masses, fixed):
    from openmm import CustomCentroidBondForce, CustomCVForce

    if type(force) is CustomCentroidBondForce:
        for group in range(force.getNumGroups()):
            particles, weights = force.getGroupParameters(group)
            if not weights and fixed[list(particles)].any():
                force.setGroupParameters(
                    group, particles, masses[list(particles)].tolist()
                )
    elif type(force) is CustomCVForce:
        for index in range(force.getNumCollectiveVariables()):
            _preserve_force(force.getCollectiveVariable(index), masses, fixed)
    elif (
        type(force).__module__ != "openmm.openmm"
        or type(force).__name__ not in _MASS_INDEPENDENT
    ):
        raise StructuralInconsistencyError(
            reason=f"Fixed-particle minimization cannot verify {type(force).__name__}.",
            caller=_CALLER,
        )


@arg_digest()
@dep_digest("openmm")
def build_system_with_fixed_particles(molecular_system, fixed_particle_indices):
    """Building an independent OpenMM System with fixed particles for minimization.

    Parameters
    ----------
    molecular_system : openmm.System
        Parameterized, detached model with no distance constraints or virtual
        sites. The supported forces are standard AMBER terms, the built-in
        mass-independent custom potentials and the supported bias terms.
    fixed_particle_indices : array-like of int
        Distinct zero-based positions on the OpenMM particle axis.

    Returns
    -------
    openmm.System
        A copy with the selected masses set to zero and original masses
        retained as centroid weights wherever implicit weights would change.

    Raises
    ------
    ArgumentError
        If the system or selected particle positions are invalid.
    StructuralInconsistencyError
        If the model contains features outside the supported fixed profile.

    Examples
    --------
    >>> from openmm import System, unit
    >>> from molsysmt.third_party.openmm import build_system_with_fixed_particles
    >>> system = System()
    >>> _ = system.addParticle(12.0)
    >>> fixed = build_system_with_fixed_particles(system, [0])
    >>> fixed.getParticleMass(0).value_in_unit(unit.dalton)
    0.0

    .. admonition:: User guide

       :ref:`Tutorial_Local_energy_minimization`

    .. versionadded:: Unreleased
    """
    from openmm import System

    if not isinstance(molecular_system, System):
        raise ArgumentError("molecular_system", caller=_CALLER)
    size = molecular_system.getNumParticles()
    if np.any(fixed_particle_indices >= size) or len(
        np.unique(fixed_particle_indices)
    ) != len(fixed_particle_indices):
        raise ArgumentError("fixed_particle_indices", caller=_CALLER)
    if molecular_system.getNumConstraints() or any(
        molecular_system.isVirtualSite(index) for index in range(size)
    ):
        raise StructuralInconsistencyError(
            reason="The fixed-particle profile requires an unconstrained model without virtual sites.",
            caller=_CALLER,
        )
    return _fixed_copy(molecular_system, fixed_particle_indices)


def _fixed_copy(molecular_system, fixed_particle_indices, *, omit_constraints=()):
    """Apply a validated partition to an independent minimization System."""
    from openmm import unit

    size = molecular_system.getNumParticles()
    masses = np.array(
        [
            molecular_system.getParticleMass(index).value_in_unit(unit.dalton)
            for index in range(size)
        ]
    )
    if not np.isfinite(masses).all() or np.any(masses < 0):
        raise StructuralInconsistencyError(
            reason="Invalid particle masses.", caller=_CALLER
        )
    fixed = np.zeros(size, dtype=bool)
    fixed[fixed_particle_indices] = True
    copied = molecular_system.__copy__()
    for index in reversed(omit_constraints):
        copied.removeConstraint(index)
    for force in copied.getForces():
        _preserve_force(force, masses, fixed & (masses > 0))
    for index in fixed_particle_indices:
        copied.setParticleMass(int(index), 0.0)
    return copied
