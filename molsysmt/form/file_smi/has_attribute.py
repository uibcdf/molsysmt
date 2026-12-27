from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:smi")
def has_attribute(
    molecular_system, attribute, include_none=False, skip_digestion=False
):
    """
    Checking if form file:smi supports a specific attribute.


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

    if attribute == "isotope" and not include_none:
        from molsysmt.form._smiles import has_isotope, records

        return any(has_isotope(text) for _, text, _ in records(molecular_system))
    return attributes[attribute]
