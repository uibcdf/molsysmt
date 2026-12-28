from molsysmt._private.argdigest import arg_digest


@arg_digest(form="string:uniprot_id")
def has_attribute(
    molecular_system, attribute, include_none=False, skip_digestion=False
):
    """
    Checking if form string:uniprot_id supports a specific attribute.


    Parameters
    ----------
    molecular_system : molecular system
        Molecular system in any supported MolSysMT format.
    attribute : str
        Canonical attribute name.
    include_none : bool, default=False
        Check declarations without retrieving the record.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    bool
        True if condition is satisfied, False otherwise.


    .. versionadded:: 1.0.0
    """

    from .attributes import attributes

    if include_none or not attributes.get(attribute):
        return attributes.get(attribute, False)
    from ..molsysmt_Topology.has_attribute import has_attribute as assigned
    from ._entry import native

    return assigned(native(molecular_system), attribute, skip_digestion=True)
