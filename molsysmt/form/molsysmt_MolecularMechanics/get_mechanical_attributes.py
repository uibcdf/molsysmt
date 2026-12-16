#######################################################################################
########### THE FOLLOWING LINES NEED TO BE CUSTOMIZED FOR EVERY CLASS  ################
#######################################################################################

import numpy as np

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import (
    NotImplementedMethodError as NotImplementedMethodError,
)
from molsysmt._private.smonitor import (
    NotWithThisFormError as NotWithThisFormError,
)
from molsysmt._private.variables import is_all

form = "molsysmt.MolecularMechanics"

###
### Atom
###

# Topology


@arg_digest(form=form)
def get_atom_index_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting atom index from atom in form molsysmt.MolecularMechanics.

    Parameters
    ----------
    item : molsysmt.MolecularMechanics
        Source item in molsysmt.MolecularMechanics form.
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
    Getting n atoms from atom in form molsysmt.MolecularMechanics.

    Parameters
    ----------
    item : molsysmt.MolecularMechanics
        Source item in molsysmt.MolecularMechanics form.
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
    output = None

    if is_all(indices):
        output = item._atom_count()

    else:
        output = len(indices)

    return output


## Molecular Mechanics


@arg_digest(form=form)
def get_formal_charge_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting formal charge from atom in form molsysmt.MolecularMechanics.

    Parameters
    ----------
    item : molsysmt.MolecularMechanics
        Source item in molsysmt.MolecularMechanics form.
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
    fc = item.formal_charge
    if fc is None:
        return None
    if is_all(indices):
        return fc
    return fc[indices]


@arg_digest(form=form)
def get_partial_charge_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting partial charge from atom in form molsysmt.MolecularMechanics.

    Parameters
    ----------
    item : molsysmt.MolecularMechanics
        Source item in molsysmt.MolecularMechanics form.
    indices : str, list, tuple, or numpy.ndarray, default='all'
        0-based element indices to extract.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    numpy.ndarray or None
        Detached float64 charge values in canonical elementary-charge units.
        Missing entries in a partly populated column become numpy.nan. Return
        None when the charge column is absent or entirely missing. Storage,
        its nullable dtype and assignment evidence are not changed.

    Examples
    --------
    >>> import numpy as np
    >>> import pandas as pd
    >>> import molsysmt as msm
    >>> from molsysmt.native import MolecularMechanics
    >>> mechanics = MolecularMechanics(partial_charge=[0.25, pd.NA])
    >>> charges = msm.get(mechanics, element='atom', partial_charge=True)
    >>> float(charges[0]), bool(np.isnan(charges[1]))
    (0.25, True)

    .. versionadded:: 1.0.0
    """
    table = item.atoms_ff
    if table is None or "partial_charge" not in table:
        return None
    column = table["partial_charge"]
    if column.isna().all():
        return None
    if not is_all(indices):
        column = column.iloc[indices]
    return column.to_numpy(dtype=np.float64, na_value=np.nan, copy=True)


@arg_digest(form=form)
def get_atom_ff_type_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting atom ff type from atom in form molsysmt.MolecularMechanics.

    Parameters
    ----------
    item : molsysmt.MolecularMechanics
        Source item in molsysmt.MolecularMechanics form.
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
    aft = item.atom_ff_type
    if aft is None:
        return None
    if is_all(indices):
        return aft
    return aft[indices]


###
### System
###

# Topology


@arg_digest(form=form)
def get_n_atoms_from_system(item, skip_digestion=False):
    """
    Getting n atoms from system in form molsysmt.MolecularMechanics.

    Parameters
    ----------
    item : molsysmt.MolecularMechanics
        Source item in molsysmt.MolecularMechanics form.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.

    .. versionadded:: 1.0.0
    """
    return get_n_atoms_from_atom(item, skip_digestion=True)


## Molecular Mechanics


@arg_digest(form=form)
def get_partial_charge_from_system(item, skip_digestion=False):
    """Reading all stored partial charges in elementary charge.

    Parameters
    ----------
    item : molsysmt.MolecularMechanics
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
    item : molsysmt.MolecularMechanics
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
    item : molsysmt.MolecularMechanics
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
def get_n_parameter_sets_from_system(item, skip_digestion=False):
    """Counting saved mechanical parameter sets independently of working values.

    Parameters
    ----------
    item : molsysmt.MolecularMechanics
        System carrying the mechanical parameter sets.
    skip_digestion : bool, default=False
        Whether to skip internal argument validation.

    Returns
    -------
    int or None
        Number of saved sets, including stale ones, or None for an absent domain.

    .. versionadded:: 1.0.0
    """
    return item.n_parameter_sets


