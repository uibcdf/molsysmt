from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:pdb.gz")
def has_attribute(
    molecular_system, attribute, include_none=False, skip_digestion=False
):
    """Checking attribute delivery from compressed PDB inputs.

    Parameters
    ----------
    molecular_system : molecular system
        Gzip PDB path to inspect.
    attribute : str
        Registered attribute whose native PDB delivery is requested.
    include_none : bool, default=False
        Check support without reading the source. Otherwise box attributes
        require a complete CRYST1 cell.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    bool
        Whether the native PDB handler can deliver the requested attribute.
    """
    from .attributes import attributes

    if not include_none and (attribute == "box" or attribute.startswith("box_")):
        from io import StringIO

        from molsysmt._private.pdb_reader import has_pdb_cell

        from ._read import read_text

        with StringIO(read_text(molecular_system)) as stream:
            return attributes[attribute] and has_pdb_cell(stream)
    return attributes[attribute]
