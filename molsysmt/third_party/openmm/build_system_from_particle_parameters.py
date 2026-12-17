"""Compile a complete native particle table directly into an OpenMM System."""

from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import ArgumentError
from molsysmt._recorda import recorded_call

from . import _particle_transfer as transfer


@recorded_call(transfer.BUILD, "molecular_mechanics", rejection=transfer.rejection)
@arg_digest()
@dep_digest("openmm")
def build_system_from_particle_parameters(
    particle_parameters,
    *,
    non_bonded_method,
    return_recorda=False,
    skip_digestion=False,
):
    """Building an OpenMM System directly from a complete native particle table.

    Parameters
    ----------
    particle_parameters : dict
        Complete, unit-bearing particle table as returned by get_particle_parameters
        or by a native particle_parameters query. Map each atom to a distinct
        particle. Every other particle requires a virtual site definition.
    non_bonded_method : str
        Explicit calculation method. Only 'no cutoff' is supported.
    return_recorda : bool, default=False
        Return the ordinary result together with its Recorda operation view.
    skip_digestion : bool, default=False
        Skip argument digestion only for validated inputs.

    Returns
    -------
    openmm.System or tuple
        Independent System in particle order. With return_recorda, the second
        item is the operation view.

    Raises
    ------
    ArgumentError
        If the table, units, maps or requested calculation method are invalid.
    StructuralInconsistencyError
        If term coverage is incomplete or the model requires unsupported physics.

    Notes
    -----
    This experimental operation applies the declared terms directly. Supply
    Lorentz-Berthelot mixing, explicit exceptions, harmonic bonds and angles,
    periodic torsions, distance constraints and virtual sites. Use empty
    tables and an empty site list for known absences. Each target distance
    is applied in nm independently of any harmonic bond on the same pair.
    OpenMM rejects a constraint between a mobile and a fixed particle.
    Virtual sites can use weighted averages, out-of-plane rules or local
    coordinates. Preserve parent order. After setting positions directly
    on a live Context, call computeVirtualSites() before measuring forces.
    All spatial interactions must be nonperiodic. The System uses force
    group zero without a center-of-mass motion remover. Keep torsion labels
    and the particle map separately. OpenMM uses only the ordered quartets,
    periodicities, phases and amplitudes. The caller must establish that the
    table describes the intended chemical state and pose axes.

    See Also
    --------
    molsysmt.third_party.openmm.get_particle_parameters
    molsysmt.third_party.openmm.build_parameterized_system

    Examples
    --------
    >>> import molsysmt as msm
    >>> bridge = msm.third_party.openmm
    >>> source = msm.build.build_peptide("AceAlaNme")
    >>> model = bridge.build_parameterized_system(
    ...     source, {}, constraints="hbonds", remove_cm_motion=False)
    >>> table = bridge.get_particle_parameters(source, model)
    >>> system = bridge.build_system_from_particle_parameters(
    ...     table, non_bonded_method="no cutoff")
    >>> system.getNumParticles(), system.getNumConstraints()
    (22, 12)
    >>> msm.molecular_mechanics.get_degrees_of_freedom(system)
    54

    .. admonition:: User guide

       See :ref:`Tutorial_OpenMM_particle_transfer` for particle order and units.

    .. versionadded:: Unreleased
    """
    from molsysmt.native._particle_parameters import normalize

    if not isinstance(non_bonded_method, str) or non_bonded_method.lower() not in {
        "no cutoff",
        "nocutoff",
        "no_cutoff",
        "no-cutoff",
    }:
        raise ArgumentError(
            "non_bonded_method",
            caller=transfer.BUILD,
            message="Use 'no cutoff' for explicit particle transfer.",
        )
    if particle_parameters is None:
        raise ArgumentError("particle_parameters", caller=transfer.BUILD)
    block = normalize(particle_parameters, None, transfer.BUILD)
    system = transfer.build_system(block)
    transfer.completed(transfer.BUILD, block, system)
    return system
