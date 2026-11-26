import numpy as np
from depdigest import dep_digest

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import ArgumentError

_PIN_POTENTIAL = {
    True: "0.5*k*periodicdistance(x, y, z, x0, y0, z0)^2",
    False: "0.5*k*((x-x0)^2 + (y-y0)^2 + (z-z0)^2)",
}


@arg_digest()
@dep_digest("openmm")
def pin_atoms(
    molecular_system,
    selection="all",
    force_constant="5000 kilojoules/(mol*nanometers**2)",
    pbc=True,
    return_force=False,
    syntax="MolSysMT",
    skip_digestion=False,
    *,
    force_group=None,
):
    """
    Pinning selected atoms to fixed Cartesian positions using harmonic restraints in OpenMM.


    Parameters
    ----------
    molecular_system : molecular system
        Molecular system in any supported MolSysMT format.
    selection : str, list, tuple, or numpy.ndarray, default='all'
        Selection string or boolean/integer array specifying elements.
    force_constant : object, default='5000 kilojoules/(mol*nanometers**2)'
        Argument force_constant.
    pbc : bool, default=True
        Whether to take periodic boundary conditions into account.
    return_force : object, default=False
        Argument return_force.
    syntax : str, default='MolSysMT'
        Selection syntax used to evaluate `selection` (e.g., 'MolSysMT', 'MDTraj').
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    force_group : int or None, default=None
        OpenMM force group from 0 to 31. Assign a dedicated group to query the
        restraint energy separately. None keeps the engine's default group.

    Returns
    -------
    openmm.CustomExternalForce
        The added pinning restraint force instance.


    .. versionadded:: 1.0.0
    """

    from openmm import CustomExternalForce
    from openmm import unit as u

    from molsysmt import get, get_form, select

    atom_indices = select(molecular_system, selection=selection, syntax=syntax)
    coordinates_minimum = get(
        molecular_system, element="atom", selection=atom_indices, coordinates=True
    )[0]

    force_constant = puw.convert(
        force_constant,
        to_unit=u.kilojoule_per_mole / (u.nanometer**2),
        to_form="openmm.unit",
    )
    coordinates_minimum = puw.convert(
        coordinates_minimum, to_unit=u.nanometer, to_form="openmm.unit"
    )

    force = CustomExternalForce(_PIN_POTENTIAL[pbc])
    if force_group is not None:
        force.setForceGroup(force_group)
    force.addGlobalParameter("k", force_constant)
    force.addPerParticleParameter("x0")
    force.addPerParticleParameter("y0")
    force.addPerParticleParameter("z0")

    n_atoms_in_coordinates_minimum = coordinates_minimum.shape[0]

    if n_atoms_in_coordinates_minimum == 1:
        for ii, atom_index in enumerate(atom_indices):
            force.addParticle(atom_index, coordinates_minimum[0])
    else:
        for ii, atom_index in enumerate(atom_indices):
            force.addParticle(atom_index, coordinates_minimum[ii])

    if not return_force:
        form_in = get_form(molecular_system)
        if form_in == "openmm.Context":
            context = molecular_system
            index_force = context.getSystem().addForce(force)
            context.reinitialize(preserveState=True)
            return index_force
        elif form_in == "openmm.Simulation":
            simulation = molecular_system
            index_force = simulation.system.addForce(force)
            simulation.context.reinitialize(preserveState=True)
            return index_force
    else:
        return force


@arg_digest()
@dep_digest("openmm")
def set_pinned_atom_centers(
    molecular_system, force_index, atom_indices, coordinates, skip_digestion=False
):
    """Updating the centers of an existing OpenMM positional restraint.

    Parameters
    ----------
    molecular_system : openmm.Context or openmm.Simulation
        Live model that owns the previously installed pinning force.
    force_index : int
        Force index returned by ``pin_atoms``.
    atom_indices : array-like of int
        Exact restrained particle indices on the live model's atom axis. Their
        order defines the rows of ``coordinates``. Apply any preparation map
        before calling this operation.
    coordinates : quantity
        Finite length coordinates for one set of centers, shaped (n_atoms, 3).
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    None
        Centers are applied to the live context. Its positions, velocities,
        force membership, force group and distance convention are preserved.

    Raises
    ------
    ArgumentError
        If the force, axis or center coordinates do not match the live model.

    .. versionadded:: 1.0.0
    """
    from openmm import Context, CustomExternalForce
    from openmm.app import Simulation

    caller = "molsysmt.third_party.openmm.forces.set_pinned_atom_centers"
    context = (
        molecular_system.context
        if isinstance(molecular_system, Simulation)
        else molecular_system
    )
    if not isinstance(context, Context):
        raise ArgumentError(
            "molecular_system",
            caller=caller,
            message="Supply a live OpenMM Context or Simulation.",
        )
    system = context.getSystem()
    if force_index < 0 or force_index >= system.getNumForces():
        raise ArgumentError("force_index", value=force_index, caller=caller)
    force = system.getForce(force_index)
    if (
        not isinstance(force, CustomExternalForce)
        or force.getEnergyFunction() not in _PIN_POTENTIAL.values()
        or [
            force.getPerParticleParameterName(i)
            for i in range(force.getNumPerParticleParameters())
        ]
        != ["x0", "y0", "z0"]
    ):
        raise ArgumentError(
            "force_index",
            caller=caller,
            message="The force must be a pin_atoms positional restraint.",
        )
    previous = [force.getParticleParameters(i) for i in range(force.getNumParticles())]
    members = {particle for particle, _ in previous}
    indices = np.asarray(atom_indices)
    if (
        indices.ndim != 1
        or indices.dtype.kind not in "iu"
        or len(indices) != len(previous)
        or set(indices) != members
    ):
        raise ArgumentError(
            "atom_indices",
            caller=caller,
            message="Provide every restrained particle exactly once.",
        )
    if coordinates is None:
        raise ArgumentError("coordinates", caller=caller)
    centers = np.asarray(puw.get_value(coordinates, to_unit="nm"), dtype=float)
    if centers.shape == (1, len(indices), 3):
        centers = centers[0]
    if centers.shape != (len(indices), 3) or not np.isfinite(centers).all():
        raise ArgumentError(
            "coordinates",
            caller=caller,
            message="Provide one finite Cartesian center per restrained particle.",
        )
    by_particle = dict(zip(indices, centers.tolist(), strict=True))
    try:
        for i, (particle, _) in enumerate(previous):
            force.setParticleParameters(i, particle, by_particle[particle])
        force.updateParametersInContext(context)
    except Exception as error:
        for i, (particle, parameters) in enumerate(previous):
            force.setParticleParameters(i, particle, parameters)
        try:
            force.updateParametersInContext(context)
        except Exception as rollback_error:
            error.add_note(
                f"OpenMM could not restore restraint parameters in the context: {rollback_error}"
            )
        raise
