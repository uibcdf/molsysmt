from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:bcif.gz")
def has_attribute(
    molecular_system, attribute, include_none=False, skip_digestion=False
):
    """
    Checking if form file:bcif.gz supports a specific attribute.


    Parameters
    ----------
    molecular_system : molecular system
        Molecular system in any supported MolSysMT format.
    attribute : object
        Canonical attribute to inspect in the first data block.
    include_none : bool, default=False
        Check form support without reading the file.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    bool
        True if condition is satisfied, False otherwise.


    .. versionadded:: 1.0.0
    """

    from .._structure_entry import has_cif_attribute
    from .attributes import attributes
    from .to_mmcif_PdbxContainers_DataContainer import (
        to_mmcif_PdbxContainers_DataContainer as read,
    )

    return has_cif_attribute(
        molecular_system, attribute, include_none, attributes, read
    )
