from molsysmt._private.argdigest import arg_digest


@arg_digest(form="parmed.GromacsTopologyFile")
def has_attribute(
    molecular_system, attribute, include_none=False, skip_digestion=False
):
    """
    Checking if form parmed.GromacsTopologyFile supports a specific attribute.


    Parameters
    ----------
    molecular_system : molecular system
        Molecular system in any supported MolSysMT format.
    attribute : str
        Canonical field name.
    include_none : bool, default=False
        Include supported fields even if the instance has no assigned values.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    bool
        True if condition is satisfied, False otherwise.


    .. versionadded:: 1.0.0
    """

    from .attributes import attributes

    if include_none or not attributes.get(attribute, False):
        return attributes.get(attribute, False)
    from molsysmt.form.parmed_Structure.has_attribute import has_attribute as supported

    if attribute == "atom_ff_type":
        return any(atom.type not in {None, ""} for atom in molecular_system.atoms)
    if attribute in {"bonded_atom_pairs", "inner_bonded_atom_pairs"}:
        return True
    if (
        attribute == "b_factor"
        and molecular_system.coordinates is None
        and molecular_system.box is None
    ):
        return False
    return supported(molecular_system, attribute, skip_digestion=True)
