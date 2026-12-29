from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:pdb")
def has_attribute(
    molecular_system, attribute, include_none=False, skip_digestion=False
):
    """
    Checking if form file:pdb supports a specific attribute.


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
        from molsysmt._private.pdb_reader import file_has_pdb_cell

        return attributes[attribute] and file_has_pdb_cell(molecular_system)
    return attributes[attribute]
