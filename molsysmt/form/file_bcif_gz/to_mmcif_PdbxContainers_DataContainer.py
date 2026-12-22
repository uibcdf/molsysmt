from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:bcif.gz")
def to_mmcif_PdbxContainers_DataContainer(
    item, atom_indices="all", skip_digestion=False
):
    """
    Converting from file:bcif.gz to mmcif.PdbxContainers.DataContainer.


    Parameters
    ----------
    item : str or pathlib.Path
        Path to the BinaryCIF file to read.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    mmcif.PdbxContainers.DataContainer
        Resulting object in mmcif.PdbxContainers.DataContainer form.


    .. versionadded:: 1.0.0
    """

    from molsysmt.native.bcif_file_handler import BinaryCifFileHandler
    from molsysmt.native.cif_file_handler import first_cif_container

    return first_cif_container(
        BinaryCifFileHandler(item).read_containers(),
        file_format="BCIF_GZ",
        caller="molsysmt.form.file_bcif_gz.to_mmcif_PdbxContainers_DataContainer",
    )
