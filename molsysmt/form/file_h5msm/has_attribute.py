from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:h5msm")
def has_attribute(molecular_system, attribute, include_none=False, skip_digestion=True):
    """
    Checking if form file:h5msm supports a specific attribute.


    Parameters
    ----------
    molecular_system : molecular system
        Molecular system in any supported MolSysMT format.
    attribute : object
        Argument attribute.
    include_none : object, default=False
        Argument include_none.
    skip_digestion : bool, default=True
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    bool
        True if condition is satisfied, False otherwise.


    .. versionadded:: 1.0.0
    """

    from ._modular_query import query_has_attribute

    return query_has_attribute(molecular_system, attribute, include_none)
