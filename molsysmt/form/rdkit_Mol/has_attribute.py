from molsysmt._private.argdigest import arg_digest

# These columns exist in the native projection schema. The RDKit reader
# creates no group or chain inventory from atom names or PDB annotations.
_UNASSIGNED = {
    "chemical_state_id",
    "component_name",
    "component_type",
    "group_index",
    "group_name",
    "group_id",
    "group_type",
    "chain_index",
    "chain_name",
    "chain_id",
    "chain_type",
}

_OPTIONAL_BOND_COLUMNS = {
    "bond_order": "bond_order",
    "fractional_bond_order": "fractional_bond_order",
    "bond_stereochemistry": "stereochemistry",
    "bond_stereo_atom_indices": "stereo_atom1_index",
    "bond_donor_atom_index": "donor_atom_index",
    "bond_acceptor_atom_index": "acceptor_atom_index",
}


@arg_digest(form="rdkit.Mol")
def has_attribute(item, attribute, include_none=False, skip_digestion=False):
    """
    Checking RDKit graph and conformer data available for a query.


    Parameters
    ----------
    item : molecular system
        Molecule to inspect without changing its annotations.
    attribute : object
        Public attribute name to check.
    include_none : object, default=False
        Include nullable fields of the adapter schema even when unassigned.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    bool
        True if condition is satisfied, False otherwise.


    .. versionadded:: 1.0.0
    """

    from .attributes import attributes

    supported = attributes.get(attribute, False)
    if not supported or include_none:
        return supported
    if attribute in _UNASSIGNED:
        return False
    if attribute in {"coordinates", "structure_id", "structure_index"}:
        return item.GetNumConformers() > 0
    if attribute == "isotope":
        return any(atom.GetIsotope() != 0 for atom in item.GetAtoms())
    if attribute == "partial_charge":
        from .get_mechanical_attributes import _get_partial_charges

        return _get_partial_charges(item) is not None
    if attribute in _OPTIONAL_BOND_COLUMNS:
        import pandas as pd

        from ._read_native import _rdkit_bond_metadata

        field = _OPTIONAL_BOND_COLUMNS[attribute]
        return any(
            pd.notna(_rdkit_bond_metadata(bond)[field]) for bond in item.GetBonds()
        )
    if attribute.startswith("bond_"):
        return item.GetNumBonds() > 0
    if not item.GetNumAtoms() and attribute != "atom_index":
        if attribute.startswith(("atom_", "entity_", "molecule_", "component_")):
            return attribute in {"component_evidence", "component_completeness"}
        if attribute in {
            "formal_charge",
            "n_unpaired_electrons",
            "n_implicit_hydrogens",
            "n_explicit_hydrogens",
            "allows_implicit_hydrogens",
        }:
            return False
    return True
