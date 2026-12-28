from molsysmt._private.argdigest import arg_digest


@arg_digest(form="string:alphafold_id")
def copy(item, skip_digestion=False):
    """
    Creating a copy of an item of form string:alphafold_id.


    Parameters
    ----------
    item : str
        AlphaFold DB identifier such as ``AF-P52270-F1-model_v6``.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    string:alphafold_id
        The original immutable identifier, with its exact spelling.


    .. versionadded:: 1.0.0
    """

    return item
