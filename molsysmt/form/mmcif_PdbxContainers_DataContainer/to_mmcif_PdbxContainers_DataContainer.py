from molsysmt._private.argdigest import arg_digest


@arg_digest(form="mmcif.PdbxContainers.DataContainer")
def to_mmcif_PdbxContainers_DataContainer(
    item,
    atom_indices="all",
    structure_indices="all",
    copy_if_all=True,
    skip_digestion=False,
):
    """
    Converting from mmcif.PdbxContainers.DataContainer to mmcif.PdbxContainers.DataContainer.


    Parameters
    ----------
    item : mmcif.PdbxContainers.DataContainer
        Parsed categories for one deposited entry.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    copy_if_all : bool, default=True
        Copy all categories. False allows sharing an entire input container.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    mmcif.PdbxContainers.DataContainer
        An independent copy of the full block by default. A complete request
        with copy_if_all=False reuses the original container.


    .. versionadded:: 1.0.0
    """

    if isinstance(item, str):
        import gzip

        from molsysmt._private.mmcif_io import load_io

        PdbxReader = load_io("PdbxReader").PdbxReader

        if item.endswith(".gz"):
            with gzip.open(item, "rt") as f:
                reader = PdbxReader(f)
                data = []
                reader.read(data)
                tmp_item = data[0]
        else:
            with open(item, "r") as f:
                reader = PdbxReader(f)
                data = []
                reader.read(data)
                tmp_item = data[0]
    else:
        tmp_item = item

    from .extract import extract

    return extract(
        tmp_item,
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        copy_if_all=copy_if_all,
        skip_digestion=True,
    )
