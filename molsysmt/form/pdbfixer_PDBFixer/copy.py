from molsysmt._private.argdigest import arg_digest


@arg_digest(form="pdbfixer.PDBFixer")
def copy(item, skip_digestion=False):
    """
    Creating a copy of an item of form pdbfixer.PDBFixer.


    Parameters
    ----------
    item : molecular system
        Source object, including any repair decisions and template registrations.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    pdbfixer.PDBFixer
        Independent snapshot using the same OpenMM execution platform.


    .. versionadded:: 1.0.0
    """

    from copy import deepcopy

    # The OpenMM platform is a process-level runtime handle.
    return deepcopy(item, {id(item.platform): item.platform})
