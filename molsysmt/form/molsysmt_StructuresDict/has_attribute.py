from molsysmt._private.argdigest import arg_digest


@arg_digest(form="molsysmt.StructuresDict")
def has_attribute(
    molecular_system, attribute, include_none=False, skip_digestion=False
):
    """
    Checking if form molsysmt.StructuresDict supports a specific attribute.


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

    if not attributes[attribute] or include_none:
        return attributes[attribute]
    if attribute == "n_structures":
        return True
    if attribute == "structure_index":
        from .get_structural_attributes import get_n_structures_from_system

        return get_n_structures_from_system(molecular_system, skip_digestion=True) > 0
    if attribute in {"n_atoms", "atom_index"}:
        from .get_topological_attributes import get_n_atoms_from_system

        return get_n_atoms_from_system(molecular_system, skip_digestion=True) > 0
    if attribute == "total_energy":
        return all(
            molecular_system.get(key) is not None
            for key in ("potential_energy", "kinetic_energy")
        )
    if attribute in {"box_shape", "box_angles", "box_lengths", "box_volume"}:
        attribute = "box"
    return molecular_system.get(attribute) is not None
