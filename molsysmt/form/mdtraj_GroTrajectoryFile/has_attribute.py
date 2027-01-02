from molsysmt._private.argdigest import arg_digest


@arg_digest(form="mdtraj.GroTrajectoryFile")
def has_attribute(
    molecular_system, attribute, include_none=False, skip_digestion=False
):
    """
    Checking if form mdtraj.GroTrajectoryFile supports a specific attribute.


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

    if not include_none and attribute == "time":
        from .get_structural_attributes import _source_metadata

        return _source_metadata(molecular_system)[1]
    return attributes[attribute]
