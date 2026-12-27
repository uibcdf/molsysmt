"""Query the TOP atom list without constructing a chemical graph."""

from molsysmt._private.argdigest import arg_digest

from ._inventory import assignments as _assignments


@arg_digest(form="file:top")
def get_partial_charge_from_atom(item, indices="all", skip_digestion=False):
    """Reading TOP partial charges in requested atom order.

    Parameters
    ----------
    item : file:top
        GROMACS topology file with an ordered molecule list.
    indices : array-like of int or str, default='all'
        Zero-based atom positions, including repeated positions.
    skip_digestion : bool, default=False
        Skip digestion for validated inputs.

    Returns
    -------
    numpy.ndarray
        Charges in elementary charge units. Missing entries are NaN.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form.molsysmt_MolecularMechanics import (
        get_partial_charge_from_atom as read,
    )

    return read(_assignments(item), indices=indices, skip_digestion=True)


@arg_digest(form="file:top")
def get_partial_charge_from_system(item, skip_digestion=False):
    """Reading TOP partial charges for all atoms.

    Parameters
    ----------
    item : file:top
        GROMACS topology file with an ordered molecule list.
    skip_digestion : bool, default=False
        Skip digestion for validated inputs.

    Returns
    -------
    numpy.ndarray
        Partial charges in elementary charge units in TOP atom order.

    .. versionadded:: 1.0.0
    """
    return get_partial_charge_from_atom(item, skip_digestion=True)


@arg_digest(form="file:top")
def get_atom_ff_type_from_atom(item, indices="all", skip_digestion=False):
    """Reading TOP force-field types in requested atom order.

    Parameters
    ----------
    item : file:top
        GROMACS topology file with an ordered molecule list.
    indices : array-like of int or str, default='all'
        Zero-based atom positions, including repeated positions.
    skip_digestion : bool, default=False
        Skip digestion for validated inputs.

    Returns
    -------
    numpy.ndarray
        GROMACS type labels as strings, including numeric types in query order.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form.molsysmt_MolecularMechanics import (
        get_atom_ff_type_from_atom as read,
    )

    return read(_assignments(item), indices=indices, skip_digestion=True)


@arg_digest(form="file:top")
def get_atom_ff_type_from_system(item, skip_digestion=False):
    """Reading TOP force-field types for all atoms.

    Parameters
    ----------
    item : file:top
        GROMACS topology file with an ordered molecule list.
    skip_digestion : bool, default=False
        Skip digestion for validated inputs.

    Returns
    -------
    numpy.ndarray
        GROMACS type labels as strings, in expanded particle order.

    .. versionadded:: 1.0.0
    """
    return get_atom_ff_type_from_atom(item, skip_digestion=True)
