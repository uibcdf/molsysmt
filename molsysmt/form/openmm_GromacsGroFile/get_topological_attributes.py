#######################################################################################
########### THE FOLLOWING LINES NEED TO BE CUSTOMIZED FOR EVERY CLASS  ################
#######################################################################################

import types

import numpy as np

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.variables import is_all
from molsysmt.form._query_delegation import group_atom_rows as _group_atom_rows

form = "openmm.GromacsGroFile"


def _build_group_info(item):
    """Return (group_index_per_atom, group_ids, group_names) from consecutive residue grouping."""
    group_index_per_atom = []
    group_ids = []
    group_names = []
    prev = None
    g_idx = -1
    for resid, resname in zip(item.residueIds, item.residueNames):
        curr = (resid, resname)
        if curr != prev:
            g_idx += 1
            group_ids.append(str(resid))
            group_names.append(resname)
            prev = curr
        group_index_per_atom.append(g_idx)
    return np.array(group_index_per_atom), group_ids, group_names


## atom


@arg_digest(form=form)
def get_atom_index_from_atom(
    item, indices="all", structure_indices="all", skip_digestion=False
):
    """
    Getting atom index from atom in form openmm.GromacsGroFile.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.


    .. versionadded:: 1.0.0
    """
    n_atoms = len(item.atomNames)
    output = np.arange(n_atoms)
    if not is_all(indices):
        output = output[indices]
    return output


@arg_digest(form=form)
def get_atom_name_from_atom(
    item, indices="all", structure_indices="all", skip_digestion=False
):
    """
    Getting atom name from atom in form openmm.GromacsGroFile.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.


    .. versionadded:: 1.0.0
    """
    output = np.array(item.atomNames)
    if not is_all(indices):
        output = output[indices]
    return output.tolist()


@arg_digest(form=form)
def get_group_index_from_atom(
    item, indices="all", structure_indices="all", skip_digestion=False
):
    """
    Getting group index from atom in form openmm.GromacsGroFile.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.


    .. versionadded:: 1.0.0
    """
    group_index_per_atom, _, _ = _build_group_info(item)
    if not is_all(indices):
        group_index_per_atom = group_index_per_atom[indices]
    return group_index_per_atom.tolist()


@arg_digest(form=form)
def get_group_id_from_atom(
    item, indices="all", structure_indices="all", skip_digestion=False
):
    """
    Getting group id from atom in form openmm.GromacsGroFile.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.


    .. versionadded:: 1.0.0
    """
    group_index_per_atom, group_ids, _ = _build_group_info(item)
    if not is_all(indices):
        group_index_per_atom = group_index_per_atom[indices]
    return [group_ids[i] for i in group_index_per_atom]


@arg_digest(form=form)
def get_group_name_from_atom(
    item, indices="all", structure_indices="all", skip_digestion=False
):
    """
    Getting group name from atom in form openmm.GromacsGroFile.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.


    .. versionadded:: 1.0.0
    """
    group_index_per_atom, _, group_names = _build_group_info(item)
    if not is_all(indices):
        group_index_per_atom = group_index_per_atom[indices]
    return [group_names[i] for i in group_index_per_atom]


@arg_digest(form=form)
def get_group_type_from_atom(
    item, indices="all", structure_indices="all", skip_digestion=False
):
    """
    Getting group type from atom in form openmm.GromacsGroFile.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.


    .. versionadded:: 1.0.0
    """
    from molsysmt._private.name_resolution import (
        classify_group_name as get_group_type_from_group_name,
    )

    group_index_per_atom, _, group_names = _build_group_info(item)
    if not is_all(indices):
        group_index_per_atom = group_index_per_atom[indices]
    return [
        get_group_type_from_group_name(group_names[i]) for i in group_index_per_atom
    ]


## group


@arg_digest(form=form)
def get_group_id_from_group(
    item, indices="all", structure_indices="all", skip_digestion=False
):
    """
    Getting group id from group in form openmm.GromacsGroFile.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.


    .. versionadded:: 1.0.0
    """
    _, group_ids, _ = _build_group_info(item)
    if not is_all(indices):
        return [group_ids[i] for i in indices]
    return group_ids


