from copy import deepcopy

import numpy as np

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.mechanics_parameters import (
    atom_count,
    checked_positions,
    take_vector,
)
from molsysmt._private.smonitor import (
    NotImplementedMethodError as NotImplementedMethodError,
)
from molsysmt._private.smonitor import (
    NotWithThisFormError as NotWithThisFormError,
)
from molsysmt._private.variables import is_all

form = "molsysmt.MolecularMechanicsDict"


## From atom


@arg_digest(form=form)
def get_atom_index_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting atom index from atom in form molsysmt.MolecularMechanicsDict.

    Parameters
    ----------
    item : molsysmt.MolecularMechanicsDict
        Source item in molsysmt.MolecularMechanicsDict form.
    indices : str, list, tuple, or numpy.ndarray, default='all'
        0-based element indices to extract.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.

    .. versionadded:: 1.0.0
    """
    if is_all(indices):
        n_atoms = get_n_atoms_from_system(item, skip_digestion=True)
        return None if n_atoms is None else np.arange(0, n_atoms)

    else:
        return indices


@arg_digest(form=form)
def get_n_atoms_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting n atoms from atom in form molsysmt.MolecularMechanicsDict.

    Parameters
    ----------
    item : molsysmt.MolecularMechanicsDict
        Source item in molsysmt.MolecularMechanicsDict form.
    indices : str, list, tuple, or numpy.ndarray, default='all'
        0-based element indices to extract.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.

    .. versionadded:: 1.0.0
    """
    size = atom_count(item)
    if is_all(indices) or size is None:
        return size
    return len(checked_positions(indices, size))


def _read_vector(item, name, indices):
    size = atom_count(item)
    value = item.get(name)
    if value is None:
        return None
    if not is_all(indices):
        value = take_vector(value, checked_positions(indices, size))
    return deepcopy(value)


@arg_digest(form=form)
def get_formal_charge_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting formal charge from atom in form molsysmt.MolecularMechanicsDict.

    Parameters
    ----------
    item : molsysmt.MolecularMechanicsDict
        Source item in molsysmt.MolecularMechanicsDict form.
    indices : str, list, tuple, or numpy.ndarray, default='all'
        0-based element indices to extract.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.

    .. versionadded:: 1.0.0
    """
    return _read_vector(item, "formal_charge", indices)


@arg_digest(form=form)
def get_partial_charge_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting partial charge from atom in form molsysmt.MolecularMechanicsDict.

    Parameters
    ----------
    item : molsysmt.MolecularMechanicsDict
        Source item in molsysmt.MolecularMechanicsDict form.
    indices : str, list, tuple, or numpy.ndarray, default='all'
        0-based element indices to extract.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.

    .. versionadded:: 1.0.0
    """
    return _read_vector(item, "partial_charge", indices)


