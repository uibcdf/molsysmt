import types

import numpy as np

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import FormatError
from molsysmt._private.variables import is_all

from ._bonds import _read_bonds

form = "molsysmt.ViewerJSON"


def _atoms_dict(item):
    return item.data.get("atoms", {}) or {}


def _bonds_dict(item):
    return _read_bonds(
        item.data.get("bonds"),
        n_atoms=get_n_atoms_from_system(item, skip_digestion=True),
    )


def _structures_list(item):
    frames = item.data.get(
        "structures", item.data.get("estructures", item.data.get("frames", None))
    )
    if frames is None:
        return []
    return frames


def _atom_count(item):
    """Use populated atom columns, falling back to a coordinates-only payload."""
    count = None
    for field, values in _atoms_dict(item).items():
        if values is None:
            continue
        if not isinstance(values, list):
            raise FormatError(reason=f"ViewerJSON atom {field} must be a list.")
        if not values:
            continue
        if count is not None and count != len(values):
            raise FormatError(
                reason=f"ViewerJSON atom {field} must have one value per atom."
            )
        count = len(values)
    if count is not None:
        return count
    rows = _structures_list(item)
    if (
        rows
        and isinstance(rows[0], dict)
        and isinstance(rows[0].get("coordinates"), list)
    ):
        return len(rows[0]["coordinates"])
    return 0


def _normalize_list(values, length):
    if values is None or len(values) == 0:
        return np.full(length, None, dtype=object)
    array = np.asarray(values, dtype=object)
    if array.shape != (length,):
        raise FormatError(reason="ViewerJSON requires one scalar per column row.")
    return array


def _atom_labels(item, field, indices):
    from molsysmt.basic._index_validation import validate_element_indices

    indices = validate_element_indices(
        item, indices, "atom", "indices", form, count_getter=lambda _: _atom_count(item)
    )
    values = _atoms_dict(item).get(field)
    if not values:
        return None
    positions = range(len(values)) if is_all(indices) else indices
    return [None if values[i] is None else str(values[i]) for i in positions]


@arg_digest(form=form)
def get_atom_name_from_atom(item, indices="all", skip_digestion=False):
    """Reading atom names from the graphics atom table.

    Parameters
    ----------
    item : molsysmt.ViewerJSON
        Resident graphics payload.
    indices : int, list, tuple or numpy.ndarray, default='all'
        Atom positions in output order.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    list or None
        Selected atom names in source spelling, or None for an absent column.

    .. versionadded:: 1.0.0
    """
    return _atom_labels(item, "atom_name", indices)


@arg_digest(form=form)
def get_atom_id_from_atom(item, indices="all", skip_digestion=False):
    """Reading atom ID labels from the graphics atom table.

    Parameters
    ----------
    item : molsysmt.ViewerJSON
        Resident graphics payload.
    indices : int, list, tuple or numpy.ndarray, default='all'
        Atom positions in output order.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    list or None
        Selected atom ID labels in source spelling, or None for an absent column.

    .. versionadded:: 1.0.0
    """
    return _atom_labels(item, "atom_id", indices)


@arg_digest(form=form)
def get_atom_type_from_atom(item, indices="all", skip_digestion=False):
    """Reading element symbols from the graphics atom table.

    Parameters
    ----------
    item : molsysmt.ViewerJSON
        Resident graphics payload.
    indices : int, list, tuple or numpy.ndarray, default='all'
        Atom positions in output order.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    list or None
        Selected element symbols in source spelling, or None for an absent column.

    .. versionadded:: 1.0.0
    """
    return _atom_labels(item, "element_symbol", indices)


