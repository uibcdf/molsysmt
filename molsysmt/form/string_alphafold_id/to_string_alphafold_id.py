from molsysmt._private.argdigest import arg_digest


@arg_digest(form="string:alphafold_id")
def to_string_alphafold_id(
    item,
    atom_indices="all",
    structure_indices="all",
    copy_if_all=True,
    skip_digestion=False,
):
    """
    Converting from string:alphafold_id to string:alphafold_id.


    Parameters
    ----------
    item : str
        AlphaFold DB identifier such as ``AF-P52270-F1-model_v6``.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Only 'all' is valid for a model identifier.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Only 'all' is valid for this complete resource.
    copy_if_all : bool, default=True
        The immutable identifier retains its original spelling in either case.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    string:alphafold_id
        Resulting object in string:alphafold_id form.


    .. versionadded:: 1.0.0
    """

    from .extract import extract

    return extract(
        item,
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        copy_if_all=copy_if_all,
        skip_digestion=True,
    )
