from molsysmt._private.argdigest import arg_digest


@arg_digest(form="molsysmt.PDBFileHandler")
def has_attribute(
    molecular_system, attribute, include_none=False, skip_digestion=False
):
    """
    Checking if form molsysmt.PDBFileHandler supports a specific attribute.


    Parameters
    ----------
    molecular_system : molecular system
        Molecular system in any supported MolSysMT format.
    attribute : str
        Registered attribute to check in the PDB source.
    include_none : bool, default=False
        Return form support even when the CRYST1 cell is absent.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    bool
        True if condition is satisfied, False otherwise.


    .. versionadded:: 1.0.0
    """

    from . import attributes

    if not include_none and (attribute == "box" or attribute.startswith("box_")):
        return attributes[attribute] and molecular_system.content.cryst1 is not None
    return attributes[attribute]
