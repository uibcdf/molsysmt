from molsysmt._private.argdigest import arg_digest


@arg_digest(form="openmm.AmberInpcrdFile")
def has_attribute(
    molecular_system, attribute, include_none=False, skip_digestion=False
):
    """
    Checking if form openmm.AmberInpcrdFile supports a specific attribute.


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

    if include_none or not attributes[attribute]:
        return attributes[attribute]
    if attribute == "structure_id":
        return False
    if attribute == "velocities":
        return molecular_system.velocities is not None
    if attribute == "box" or attribute.startswith("box_"):
        return molecular_system.boxVectors is not None
    return True
