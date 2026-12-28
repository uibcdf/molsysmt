from molsysmt._private.argdigest import arg_digest


@arg_digest(form="string:alphafold_id")
def to_file_bcif(
    item,
    atom_indices="all",
    structure_indices="all",
    output_filename=None,
    skip_digestion=False,
):
    """
    Converting from string:alphafold_id to file:bcif.


    Parameters
    ----------
    item : str
        AlphaFold DB identifier such as ``AF-P52270-F1-model_v6``.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Only 'all' is supported for the original file.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Only 'all' is valid for this complete resource.
    output_filename : str or pathlib.Path, default=None
        Output file path for serialization.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    file:bcif
        Resulting object in file:bcif form.


    Notes
    -----
    The model identifier and any requested version must match the
    advertised file. Download to staging beside the destination before
    replacing it. Without a path the adapter uses the validated file name.

    .. versionadded:: 1.0.0
    """
    from ._entry import download_entry

    return download_entry(
        item, "bcif", output_filename, atom_indices, structure_indices
    )
