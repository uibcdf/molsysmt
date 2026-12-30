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

    return supported(molecular_system, attribute, skip_digestion=True)
