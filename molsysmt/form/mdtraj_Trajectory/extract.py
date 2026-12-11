from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.variables import is_all


@arg_digest(form="mdtraj.Trajectory")
@dep_digest("mdtraj")
def extract(
    item,
    atom_indices="all",
    structure_indices="all",
    copy_if_all=True,
    skip_digestion=False,
):
    """
    Extracting a subset of elements or structures from form mdtraj.Trajectory.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    copy_if_all : object, default=True
        Argument copy_if_all.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    mdtraj.Trajectory
        Resulting object in mdtraj.Trajectory form.


    .. versionadded:: 1.0.0
    """

    if is_all(atom_indices) and is_all(structure_indices):
        if copy_if_all:
            from copy import deepcopy

            tmp_item = deepcopy(item)
        else:
            tmp_item = item
    else:
        tmp_item = item
        if not is_all(atom_indices):
            # MDTraj retains source-sorted inventory; submit that same order
            # to its topology subsetter as well as its coordinate slicer.
            from molsysmt.form.mdtraj_Topology._selection import retained_atoms

            tmp_item = tmp_item.atom_slice(retained_atoms(item, atom_indices, extract))
        if not is_all(structure_indices):
            tmp_item = tmp_item.slice(structure_indices)

    return tmp_item
