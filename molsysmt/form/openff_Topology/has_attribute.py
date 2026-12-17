from molsysmt._private.argdigest import arg_digest


@arg_digest(form="openff.Topology")
def has_attribute(item, attribute, include_none=False, skip_digestion=False):
    """
    Checking if form openff.Topology supports a specific attribute.


    Parameters
    ----------
    item : molecular system
        Argument item.
    attribute : object
        Argument attribute.
    include_none : object, default=False
        Argument include_none.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    bool
        For partial charges, True if at least one molecule has assignments.
        With include_none, report form support regardless of stored values.


    .. versionadded:: 1.0.0
    """

    from .attributes import attributes

    if include_none or not attributes.get(attribute, False):
        return attributes.get(attribute, False)
    if attribute == "box" or attribute.startswith("box_"):
        return item.box_vectors is not None
    if attribute in {"coordinates", "structure_index"}:
        from ._geometry import describe_geometry

        geometry = describe_geometry(item)
        return (
            geometry.has_positions
            if attribute == "coordinates"
            else bool(geometry.n_structures)
        )
    if attribute == "atom_stereochemistry":
        return any(atom.stereochemistry is not None for atom in item.atoms)
    if attribute == "fractional_bond_order":
        return any(bond.fractional_bond_order is not None for bond in item.bonds)
    if attribute == "partial_charge":
        return any(molecule.partial_charges is not None for molecule in item.molecules)
    return attributes.get(attribute, False)
