from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="openmm.Simulation")
@dep_digest("openmm")
def to_openmm_Modeller(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Building a Modeller from the current Simulation pose.

    Parameters
    ----------
    item : molecular system
        OpenMM Simulation with a topology and a live Context.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Retain each selected atom once in topology order.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Use 'all' or select structure zero once.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    openmm.Modeller
        Detached topology, current box vectors and selected positions.

    Notes
    -----
    One snapshot supplies the coordinates and box of the selected atoms.
    The original topology stays unchanged. Time and velocities are omitted.

    .. admonition:: User guide

        See :ref:`Tutorial_Form_openmm_Simulation`.

    .. versionadded:: 1.0.0
    """

    from openmm.app import Modeller

    from ._pose import selected_pose

    topology, positions = selected_pose(
        item, atom_indices, structure_indices, to_openmm_Modeller
    )
    return Modeller(topology, positions)
