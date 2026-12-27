from molsysmt._private.argdigest import arg_digest


@arg_digest(form="openmm.GromacsTopFile")
def copy(item, skip_digestion=False):
    """
    Creating a copy of an item of form openmm.GromacsTopFile.


    Parameters
    ----------
    item : molecular system
        Parsed openmm.GromacsTopFile with its template and parameter information.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    openmm.GromacsTopFile
        Complete inventory with its force-field information.


    .. versionadded:: 1.0.0
    """

    from copy import deepcopy

    tmp_item = deepcopy(item)

    return tmp_item