@arg_digest(form=form)
def get_forcefield_from_system(item, skip_digestion=False):
    """
    Getting forcefield from system in form molsysmt.MolecularMechanics.

    Parameters
    ----------
    item : molsysmt.MolecularMechanics
        Source item in molsysmt.MolecularMechanics form.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.

    .. versionadded:: 1.0.0
    """
    return item.forcefield


@arg_digest(form=form)
def get_non_bonded_method_from_system(item, skip_digestion=False):
    """
    Getting non bonded method from system in form molsysmt.MolecularMechanics.

    Parameters
    ----------
    item : molsysmt.MolecularMechanics
        Source item in molsysmt.MolecularMechanics form.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.

    .. versionadded:: 1.0.0
    """
    return item.non_bonded_method


@arg_digest(form=form)
def get_cutoff_distance_from_system(item, skip_digestion=False):
    """
    Getting cutoff distance from system in form molsysmt.MolecularMechanics.

    Parameters
    ----------
    item : molsysmt.MolecularMechanics
        Source item in molsysmt.MolecularMechanics form.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.

    .. versionadded:: 1.0.0
    """
    return item.cutoff_distance


@arg_digest(form=form)
def get_switch_distance_from_system(item, skip_digestion=False):
    """
    Getting switch distance from system in form molsysmt.MolecularMechanics.

    Parameters
    ----------
    item : molsysmt.MolecularMechanics
        Source item in molsysmt.MolecularMechanics form.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.

    .. versionadded:: 1.0.0
    """
    return item.switch_distance


@arg_digest(form=form)
def get_dispersion_correction_from_system(item, skip_digestion=False):
    """
    Getting dispersion correction from system in form molsysmt.MolecularMechanics.

    Parameters
    ----------
    item : molsysmt.MolecularMechanics
        Source item in molsysmt.MolecularMechanics form.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.

    .. versionadded:: 1.0.0
    """
    return item.dispersion_correction


@arg_digest(form=form)
def get_ewald_error_tolerance_from_system(item, skip_digestion=False):
    """
    Getting ewald error tolerance from system in form molsysmt.MolecularMechanics.

    Parameters
    ----------
    item : molsysmt.MolecularMechanics
        Source item in molsysmt.MolecularMechanics form.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.

    .. versionadded:: 1.0.0
    """
    return item.ewald_error_tolerance


@arg_digest(form=form)
def get_hydrogen_mass_from_system(item, skip_digestion=False):
    """
    Getting hydrogen mass from system in form molsysmt.MolecularMechanics.

    Parameters
    ----------
    item : molsysmt.MolecularMechanics
        Source item in molsysmt.MolecularMechanics form.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.

    .. versionadded:: 1.0.0
    """
    return item.hydrogen_mass


@arg_digest(form=form)
def get_constraints_from_system(item, skip_digestion=False):
    """
    Getting constraints from system in form molsysmt.MolecularMechanics.

    Parameters
    ----------
    item : molsysmt.MolecularMechanics
        Source item in molsysmt.MolecularMechanics form.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.

    .. versionadded:: 1.0.0
    """
    return item.constraints


