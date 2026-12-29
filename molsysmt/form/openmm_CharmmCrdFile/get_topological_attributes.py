#######################################################################################
########### THE FOLLOWING LINES NEED TO BE CUSTOMIZED FOR EVERY CLASS  ################
#######################################################################################

import types

import numpy as np

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.variables import is_all
from molsysmt.form._query_delegation import group_atom_rows as _group_atom_rows

form = "openmm.CharmmCrdFile"


def _select(values, indices):
    values = np.asarray(values)
    return values.tolist() if is_all(indices) else values[indices].tolist()


def _atom_group_indices(item):
    output = []
    previous_key = None
    group_index = -1
    for segment_id, residue_id in zip(item.segid, item.resno):
        key = (segment_id, residue_id)
        if key != previous_key:
            group_index += 1
            previous_key = key
        output.append(group_index)
    return output


def _group_records(item):
    records = []
    previous_key = None
    for segment_id, residue_id, residue_name in zip(
        item.segid, item.resno, item.resname
    ):
        key = (segment_id, residue_id)
        if key != previous_key:
            records.append((residue_id, residue_name))
            previous_key = key
    return records


@arg_digest(form=form)
def get_atom_index_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting atom index from atom in form openmm.CharmmCrdFile.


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
    return _select(np.arange(item.natom, dtype=np.int64), indices)


@arg_digest(form=form)
def get_atom_id_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting atom id from atom in form openmm.CharmmCrdFile.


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
    return _select(item.atomno, indices)


@arg_digest(form=form)
def get_atom_name_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting atom name from atom in form openmm.CharmmCrdFile.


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
    return _select(item.attype, indices)


@arg_digest(form=form)
def get_atom_type_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting atom type from atom in form openmm.CharmmCrdFile.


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
    from molsysmt.element.atom import get_atom_type_from_atom_name

    values = [get_atom_type_from_atom_name(name) for name in item.attype]
    return _select(values, indices)


@arg_digest(form=form)
def get_group_index_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting group index from atom in form openmm.CharmmCrdFile.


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
    return _select(_atom_group_indices(item), indices)


@arg_digest(form=form)
def get_group_id_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting group id from atom in form openmm.CharmmCrdFile.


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
    return _select(item.resno, indices)


@arg_digest(form=form)
def get_group_name_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting group name from atom in form openmm.CharmmCrdFile.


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
    return _select(item.resname, indices)


@arg_digest(form=form)
def get_group_type_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting group type from atom in form openmm.CharmmCrdFile.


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
    from molsysmt._private.name_resolution import (
        classify_group_name as get_group_type_from_group_name,
    )

    values = [get_group_type_from_group_name(name) for name in item.resname]
    return _select(values, indices)


@arg_digest(form=form)
def get_group_index_from_group(item, indices="all", skip_digestion=False):
    """
    Getting group index from group in form openmm.CharmmCrdFile.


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
    return _select(np.arange(len(_group_records(item)), dtype=np.int64), indices)


@arg_digest(form=form)
def get_group_id_from_group(item, indices="all", skip_digestion=False):
    """
    Getting group id from group in form openmm.CharmmCrdFile.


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
    return _select([record[0] for record in _group_records(item)], indices)


@arg_digest(form=form)
def get_group_name_from_group(item, indices="all", skip_digestion=False):
    """
    Getting group name from group in form openmm.CharmmCrdFile.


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
    return _select([record[1] for record in _group_records(item)], indices)


@arg_digest(form=form)
def get_group_type_from_group(item, indices="all", skip_digestion=False):
    """
    Getting group type from group in form openmm.CharmmCrdFile.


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
    from molsysmt._private.name_resolution import (
        classify_group_name as get_group_type_from_group_name,
    )

    values = [
        get_group_type_from_group_name(record[1]) for record in _group_records(item)
    ]
    return _select(values, indices)


@arg_digest(form=form)
def get_n_atoms_from_atom(item, indices="all", skip_digestion=False):
    """Counting selected atom positions including repetitions."""
    if indices is None:
        return None
    return (
        get_n_atoms_from_system(item, skip_digestion=True)
        if is_all(indices)
        else len(indices)
    )


@arg_digest(form=form)
def get_n_groups_from_atom(item, indices="all", skip_digestion=False):
    """Counting distinct group positions represented by the selected atoms."""
    if indices is None:
        return None
    if is_all(indices):
        return get_n_groups_from_system(item, skip_digestion=True)
    parents = get_group_index_from_atom(item, indices=indices, skip_digestion=True)
    return len(set(parents))


@arg_digest(form=form)
def get_n_groups_from_group(item, indices="all", skip_digestion=False):
    """Counting selected group positions including repetitions."""
    if indices is None:
        return None
    return (
        get_n_groups_from_system(item, skip_digestion=True)
        if is_all(indices)
        else len(indices)
    )


@arg_digest(form=form)
def get_n_atoms_from_group(item, indices="all", skip_digestion=False):
    """Counting atom rows in each selected group."""
    return _group_atom_rows(form, item, indices, "n_atoms")


@arg_digest(form=form)
def get_atom_index_from_group(item, indices="all", skip_digestion=False):
    """Reading original atom positions for each selected group."""
    return _group_atom_rows(form, item, indices, "atom_index")


@arg_digest(form=form)
def get_atom_name_from_group(item, indices="all", skip_digestion=False):
    """Reading atom names in source order within each selected group."""
    return _group_atom_rows(form, item, indices, "atom_name")


@arg_digest(form=form)
def get_atom_id_from_group(item, indices="all", skip_digestion=False):
    """Reading atom serial labels within each selected group."""
    return _group_atom_rows(form, item, indices, "atom_id")


@arg_digest(form=form)
def get_atom_type_from_group(item, indices="all", skip_digestion=False):
    """Reading name-derived atom types within each selected group."""
    return _group_atom_rows(form, item, indices, "atom_type")


@arg_digest(form=form)
def get_n_atoms_from_system(item, skip_digestion=False):
    """Counting stored atoms on a CHARMM coordinate card.

    Parameters
    ----------
    item : openmm.CharmmCrdFile
        Parsed coordinate file with ordered atom records.
    skip_digestion : bool, default=False
        Skip validation for previously checked arguments.

    Returns
    -------
    int
        Number of atoms in the complete inventory.

    .. versionadded:: 1.0.0
    """
    return item.natom


@arg_digest(form=form)
def get_n_groups_from_system(item, skip_digestion=False):
    """Counting contiguous segment and group number combinations on a CHARMM coordinate card.

    Parameters
    ----------
    item : openmm.CharmmCrdFile
        Parsed coordinate file with ordered atom records.
    skip_digestion : bool, default=False
        Skip validation for previously checked arguments.

    Returns
    -------
    int
        Number of groups in the complete inventory.

    .. versionadded:: 1.0.0
    """
    return len(_group_records(item))


# List of functions to be imported
__all__ = [
    name
    for name, obj in globals().items()
    if isinstance(obj, types.FunctionType) and name.startswith("get_")
]
