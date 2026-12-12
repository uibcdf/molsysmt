from molsysmt._private.argdigest import arg_digest


@arg_digest(form="mdtraj.AmberRestartFile")
def has_attribute(
    molecular_system, attribute, include_none=False, skip_digestion=False
):
    """
    Checking if form mdtraj.AmberRestartFile supports a specific attribute.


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

    if not include_none and attribute in {
        "box",
        "box_lengths",
        "box_angles",
        "box_shape",
        "box_volume",
    }:
        _, _, lengths, angles = molecular_system.read()
        return lengths is not None and angles is not None
    return attributes[attribute]
