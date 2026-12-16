from molsysmt._private.argdigest import arg_digest


@arg_digest(form="molsysmt.MolecularMechanics")
def has_attribute(
    molecular_system, attribute, include_none=False, skip_digestion=False
):
    """
    Checking if form molsysmt.MolecularMechanics supports a specific attribute.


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
    if attribute == "particle_parameters":
        return molecular_system.n_particles is not None
    if attribute in {"atom_index", "n_atoms"}:
        return molecular_system._atom_count() is not None
    return getattr(molecular_system, attribute) is not None
