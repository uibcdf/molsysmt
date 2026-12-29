from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:fasta")
def has_attribute(
    molecular_system, attribute, include_none=False, skip_digestion=False
):
    """
    Checking if form file:fasta supports a specific attribute.


    Parameters
    ----------
    molecular_system : molecular system
        Molecular system in any supported MolSysMT format.
    attribute : object
        Canonical attribute name.
    include_none : bool, default=False
        Check declarations without reading the file.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    bool
        True if condition is satisfied, False otherwise.


    .. versionadded:: 1.0.0
    """

    from . import attributes

    if include_none or not attributes.get(attribute):
        return attributes.get(attribute, False)
    from .._sequence_records import present

    return present(molecular_system, "fasta", attribute)
