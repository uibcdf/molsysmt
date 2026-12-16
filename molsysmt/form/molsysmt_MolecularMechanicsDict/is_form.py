def is_form(item):
    """
    Checking whether an item is an instance of form molsysmt.MolecularMechanicsDict.


    Parameters
    ----------
    item : molecular system
        Argument item.

    Returns
    -------
    bool
        True if condition is satisfied, False otherwise.


    .. versionadded:: 1.0.0
    """

    from molsysmt.native.molecular_mechanics_dict import (
        MolecularMechanicsDict,
        molecular_mechanics_parameters,
    )

    return isinstance(item, MolecularMechanicsDict) or (
        type(item) is dict and item.keys() <= molecular_mechanics_parameters
    )