@arg_digest(form=form)
def get_atom_ff_type_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting atom ff type from atom in form molsysmt.MolecularMechanicsDict.

    Parameters
    ----------
    item : molsysmt.MolecularMechanicsDict
        Source item in molsysmt.MolecularMechanicsDict form.
    indices : str, list, tuple, or numpy.ndarray, default='all'
        0-based element indices to extract.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.

    .. versionadded:: 1.0.0
    """
    return _read_vector(item, "atom_ff_type", indices)


## From system


@arg_digest(form=form)
def get_n_atoms_from_system(item, skip_digestion=False):
    """
    Getting n atoms from system in form molsysmt.MolecularMechanicsDict.

    Parameters
    ----------
    item : molsysmt.MolecularMechanicsDict
        Source item in molsysmt.MolecularMechanicsDict form.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.

    .. versionadded:: 1.0.0
    """
    return get_n_atoms_from_atom(item, skip_digestion=True)


@arg_digest(form=form)
def get_partial_charge_from_system(item, skip_digestion=False):
    """Reading all stored partial charges in elementary charge.

    Parameters
    ----------
    item : molsysmt.MolecularMechanicsDict
        Source of the positional atom vector.
    skip_digestion : bool, default=False
        Whether to skip argument digestion for validated inputs.

    Returns
    -------
    array-like or None
        Stored partial charges in elementary charge in atom order, or None when absent.

    .. versionadded:: 1.0.0
    """
    return get_partial_charge_from_atom(item, skip_digestion=True)


@arg_digest(form=form)
def get_atom_ff_type_from_system(item, skip_digestion=False):
    """Reading all stored force-field atom type labels.

    Parameters
    ----------
    item : molsysmt.MolecularMechanicsDict
        Source of the positional atom vector.
    skip_digestion : bool, default=False
        Whether to skip argument digestion for validated inputs.

    Returns
    -------
    array-like or None
        Stored force-field atom type labels in atom order, or None when absent.

    .. versionadded:: 1.0.0
    """
    return get_atom_ff_type_from_atom(item, skip_digestion=True)


@arg_digest(form=form)
def get_formal_charge_from_system(item, skip_digestion=False):
    """Reading all stored legacy mechanics formal charges in elementary charge.

    Parameters
    ----------
    item : molsysmt.MolecularMechanicsDict
        Source of the positional atom vector.
    skip_digestion : bool, default=False
        Whether to skip argument digestion for validated inputs.

    Returns
    -------
    array-like or None
        Stored legacy mechanics formal charges in elementary charge in atom order, or None when absent.

    .. versionadded:: 1.0.0
    """
    return get_formal_charge_from_atom(item, skip_digestion=True)


@arg_digest(form=form)
def get_forcefield_from_system(item, skip_digestion=False):
    """
    Getting forcefield from system in form molsysmt.MolecularMechanicsDict.

    Parameters
    ----------
    item : molsysmt.MolecularMechanicsDict
        Source item in molsysmt.MolecularMechanicsDict form.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.

    .. versionadded:: 1.0.0
    """
    try:
        return item["forcefield"]
    except Exception:
        return None


@arg_digest(form=form)
def get_non_bonded_method_from_system(item, skip_digestion=False):
    """
    Getting non bonded method from system in form molsysmt.MolecularMechanicsDict.

    Parameters
    ----------
    item : molsysmt.MolecularMechanicsDict
        Source item in molsysmt.MolecularMechanicsDict form.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.

    .. versionadded:: 1.0.0
    """
    try:
        return item["non_bonded_method"]
    except Exception:
        return None


@arg_digest(form=form)
def get_cutoff_distance_from_system(item, skip_digestion=False):
    """
    Getting cutoff distance from system in form molsysmt.MolecularMechanicsDict.

    Parameters
    ----------
    item : molsysmt.MolecularMechanicsDict
        Source item in molsysmt.MolecularMechanicsDict form.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.

    .. versionadded:: 1.0.0
    """
    try:
        return item["cutoff_distance"]
    except Exception:
        return None


@arg_digest(form=form)
def get_switch_distance_from_system(item, skip_digestion=False):
    """
    Getting switch distance from system in form molsysmt.MolecularMechanicsDict.

    Parameters
    ----------
    item : molsysmt.MolecularMechanicsDict
        Source item in molsysmt.MolecularMechanicsDict form.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.

    .. versionadded:: 1.0.0
    """
    try:
        return item["switch_distance"]
    except Exception:
        return None


@arg_digest(form=form)
def get_dispersion_correction_from_system(item, skip_digestion=False):
    """
    Getting dispersion correction from system in form molsysmt.MolecularMechanicsDict.

    Parameters
    ----------
    item : molsysmt.MolecularMechanicsDict
        Source item in molsysmt.MolecularMechanicsDict form.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.

    .. versionadded:: 1.0.0
    """
    try:
        return item["dispersion_correction"]
    except Exception:
        return None


@arg_digest(form=form)
def get_ewald_error_tolerance_from_system(item, skip_digestion=False):
    """
    Getting ewald error tolerance from system in form molsysmt.MolecularMechanicsDict.

    Parameters
    ----------
    item : molsysmt.MolecularMechanicsDict
        Source item in molsysmt.MolecularMechanicsDict form.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.

    .. versionadded:: 1.0.0
    """
    try:
        return item["ewald_error_tolerance"]
    except Exception:
        return None


@arg_digest(form=form)
def get_hydrogen_mass_from_system(item, skip_digestion=False):
    """
    Getting hydrogen mass from system in form molsysmt.MolecularMechanicsDict.

    Parameters
    ----------
    item : molsysmt.MolecularMechanicsDict
        Source item in molsysmt.MolecularMechanicsDict form.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.

    .. versionadded:: 1.0.0
    """
    try:
        return item["hydrogen_mass"]
    except Exception:
        return None


@arg_digest(form=form)
def get_constraints_from_system(item, skip_digestion=False):
    """
    Getting constraints from system in form molsysmt.MolecularMechanicsDict.

    Parameters
    ----------
    item : molsysmt.MolecularMechanicsDict
        Source item in molsysmt.MolecularMechanicsDict form.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.

    .. versionadded:: 1.0.0
    """
    try:
        return item["constraints"]
    except Exception:
        return None


@arg_digest(form=form)
def get_flexible_constraints_from_system(item, skip_digestion=False):
    """
    Getting flexible constraints from system in form molsysmt.MolecularMechanicsDict.

    Parameters
    ----------
    item : molsysmt.MolecularMechanicsDict
        Source item in molsysmt.MolecularMechanicsDict form.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.

    .. versionadded:: 1.0.0
    """
    try:
        return item["flexible_constraints"]
    except Exception:
        return None


@arg_digest(form=form)
def get_water_model_from_system(item, skip_digestion=False):
    """
    Getting water model from system in form molsysmt.MolecularMechanicsDict.

    Parameters
    ----------
    item : molsysmt.MolecularMechanicsDict
        Source item in molsysmt.MolecularMechanicsDict form.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.

    .. versionadded:: 1.0.0
    """
    try:
        return item["water_model"]
    except Exception:
        return None


@arg_digest(form=form)
def get_rigid_water_from_system(item, skip_digestion=False):
    """
    Getting rigid water from system in form molsysmt.MolecularMechanicsDict.

    Parameters
    ----------
    item : molsysmt.MolecularMechanicsDict
        Source item in molsysmt.MolecularMechanicsDict form.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.

    .. versionadded:: 1.0.0
    """
    try:
        return item["rigid_water"]
    except Exception:
        return None


@arg_digest(form=form)
def get_implicit_solvent_from_system(item, skip_digestion=False):
    """
    Getting implicit solvent from system in form molsysmt.MolecularMechanicsDict.

    Parameters
    ----------
    item : molsysmt.MolecularMechanicsDict
        Source item in molsysmt.MolecularMechanicsDict form.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.

    .. versionadded:: 1.0.0
    """
    try:
        return item["implicit_solvent"]
    except Exception:
        return None


@arg_digest(form=form)
def get_solute_dielectric_from_system(item, skip_digestion=False):
    """
    Getting solute dielectric from system in form molsysmt.MolecularMechanicsDict.

    Parameters
    ----------
    item : molsysmt.MolecularMechanicsDict
        Source item in molsysmt.MolecularMechanicsDict form.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.

    .. versionadded:: 1.0.0
    """
    try:
        return item["solute_dielectric"]
    except Exception:
        return None


@arg_digest(form=form)
def get_solvent_dielectric_from_system(item, skip_digestion=False):
    """
    Getting solvent dielectric from system in form molsysmt.MolecularMechanicsDict.

    Parameters
    ----------
    item : molsysmt.MolecularMechanicsDict
        Source item in molsysmt.MolecularMechanicsDict form.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.

    .. versionadded:: 1.0.0
    """
    try:
        return item["solvent_dielectric"]
    except Exception:
        return None


@arg_digest(form=form)
def get_salt_concentration_from_system(item, skip_digestion=False):
    """
    Getting salt concentration from system in form molsysmt.MolecularMechanicsDict.

    Parameters
    ----------
    item : molsysmt.MolecularMechanicsDict
        Source item in molsysmt.MolecularMechanicsDict form.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.

    .. versionadded:: 1.0.0
    """
    try:
        return item["salt_concentration"]
    except Exception:
        return None


@arg_digest(form=form)
def get_kappa_from_system(item, skip_digestion=False):
    """
    Getting kappa from system in form molsysmt.MolecularMechanicsDict.

    Parameters
    ----------
    item : molsysmt.MolecularMechanicsDict
        Source item in molsysmt.MolecularMechanicsDict form.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.

    .. versionadded:: 1.0.0
    """
    try:
        return item["kappa"]
    except Exception:
        return None
