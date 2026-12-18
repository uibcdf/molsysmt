from molsysmt._private.argdigest import arg_digest


@arg_digest(form="parmed.Structure")
def copy(item, skip_digestion=False):
    """
    Creating a copy of an item of form parmed.Structure.


    Parameters
    ----------
    item : molecular system
        Argument item.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    parmed.Structure
        Detached inventory and structures with the original PDB symmetry.


    .. versionadded:: 1.0.0
    """

    from copy import deepcopy

    tmp_item = deepcopy(item)
    # ParmEd's serialization state omits the symmetry used by its PDB writer.
    tmp_item.symmetry = deepcopy(getattr(item, "symmetry", None))

    return tmp_item