@arg_digest(form=form)
def get_n_atoms_from_system(item, skip_digestion=False):
    """
    Getting n atoms from system in form molsysmt.ViewerJSON.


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
    return _atom_count(item)


@arg_digest(form=form)
def get_n_bonds_from_system(item, skip_digestion=False):
    """
    Getting n bonds from system in form molsysmt.ViewerJSON.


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


    Notes
    -----
    Flat bonds, aligned legacy indexA/indexB columns and a unique sets wrapper
    describe one bond population. Multiple sets, contradictory endpoint encodings
    or misaligned columns raise FormatError; select one set explicitly on a copy.

    .. versionadded:: 1.0.0
    """
    bonds = _bonds_dict(item)
    return len(bonds["atom_pairs"])


@arg_digest(form=form)
def get_formal_charge_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting formal charge from atom in form molsysmt.ViewerJSON.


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
    atoms = _atoms_dict(item)
    values = _normalize_list(
        atoms.get("formal_charge", None),
        get_n_atoms_from_system(item, skip_digestion=True),
    )
    if is_all(indices):
        return values.tolist()
    return values[indices].tolist()


@arg_digest(form=form)
def get_partial_charge_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting partial charge from atom in form molsysmt.ViewerJSON.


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
    atoms = _atoms_dict(item)
    values = atoms.get("partial_charge", None)
    if values is None:
        return None
    values = _normalize_list(values, get_n_atoms_from_system(item, skip_digestion=True))
    if is_all(indices):
        return values.tolist()
    return values[indices].tolist()


@arg_digest(form=form)
def get_partial_charge_from_system(item, skip_digestion=False):
    """Reading all stored partial charges in ViewerJSON atom order.

    Parameters
    ----------
    item : molsysmt.ViewerJSON
        Viewer document with an optional partial charge column.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    list or None
        One value per atom in elementary charge units, or None for an absent column.

    .. versionadded:: 1.0.0
    """
    return get_partial_charge_from_atom(item, skip_digestion=True)


@arg_digest(form=form)
def get_bond_index_from_bond(item, indices="all", skip_digestion=False):
    """
    Getting bond index from bond in form molsysmt.ViewerJSON.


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


    Notes
    -----
    Flat bonds, aligned legacy indexA/indexB columns and a unique sets wrapper
    describe one bond population. Multiple sets, contradictory endpoint encodings
    or misaligned columns raise FormatError; select one set explicitly on a copy.

    .. versionadded:: 1.0.0
    """
    n_bonds = get_n_bonds_from_system(item, skip_digestion=True)
    if is_all(indices):
        return np.arange(n_bonds)
    return indices


@arg_digest(form=form)
def get_bond_order_from_bond(item, indices="all", skip_digestion=False):
    """
    Getting bond order from bond in form molsysmt.ViewerJSON.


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


    Notes
    -----
    Flat bonds, aligned legacy indexA/indexB columns and a unique sets wrapper
    describe one bond population. Multiple sets, contradictory endpoint encodings
    or misaligned columns raise FormatError; select one set explicitly on a copy.

    .. versionadded:: 1.0.0
    """
    bonds = _bonds_dict(item)
    values = _normalize_list(bonds.get("order", None), len(bonds["atom_pairs"]))
    if is_all(indices):
        return values.tolist()
    return values[indices].tolist()


@arg_digest(form=form)
def get_bond_type_from_bond(item, indices="all", skip_digestion=False):
    """
    Getting bond type from bond in form molsysmt.ViewerJSON.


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


    Notes
    -----
    Flat bonds, aligned legacy indexA/indexB columns and a unique sets wrapper
    describe one bond population. Multiple sets, contradictory endpoint encodings
    or misaligned columns raise FormatError; select one set explicitly on a copy.

    .. versionadded:: 1.0.0
    """
    bonds = _bonds_dict(item)
    values = bonds.get("type", None)
    if values is None:
        return None
    values = _normalize_list(values, len(bonds["atom_pairs"]))
    if is_all(indices):
        return values.tolist()
    return values[indices].tolist()


# List of functions to be imported
__all__ = [
    name
    for name, obj in globals().items()
    if isinstance(obj, types.FunctionType) and name.startswith("get_")
]
