from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="mdtraj.Trajectory")
@dep_digest("mdtraj")
@dep_digest("openmm")
def to_openmm_Modeller(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from mdtraj.Trajectory to openmm.Modeller.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    openmm.Modeller
        Resulting object in openmm.Modeller form.


    .. versionadded:: 1.0.0
    """

    from molsysmt.form.openmm_Topology.to_openmm_Modeller import (
        to_openmm_Modeller as openmm_Topology_to_openmm_Modeller,
    )

    from ._openmm_pose import selected_pose

    topology, coordinates = selected_pose(
        item, atom_indices, structure_indices, to_openmm_Modeller
    )
    return openmm_Topology_to_openmm_Modeller(
        topology, coordinates=coordinates, skip_digestion=True
    )
