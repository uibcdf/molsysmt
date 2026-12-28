from molsysmt._private.argdigest import arg_digest


@arg_digest(form="string:pdb_id")
def has_attribute(
    molecular_system, attribute, include_none=False, skip_digestion=False
):
    """
    Checking if form string:pdb_id supports a specific attribute.


    Parameters
    ----------
    molecular_system : molecular system
        Molecular system in any supported MolSysMT format.
    attribute : object
        Canonical attribute name.
    include_none : object, default=False
        Check declared support without downloading the deposition.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    bool
        True if condition is satisfied, False otherwise.


    .. versionadded:: 1.0.0
    """

    from .._structure_entry import has_entry_attribute
    from . import _entry
    from .attributes import attributes

    return has_entry_attribute(
        molecular_system, attribute, include_none, attributes, _entry
    )
