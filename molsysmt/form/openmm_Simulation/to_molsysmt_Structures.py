from molsysmt._private.argdigest import arg_digest


@arg_digest(form="openmm.Simulation")
def to_molsysmt_Structures(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Reading a single OpenMM Simulation snapshot into native structures.

    Parameters
    ----------
    item : molecular system
        OpenMM Simulation with a topology and a live Context.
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
    One call to getState supplies positions, velocities, time and box vectors.
    The arrays are independent of subsequent changes to the Context.

    .. admonition:: User guide

        See :ref:`Tutorial_Form_openmm_Simulation`.

    .. versionadded:: 1.0.0
    """

    from ..openmm_Context.to_molsysmt_Structures import (
        to_molsysmt_Structures as from_context,
    )
    from ._pose import check_particle_count

    check_particle_count(item, to_molsysmt_Structures)
    return from_context(
        item.context,
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        skip_digestion=True,
    )
