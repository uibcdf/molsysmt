"""Query the PSF atom list without constructing a chemical graph."""

from molsysmt._private.argdigest import arg_digest

from ._projection import assignments as _assignments


@arg_digest(form="openmm.CharmmPsfFile")
def get_partial_charge_from_atom(item, indices="all", skip_digestion=False):
    """Reading PSF partial charges in requested atom order.

    Parameters
    ----------
    item : openmm.CharmmPsfFile
        Parsed PSF with the current atom assignments.
    indices : array-like of int or str, default='all'
        Zero-based atom positions, including repeated positions.
    skip_digestion : bool, default=False
        Skip digestion for validated inputs.

    Returns
    -------
    numpy.ndarray
        Partial charges in elementary charge units in query order.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form.molsysmt_MolecularMechanics import (
        get_partial_charge_from_atom as read,
    )

    return read(_assignments(item), indices=indices, skip_digestion=True)


@arg_digest(form="openmm.CharmmPsfFile")
def get_partial_charge_from_system(item, skip_digestion=False):
    """Reading PSF partial charges for all atoms.

    Parameters
    ----------
    item : openmm.CharmmPsfFile
        Parsed PSF with the current atom assignments.
    skip_digestion : bool, default=False
        Skip digestion for validated inputs.

    Returns
    -------
    numpy.ndarray
        Partial charges in elementary charge units in PSF atom order.

    .. versionadded:: 1.0.0
    """
    return get_partial_charge_from_atom(item, skip_digestion=True)


@arg_digest(form="openmm.CharmmPsfFile")
def get_atom_ff_type_from_atom(item, indices="all", skip_digestion=False):
    """Reading PSF force-field types in requested atom order.

    Parameters
    ----------
    item : openmm.CharmmPsfFile
        Parsed PSF with the current atom assignments.
    indices : array-like of int or str, default='all'
        Zero-based atom positions, including repeated positions.
    skip_digestion : bool, default=False
        Skip digestion for validated inputs.

    Returns
    -------
    numpy.ndarray
        CHARMM type labels as strings, including numeric types in query order.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form.molsysmt_MolecularMechanics import (
        get_atom_ff_type_from_atom as read,
    )

    return read(_assignments(item), indices=indices, skip_digestion=True)


@arg_digest(form="openmm.CharmmPsfFile")
def get_atom_ff_type_from_system(item, skip_digestion=False):
    """Reading PSF force-field types for all atoms.

    Parameters
    ----------
    item : openmm.CharmmPsfFile
        Parsed PSF with the current atom assignments.
    skip_digestion : bool, default=False
        Skip digestion for validated inputs.

    Returns
    -------
    numpy.ndarray
        CHARMM type labels as strings, including numeric types in PSF atom order.

    .. versionadded:: 1.0.0
    """
    return get_atom_ff_type_from_atom(item, skip_digestion=True)
