"""Check the chemistry of a declared native atom to Interchange particle map."""

import numpy as np
import pandas as pd

from molsysmt.native import _atom_molecules
from molsysmt.native._chemical_state import (
    _orient_bond_endpoints,
    _remap_bond_atom_indices,
)
from molsysmt.native._table_columns import equivalent


def _compare(native, projected, fields):
    for field in fields:
        left, right = native.get(field), projected.get(field)
        if left is None or right is None:
            if (left is None or left.isna().all()) and (
                right is None or right.isna().all()
            ):
                continue
        elif equivalent(left.reset_index(drop=True), right.reset_index(drop=True)):
            continue
        raise ValueError(f"Mapped {field} disagrees with Interchange.")


def _check_bonds(topology, native, projected, forward):
    # OpenFF E/Z references come from the form adapter's RDKit projection.
    # Refuse a declaration that did not survive that step, even if both
    # native tables would then appear to have unspecified stereo.
    declared = {
        tuple(
            sorted((topology.atom_index(b.atom1), topology.atom_index(b.atom2)))
        ): b.stereochemistry
        for b in topology.bonds
        if b.stereochemistry is not None
    }
    recovered = {
        tuple(sorted((row.atom1_index, row.atom2_index))): row.stereochemistry
        for row in projected.itertuples()
        if pd.notna(getattr(row, "stereochemistry", None))
    }
    if declared != recovered:
        raise ValueError("Cannot verify Interchange bond stereochemistry.")
    left = native.copy()
    _orient_bond_endpoints(left)
    right = _remap_bond_atom_indices(
        projected, dict(enumerate(np.argsort(forward))), canonical_order=True
    )
    endpoints = ["atom1_index", "atom2_index"]
    _compare(
        left.sort_values(endpoints),
        right.sort_values(endpoints),
        (
            *endpoints,
            "bond_type",
            "bond_order",
            "fractional_bond_order",
            "is_aromatic",
            "stereochemistry",
            "stereo_atom1_index",
            "stereo_atom2_index",
        ),
    )


def verify_correspondence(source, index, topology, forward):
    """Compare complete declarations after validating the full bijection."""
    from molsysmt.form.openff_Topology._read_native import read_native

    state = source.chemical_states._states[index]
    if topology.n_atoms != len(forward) or source.chemical_states.n_atoms != len(
        forward
    ):
        raise ValueError(
            "Require the same atom count in the native state and Interchange."
        )
    if state.connectivity_completeness != "complete":
        raise ValueError("Require complete native connectivity.")
    if source.topology.atoms["isotope"].notna().any():
        raise ValueError("Isotope assignments cannot be verified against Interchange.")
    for field in (
        "n_implicit_hydrogens",
        "n_explicit_hydrogens",
        "n_unpaired_electrons",
    ):
        values = state.atom_attributes.get(field)
        if values is not None and values.ne(0).any():
            raise ValueError(f"Cannot verify nonzero {field} against Interchange.")

    projected = read_native(topology)
    owners = _atom_molecules.resolve(source.topology)
    expected = _atom_molecules.resolve(projected.topology)[forward]
    if (
        np.any(owners < 0)
        or np.any(expected < 0)
        or not np.array_equal(pd.factorize(owners)[0], pd.factorize(expected)[0])
    ):
        raise ValueError("The map must preserve complete molecule membership.")
    _compare(
        source.topology.atoms, projected.topology.atoms.iloc[forward], ("atom_type",)
    )
    other = projected.chemical_states._states[0]
    _compare(
        state.atom_attributes,
        other.atom_attributes.iloc[forward],
        (
            "formal_charge",
            "is_aromatic",
            "allows_implicit_hydrogens",
            "stereochemistry",
        ),
    )
    _check_bonds(topology, state.bonds, other.bonds, forward)
    return projected
