from molsysmt._private.argdigest import arg_digest


@arg_digest(form="molsysmt.MolecularMechanicsDict")
def has_attribute(
    molecular_system, attribute, include_none=False, skip_digestion=False
):
    """
    Checking if form molsysmt.MolecularMechanicsDict supports a specific attribute.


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
    if attribute in {"atom_index", "n_atoms"}:
        from molsysmt._private.mechanics_parameters import atom_count

        return atom_count(molecular_system) is not None
    return molecular_system.get(attribute) is not None
