from molsysmt._private.argdigest import arg_digest


@arg_digest(form="string:alphafold_id")
def extract(
    item,
    atom_indices="all",
    structure_indices="all",
    copy_if_all=True,
    skip_digestion=False,
):
    """
    Retaining a whole AlphaFold identifier without fetching the entry.


    Parameters
    ----------
    item : str
        AlphaFold DB identifier such as ``AF-P52270-F1-model_v6``.
    atom_indices : str, default='all'
        Only the full atom inventory can be represented.
    structure_indices : str, default='all'
        Only the complete set of downloaded models can be represented.
    copy_if_all : object, default=True
        The identifier is immutable, so both values preserve its spelling.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    string:alphafold_id
        The original immutable identifier, with its exact spelling.


    Raises
    ------
    NotImplementedMethodError
        A subset of an entry cannot be represented by its accession.

    .. versionadded:: 1.0.0
    """

    from .._structure_entry import require_whole_entry

    require_whole_entry(atom_indices, structure_indices, form="string:alphafold_id")
    return item
