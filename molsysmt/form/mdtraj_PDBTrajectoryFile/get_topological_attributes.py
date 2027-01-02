import types

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.variables import is_all
from molsysmt.form._mdtraj_file import reader_inventory_getters, reader_topology

from .attributes import attributes

form = "mdtraj.PDBTrajectoryFile"


def _topology(item):
    return reader_topology(item, item.positions.shape[1], _topology)


globals().update(
    reader_inventory_getters(
        form, attributes, _topology, {"atom", "group", "chain", "bond", "system"}
    )
)


@arg_digest(form=form)
def get_atom_index_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting atom index from atom in form mdtraj.PDBTrajectoryFile.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.


    .. versionadded:: 1.0.0
    """
    if indices is None:
        return None
    if is_all(indices):
        return list(range(item.topology.n_atoms))
    return list(indices)


@arg_digest(form=form)
def get_n_atoms_from_system(item, skip_digestion=False):
    """
    Getting n atoms from system in form mdtraj.PDBTrajectoryFile.


    Parameters
    ----------
    item : molecular system
        Argument item.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.


    .. versionadded:: 1.0.0
    """
    return _topology(item).n_atoms


@arg_digest(form=form)
def get_n_groups_from_atom(item, indices="all", skip_digestion=False):
    """Counting distinct provider groups represented by the selected atoms."""
    from ..mdtraj_Topology import get_n_groups_from_atom as count

    return count(_topology(item), indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_n_groups_from_system(item, skip_digestion=False):
    """Counting groups in the reader's shared topology without loading coordinates."""
    return _topology(item).n_residues


# List of functions to be imported
__all__ = [
    name
    for name, obj in globals().items()
    if isinstance(obj, types.FunctionType) and name.startswith("get_")
]
