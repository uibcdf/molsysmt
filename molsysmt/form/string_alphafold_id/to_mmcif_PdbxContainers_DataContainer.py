from molsysmt._private.argdigest import arg_digest


@arg_digest(form="string:alphafold_id")
def to_mmcif_PdbxContainers_DataContainer(
    item,
    atom_indices="all",
    structure_indices="all",
    skip_digestion=False,
    *,
    copy_if_all=True,
):
    """
    Converting from string:alphafold_id to mmcif.PdbxContainers.DataContainer.


    Parameters
    ----------
    item : str
        AlphaFold DB identifier such as ``AF-P52270-F1-model_v6``.
    atom_indices : str, default='all'
        Only the full atom inventory can be represented.
    structure_indices : str, default='all'
        Only the complete set of downloaded models can be represented.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    copy_if_all : bool, default=True
        Return an independent container. Internal projections can borrow
        the parsed document for the lifetime of the caller's query.

    Returns
    -------
    mmcif.PdbxContainers.DataContainer
        The matching model document. Use an advertised BinaryCIF resource
        or the CIF resource when no BinaryCIF is listed.


    .. versionadded:: 1.0.0
    """

    from .._structure_entry import require_whole_entry
    from ._entry import container

    require_whole_entry(atom_indices, structure_indices, form="string:alphafold_id")
    document = container(item)
    if copy_if_all:
        from copy import deepcopy

        return deepcopy(document)
    return document
