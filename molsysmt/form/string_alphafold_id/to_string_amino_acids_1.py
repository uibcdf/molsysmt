from molsysmt._private.argdigest import arg_digest


@arg_digest(form="string:alphafold_id")
def to_string_amino_acids_1(
    item,
    atom_indices="all",
    structure_indices="all",
    output_filename=None,
    skip_digestion=False,
):
    """
    Converting from string:alphafold_id to string:amino_acids_1.


    Parameters
    ----------
    item : str
        AlphaFold DB identifier such as ``AF-P52270-F1-model_v6``.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Only 'all' is supported. A sequence has no atom axis.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Only 'all' is valid for this complete resource.
    output_filename : str or pathlib.Path, default=None
        Reserved for compatibility. This string conversion writes no file.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    string:amino_acids_1
        The sequence declared by the matching descriptor. Its positions are
        independent of the coordinate model's observed group indices.


    .. versionadded:: 1.0.0
    """

    from .._structure_entry import require_whole_entry
    from ..string_amino_acids_1.is_form import is_form
    from ._entry import sequence

    require_whole_entry(atom_indices, structure_indices, form="string:alphafold_id")
    text = sequence(item)
    return text if is_form(text) else "amino_acids_1:" + text