@arg_digest(form=form)
def get_flexible_constraints_from_system(item, skip_digestion=False):
    """
    Getting flexible constraints from system in form molsysmt.MolecularMechanics.

    Parameters
    ----------
    item : molsysmt.MolecularMechanics
        Source item in molsysmt.MolecularMechanics form.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.

    .. versionadded:: 1.0.0
    """
    return item.flexible_constraints


@arg_digest(form=form)
def get_water_model_from_system(item, skip_digestion=False):
    """
    Getting water model from system in form molsysmt.MolecularMechanics.

    Parameters
    ----------
    item : molsysmt.MolecularMechanics
        Source item in molsysmt.MolecularMechanics form.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.

    .. versionadded:: 1.0.0
    """
    return item.water_model


@arg_digest(form=form)
def get_rigid_water_from_system(item, skip_digestion=False):
    """
    Getting rigid water from system in form molsysmt.MolecularMechanics.

    Parameters
    ----------
    item : molsysmt.MolecularMechanics
        Source item in molsysmt.MolecularMechanics form.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.

    .. versionadded:: 1.0.0
    """
    return item.rigid_water


@arg_digest(form=form)
def get_implicit_solvent_from_system(item, skip_digestion=False):
    """
    Getting implicit solvent from system in form molsysmt.MolecularMechanics.

    Parameters
    ----------
    item : molsysmt.MolecularMechanics
        Source item in molsysmt.MolecularMechanics form.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.

    .. versionadded:: 1.0.0
    """
    return item.implicit_solvent


@arg_digest(form=form)
def get_solute_dielectric_from_system(item, skip_digestion=False):
    """
    Getting solute dielectric from system in form molsysmt.MolecularMechanics.

    Parameters
    ----------
    item : molsysmt.MolecularMechanics
        Source item in molsysmt.MolecularMechanics form.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.

    .. versionadded:: 1.0.0
    """
    return item.solute_dielectric


@arg_digest(form=form)
def get_solvent_dielectric_from_system(item, skip_digestion=False):
    """
    Getting solvent dielectric from system in form molsysmt.MolecularMechanics.

    Parameters
    ----------
    item : molsysmt.MolecularMechanics
        Source item in molsysmt.MolecularMechanics form.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.

    .. versionadded:: 1.0.0
    """
    return item.solvent_dielectric


@arg_digest(form=form)
def get_salt_concentration_from_system(item, skip_digestion=False):
    """
    Getting salt concentration from system in form molsysmt.MolecularMechanics.

    Parameters
    ----------
    item : molsysmt.MolecularMechanics
        Source item in molsysmt.MolecularMechanics form.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.

    .. versionadded:: 1.0.0
    """
    return item.salt_concentration


@arg_digest(form=form)
def get_kappa_from_system(item, skip_digestion=False):
    """
    Getting kappa from system in form molsysmt.MolecularMechanics.

    Parameters
    ----------
    item : molsysmt.MolecularMechanics
        Source item in molsysmt.MolecularMechanics form.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.

    .. versionadded:: 1.0.0
    """
    return item.kappa


@arg_digest(form=form)
def get_n_particles_from_system(item, skip_digestion=False):
    """Counting working particles, including those with no atom counterpart.

    Parameters
    ----------
    item : molsysmt.MolecularMechanics
        System holding the working mechanical domain.
    skip_digestion : bool, default=False
        Skip argument digestion only for validated inputs.

    Returns
    -------
    int or None
        Particle count, or None when no working particle table is stored.

    .. versionadded:: 1.0.0
    """
    return item.n_particles


@arg_digest(form=form)
def get_particle_parameters_from_system(item, skip_digestion=False):
    """Reading all particle parameters and both directions of the atom map.

    Parameters
    ----------
    item : molsysmt.MolecularMechanics
        System holding the working mechanical domain.
    skip_digestion : bool, default=False
        Skip argument digestion only for validated inputs.

    Returns
    -------
    dict or None
        Detached mass (Da), charge (elementary charge), sigma (nm) and epsilon
        (kJ/mol) quantities with positional maps, or None when absent.

    .. versionadded:: 1.0.0
    """
    return item.particle_parameters
