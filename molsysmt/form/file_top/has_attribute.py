from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:top")
def has_attribute(
    molecular_system, attribute, include_none=False, skip_digestion=False
):
    """
    Checking if form file:top supports a specific attribute.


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

    if not attributes.get(attribute, False):
        return False
    if include_none or attribute not in {"partial_charge", "atom_type", "bond_type"}:
        return True
    from ._inventory import read_inventory

    data = read_inventory(molecular_system)
    if attribute == "partial_charge":
        return any(value is not None for value in data["charges"])
    if attribute == "atom_type":
        from molsysmt._private.atom_types import ATOMIC_NUMBER_TO_SYMBOL

        return bool(
            (
                (data["atomic_numbers"] > 0)
                & (data["atomic_numbers"] < len(ATOMIC_NUMBER_TO_SYMBOL))
            ).any()
        )
    return bool(len(data["bonds"]))
