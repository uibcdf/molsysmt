import importlib
import types

import numpy as np

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.variables import is_all

from ._delegated_getter import make_delegated_getter

form = "molsysmt.MolSysBuilder"


@arg_digest(form=form)
def get_n_atoms_from_system(item, skip_digestion=False):
    """
    Getting n atoms from system in form molsysmt.MolSysBuilder.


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
    return item.topology.n_atoms


@arg_digest(form=form)
def get_n_structures_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Counting the selected structures of a molecular system builder.

    Parameters
    ----------
    item : molsysmt.MolSysBuilder
        Builder supplying the structure axis.
    structure_indices : int, list, tuple, numpy.ndarray or None, default='all'
        Zero-based rows to include in order. None suppresses the query.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    int or None
        Number of selected rows including repetitions, or None if suppressed.

    .. versionadded:: 1.0.0
    """
    if structure_indices is None:
        return None
    if is_all(structure_indices):
        return item.n_structures
    return len(structure_indices)


@arg_digest(form=form)
def get_structure_id_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting the structure labels from the builder in selection order.

    Parameters
    ----------
    item : molsysmt.MolSysBuilder
        Builder supplying the structure axis.
    structure_indices : int, list, tuple, numpy.ndarray or None, default='all'
        Zero-based rows to include in order. None suppresses the query.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    list or None
        Selected labels, an empty list if unavailable, or None if suppressed.

    .. versionadded:: 1.0.0
    """
    values = item.structures.structure_id
    if structure_indices is None:
        return None
    if values is None:
        return []
    values = np.asarray(values)
    if is_all(structure_indices):
        return values.tolist()
    return values[structure_indices].tolist()


@arg_digest(form=form)
def get_time_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting the times of the selected structures in the builder.

    Parameters
    ----------
    item : molsysmt.MolSysBuilder
        Builder supplying the structure axis.
    structure_indices : int, list, tuple, numpy.ndarray or None, default='all'
        Zero-based rows to include in order. None suppresses the query.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    quantity or None
        Times in picoseconds in selection order, or None if unavailable.

    .. versionadded:: 1.0.0
    """
    values = item.structures.time
    if values is None or structure_indices is None:
        return None
    if is_all(structure_indices):
        return values
    return values[structure_indices]


@arg_digest(form=form)
def get_box_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting the periodic boxes of the selected structures in the builder.

    Parameters
    ----------
    item : molsysmt.MolSysBuilder
        Builder supplying the structure axis.
    structure_indices : int, list, tuple, numpy.ndarray or None, default='all'
        Zero-based rows to include in order. None suppresses the query.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    quantity or None
        Box matrices in nanometers in selection order, or None if unavailable.

    .. versionadded:: 1.0.0
    """
    values = item.structures.box
    if values is None or structure_indices is None:
        return None
    if is_all(structure_indices):
        return values
    return values[structure_indices]


@arg_digest(form=form)
def get_coordinates_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting the coordinates of the selected structures in the builder.

    Parameters
    ----------
    item : molsysmt.MolSysBuilder
        Builder supplying the structure axis.
    structure_indices : int, list, tuple, numpy.ndarray or None, default='all'
        Zero-based rows to include in order. None suppresses the query.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    quantity or None
        Coordinates in nanometers with shape (n_selected, n_atoms, 3),
        or None if unavailable.

    .. versionadded:: 1.0.0
    """
    values = item.structures.coordinates
    if values is None or structure_indices is None:
        return None
    if is_all(structure_indices):
        return values
    return values[structure_indices]


_target_module = importlib.import_module(
    "molsysmt.form.molsysmt_Structures.get_structural_attributes"
)
for _name in _target_module.__all__:
    if _name not in globals():
        globals()[_name] = make_delegated_getter(
            _name,
            getattr(_target_module, _name),
            "structures",
        )

__all__ = [
    name
    for name, obj in globals().items()
    if isinstance(obj, types.FunctionType) and name.startswith("get_")
]

del _name, _target_module


@arg_digest(form=form)
def get_structure_chemical_state_index_from_system(
    item, structure_indices="all", skip_digestion=False
):
    """Reading the builder's declared structure-to-state association.

    Parameters
    ----------
    item : molsysmt.MolSysBuilder
        Builder retaining explicit associations copied from its source system.
    structure_indices : str or array-like of int, default='all'
        Structure positions in requested order, including repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    Returns
    -------
    list
        Nullable state positions under the existing single-state convention.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form.molsysmt_MolSys import (
        get_structure_chemical_state_index_from_system as read,
    )

    return read(
        item._query_view(), structure_indices=structure_indices, skip_digestion=True
    )


__all__ = [name for name in globals() if name.startswith("get_")]
