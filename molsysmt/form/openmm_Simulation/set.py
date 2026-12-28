"""Assign Simulation positions through the verified Context particle axis."""

from molsysmt._private.argdigest import arg_digest

from ._pose import check_particle_count

__all__ = ["set_coordinates_to_atom", "set_coordinates_to_system"]


@arg_digest(form="openmm.Simulation")
def set_coordinates_to_atom(
    item, indices="all", value=None, skip_digestion=False, *, structure_indices="all"
):
    """Setting selected positions in the current OpenMM Simulation.

    Parameters
    ----------
    item : openmm.Simulation
        Live Simulation with one topology atom per Context particle.
    indices : str or list of int, default='all'
        Distinct atom positions in assignment order.
    value : quantity or None, default=None
        Required lengths of shape (1, n_selected_atoms, 3). Positions are
        converted to nm. Other particles keep their positions.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    structure_indices : str or list of int, default='all'
        The current structure, either 'all' or [0].

    Notes
    -----
    Assignment changes the live Context without advancing the integrator,
    applying constraints or changing velocities.

    .. versionadded:: 1.0.0
    """
    from ..openmm_Context.set import set_coordinates_to_atom as assign

    check_particle_count(item, set_coordinates_to_atom)
    assign(
        item.context,
        indices=indices,
        value=value,
        structure_indices=structure_indices,
        skip_digestion=True,
    )


@arg_digest(form="openmm.Simulation")
def set_coordinates_to_system(
    item, value=None, skip_digestion=False, *, structure_indices="all"
):
    """Replacing all positions in the current OpenMM Simulation.

    Parameters
    ----------
    item : openmm.Simulation
        Live Simulation with one topology atom per Context particle.
    value : quantity or None, default=None
        Required lengths of shape (1, n_atoms, 3) in particle order.
        OpenMM stores the positions in nm.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    structure_indices : str or list of int, default='all'
        The current structure, either 'all' or [0].

    .. versionadded:: 1.0.0
    """
    set_coordinates_to_atom(
        item, value=value, structure_indices=structure_indices, skip_digestion=True
    )