@arg_digest(form=form)
def get_group_name_from_group(
    item, indices="all", structure_indices="all", skip_digestion=False
):
    """
    Getting group name from group in form openmm.GromacsGroFile.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.


    .. versionadded:: 1.0.0
    """
    _, _, group_names = _build_group_info(item)
    if not is_all(indices):
        return [group_names[i] for i in indices]
    return group_names


@arg_digest(form=form)
def get_group_type_from_group(
    item, indices="all", structure_indices="all", skip_digestion=False
):
    """
    Getting group type from group in form openmm.GromacsGroFile.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.


    .. versionadded:: 1.0.0
    """
    from molsysmt._private.name_resolution import (
        classify_group_name as get_group_type_from_group_name,
    )

    _, _, group_names = _build_group_info(item)
    if not is_all(indices):
        group_names = [group_names[i] for i in indices]
    return [get_group_type_from_group_name(name) for name in group_names]


## system


@arg_digest(form=form)
def get_n_atoms_from_atom(
    item, indices="all", structure_indices="all", skip_digestion=False
):
    """Counting selected atom positions including repetitions."""
    if indices is None:
        return None
    return (
        get_n_atoms_from_system(item, skip_digestion=True)
        if is_all(indices)
        else len(indices)
    )


@arg_digest(form=form)
def get_n_groups_from_atom(
    item, indices="all", structure_indices="all", skip_digestion=False
):
    """Counting distinct group positions represented by the selected atoms."""
    if indices is None:
        return None
    if is_all(indices):
        return get_n_groups_from_system(item, skip_digestion=True)
    parents = get_group_index_from_atom(item, indices=indices, skip_digestion=True)
    return len(set(parents))


@arg_digest(form=form)
def get_n_groups_from_group(
    item, indices="all", structure_indices="all", skip_digestion=False
):
    """Counting selected group positions including repetitions."""
    if indices is None:
        return None
    return (
        get_n_groups_from_system(item, skip_digestion=True)
        if is_all(indices)
        else len(indices)
    )


@arg_digest(form=form)
def get_group_index_from_group(
    item, indices="all", structure_indices="all", skip_digestion=False
):
    """Returning group positions in the order of consecutive GRO records."""
    if indices is None:
        return None
    if is_all(indices):
        return list(range(get_n_groups_from_system(item, skip_digestion=True)))
    return list(indices)


@arg_digest(form=form)
def get_n_atoms_from_group(
    item, indices="all", structure_indices="all", skip_digestion=False
):
    """Counting atom rows in each selected group."""
    return _group_atom_rows(form, item, indices, "n_atoms")


@arg_digest(form=form)
def get_atom_index_from_group(
    item, indices="all", structure_indices="all", skip_digestion=False
):
    """Reading original atom positions for each selected group."""
    return _group_atom_rows(form, item, indices, "atom_index")


@arg_digest(form=form)
def get_atom_name_from_group(
    item, indices="all", structure_indices="all", skip_digestion=False
):
    """Reading atom names in source order within each selected group."""
    return _group_atom_rows(form, item, indices, "atom_name")


@arg_digest(form=form)
def get_n_atoms_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting n atoms from system in form openmm.GromacsGroFile.


    Parameters
    ----------
    item : molecular system
        Argument item.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.


    .. versionadded:: 1.0.0
    """
    return len(item.atomNames)


@arg_digest(form=form)
def get_n_groups_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting n groups from system in form openmm.GromacsGroFile.


    Parameters
    ----------
    item : molecular system
        Argument item.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.


    .. versionadded:: 1.0.0
    """
    group_index_per_atom, _, _ = _build_group_info(item)
    return int(group_index_per_atom[-1]) + 1


# List of functions to be imported
__all__ = [
    name
    for name, obj in globals().items()
    if isinstance(obj, types.FunctionType) and name.startswith("get_")
]
