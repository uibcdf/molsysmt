from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import FormatError

from . import attributes
from . import get_topological_attributes as get_topo


@arg_digest(form="molsysmt.ViewerJSON")
def has_attribute(
    molecular_system, attribute, include_none=False, skip_digestion=False
):
    """
    Checking if form molsysmt.ViewerJSON supports a specific attribute.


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


    Notes
    -----
    With include_none=False, ambiguous or malformed bond definitions raise
    FormatError rather than being reported as an absent attribute. The
    include_none=True capability query does not validate stored bond data.

    .. versionadded:: 1.0.0
    """

    if not attributes[attribute]:
        return False

    if include_none:
        return True

    if attribute in {"atom_index", "n_atoms"}:
        count = get_topo._atom_count(molecular_system)
        return attribute == "n_atoms" or count > 0
    if attribute in {
        "n_bonds",
        "bond_index",
        "bond_order",
        "bond_type",
        "bonded_atoms",
        "bonded_atom_pairs",
    }:
        bonds = get_topo._bonds_dict(molecular_system)
        if attribute == "n_bonds":
            return True
        column = {"bond_order": "order", "bond_type": "type"}.get(
            attribute, "atom_pairs"
        )
        return any(value is not None for value in bonds.get(column) or [])
    if attribute in {
        "n_structures",
        "structure_index",
        "time",
        "coordinates",
    } or attribute.startswith("box"):
        rows = get_topo._structures_list(molecular_system)
        if attribute in {"n_structures", "structure_index"}:
            return attribute == "n_structures" or len(rows) > 0
        field = "box" if attribute.startswith("box") else attribute
        if any(not isinstance(row, dict) for row in rows):
            raise FormatError(reason="ViewerJSON structures must be dictionaries.")
        return any(row.get(field) is not None for row in rows)

    atoms = get_topo._atoms_dict(molecular_system)
    get_topo._atom_count(molecular_system)
    field = {
        "atom_type": "element_symbol",
        "n_groups": "group_index",
        "n_chains": "chain_index",
        "n_entities": "entity_index",
    }.get(attribute, attribute)
    if field.endswith("_index") and not atoms.get(field):
        field = field.removesuffix("_index") + "_id"
    if field == "group_id" and "group_id" not in atoms:
        field = "group_ig"
    return any(value is not None for value in atoms.get(field) or [])
