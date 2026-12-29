from molsysmt._private.argdigest import arg_digest

_BOND_COLUMNS = {
    "bond_type": "bond_type",
    "bond_order": "bond_order",
    "fractional_bond_order": "fractional_bond_order",
    "bond_is_aromatic": "is_aromatic",
    "bond_evidence": "evidence",
}


def _has_topology_value(topology, attribute, indices=None):
    """Test stored chemical fields within the retained parent atoms."""
    if attribute == "formal_charge":
        import pandas as pd

        if not hasattr(topology, "formalcharges"):
            return False
        charges = topology.formalcharges.values
        if indices is not None:
            charges = charges[indices]
        return bool(pd.notna(charges).any())
    if attribute in _BOND_COLUMNS:
        from ._chemical_state import bond_table_from_topology

        atoms = None if indices is None else set(indices)
        bonds = bond_table_from_topology(topology, atoms)
        column = _BOND_COLUMNS[attribute]
        return column in bonds and bool(bonds[column].notna().any())
    from molsysmt.attribute.bonds_are_required_to_get_attribute import (
        bond_dependent_attributes,
    )

    if (
        attribute == "connectivity_completeness"
        or attribute in bond_dependent_attributes
    ):
        return hasattr(topology, "bonds")
    return True


@arg_digest(form="MDAnalysis.Topology")
def has_attribute(
    molecular_system, attribute, include_none=False, skip_digestion=False
):
    """
    Checking if form MDAnalysis.Topology supports a specific attribute.


    Parameters
    ----------
    molecular_system : molecular system
        Molecular system in any supported MolSysMT format.
    attribute : object
        Argument attribute.
    include_none : object, default=False
        Argument include_none.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    bool
        True if condition is satisfied, False otherwise.


    .. versionadded:: 1.0.0
    """

    from . import attributes

    return attributes[attribute] and (
        include_none or _has_topology_value(molecular_system, attribute)
    )
