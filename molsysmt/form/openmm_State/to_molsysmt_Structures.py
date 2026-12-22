from molsysmt._private.argdigest import arg_digest

from .get_structural_attributes import (
    get_box_from_system,
    get_coordinates_from_atom,
    get_time_from_system,
    get_velocities_from_atom,
)


@arg_digest(form="openmm.State")
def to_molsysmt_Structures(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Reading a single OpenMM State snapshot into native structures.

    Parameters
    ----------
    item : molecular system
        OpenMM State with the fields requested at capture time.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Keep selected particles in the requested order, including repeats.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Select structure zero, repeat it or supply an empty sequence.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysmt.Structures
        Selected vectors, time and box in the configured standard units.

    Notes
    -----
    Coordinates and velocities are independent optional fields. Each missing
    field remains None. A State without particle data only supplies time and box.
    The conversion report identifies omitted observations such as captured
    forces and energies. Recorda keeps the simulation step as provenance.

    Examples
    --------
    >>> import molsysmt as msm
    >>> import openmm as mm
    >>> from openmm import unit
    >>> system = mm.System()
    >>> _ = system.addParticle(12.0)
    >>> integrator = mm.VerletIntegrator(0.001)
    >>> platform = mm.Platform.getPlatformByName("Reference")
    >>> context = mm.Context(system, integrator, platform)
    >>> context.setPositions([[0.1, 0.2, 0.3]] * unit.nanometer)
    >>> state = context.getState(getPositions=True)
    >>> series = msm.convert(state, to_form="molsysmt.Structures", structure_indices=[0, 0])
    >>> assert series.coordinates.shape == (2, 1, 3)
    >>> assert series.velocities is None
    >>> del context

    .. admonition:: User guide

        See :ref:`Tutorial_Form_openmm_State`.

    .. versionadded:: 1.0.0
    """

    from molsysmt.native.structures import Structures

    from ._snapshot import record_snapshot, selected_axes

    atoms, models = selected_axes(
        item, atom_indices, structure_indices, to_molsysmt_Structures
    )
    coordinates = get_coordinates_from_atom(
        item, indices=atoms, structure_indices=models, skip_digestion=True
    )
    velocities = get_velocities_from_atom(
        item, indices=atoms, structure_indices=models, skip_digestion=True
    )
    box = get_box_from_system(item, structure_indices=models, skip_digestion=True)
    time = get_time_from_system(item, structure_indices=models, skip_digestion=True)
    result = Structures(
        coordinates=coordinates,
        velocities=velocities,
        time=time,
        box=box,
        skip_digestion=True,
    )
    record_snapshot(
        item,
        coordinates=coordinates is not None,
        velocities=velocities is not None,
        cell=box is not None,
        projection=("molsysmt.Structures", atoms, models),
    )
    return result
