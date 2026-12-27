from molsysmt._private.argdigest import arg_digest


@arg_digest(form="parmed.GromacsTopologyFile")
def copy(item, skip_digestion=False):
    """
    Creating a copy of an item of form parmed.GromacsTopologyFile.


    Parameters
    ----------
    item : molecular system
        Parsed parmed.GromacsTopologyFile with its template and parameter information.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    parmed.GromacsTopologyFile
        Complete inventory with its force-field information.


    .. versionadded:: 1.0.0
    """

    from copy import deepcopy

    # The ParmEd pickle protocol omits input templates and included paths.
    # Keep the ordinary structural copy and restore this reader metadata.
    memo = {}
    result = deepcopy(item, memo)
    for name in ("molecules", "itps"):
        if hasattr(item, name):
            setattr(result, name, deepcopy(getattr(item, name), memo))
    return result
