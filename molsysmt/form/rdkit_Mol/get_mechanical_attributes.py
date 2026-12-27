"""Delivering optional per-atom mechanical metadata from RDKit molecules."""

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.variables import is_all

_PARTIAL_CHARGE_PROPERTIES = (
    "PartialCharge",
    "_GasteigerCharge",
    "_TriposPartialCharge",
)


def _get_partial_charges(item):
    """Read the native column or the first complete external property."""

    return _partial_charge_series(item)[1]


def _partial_charge_series(item):
    """Keep gaps in the native column independent of other charge models."""
    from molsysmt._private.smonitor import StructuralInconsistencyError

    atoms = list(item.GetAtoms())
    native = "_MolSysMTPartialCharge"
    if any(atom.HasProp(native) for atom in atoms):
        values = np.full(len(atoms), np.nan)
        for i, atom in enumerate(atoms):
            if atom.HasProp(native):
                try:
                    value = atom.GetDoubleProp(native)
                except (TypeError, ValueError, RuntimeError) as exc:
                    raise StructuralInconsistencyError(
                        reason=f"RDKit atom {i} has a nonnumeric {native}"
                    ) from exc
                if not np.isfinite(value):
                    raise StructuralInconsistencyError(
                        reason=f"RDKit atom {i} has a nonfinite {native}"
                    )
                values[i] = value
        return native, values
    for property_name in _PARTIAL_CHARGE_PROPERTIES:
        if atoms and all(atom.HasProp(property_name) for atom in atoms):
            try:
                values = np.asarray(
                    [atom.GetDoubleProp(property_name) for atom in atoms],
                    dtype=np.float64,
                )
            except Exception:
                try:
                    values = np.asarray(
                        [float(atom.GetProp(property_name)) for atom in atoms],
                        dtype=np.float64,
                    )
                except (TypeError, ValueError):
                    continue
            if np.all(np.isfinite(values)):
                return property_name, values
    return None, None


def _openff_charges(source, selected, atom_indices):
    """Use the same charge model and compatibility test for preview and delivery."""
    # Select native assignments before projection. A subset with only gaps
    # must never switch to an unrelated external model.
    if any(atom.HasProp("_MolSysMTPartialCharge") for atom in source.GetAtoms()):
        name, charges = _partial_charge_series(source)
        if not is_all(atom_indices):
            charges = charges[list(atom_indices)]
        if not np.isfinite(charges).any():
            return None, None, None
    else:
        name, charges = _partial_charge_series(selected)
    if (charges is not None and not np.isfinite(charges).all()) or (
        charges is None
        and any(atom.HasProp("PartialCharge") for atom in selected.GetAtoms())
    ):
        return (
            name,
            None,
            "OpenFF requires a complete finite partial charge series on the selected atoms.",
        )
    if charges is not None and any(
        atom.GetNumImplicitHs() or atom.GetNumExplicitHs()
        for atom in selected.GetAtoms()
    ):
        return (
            name,
            None,
            (
                "OpenFF hydrogen expansion would add atoms without partial charges. "
                "Supply an explicit hydrogen inventory with charges."
            ),
        )
    return name, charges, None


@arg_digest(form="rdkit.Mol")
def get_partial_charge_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting partial charge from atom in form rdkit.Mol.


    Parameters
    ----------
    item : molecular system
        RDKit molecule with optional atom charge properties.
    indices : object, default='all'
        Atom positions to read in request order.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    quantity or None
        Partial charges in elementary charge units. Missing native values
        read as NaN. In the absence of a native column, use the first
        complete supported external series or return None.


    .. versionadded:: 1.0.0
    """

    values = _get_partial_charges(item)
    if values is None:
        return None
    if not is_all(indices):
        values = values[indices]
    return puw.quantity(values, "elementary_charge", standardized=True)


@arg_digest(form="rdkit.Mol")
def get_partial_charge_from_system(item, skip_digestion=False):
    """
    Getting partial charge from system in form rdkit.Mol.


    Parameters
    ----------
    item : molecular system
        RDKit molecule with optional atom charge properties.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    quantity or None
        Partial charges in elementary charge units. Missing native values
        read as NaN. In the absence of a native column, use the first
        complete supported external series or return None.


    .. versionadded:: 1.0.0
    """

    return get_partial_charge_from_atom(item, skip_digestion=True)
