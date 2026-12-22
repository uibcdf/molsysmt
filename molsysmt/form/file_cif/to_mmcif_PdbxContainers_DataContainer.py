from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:cif")
def to_mmcif_PdbxContainers_DataContainer(
    item, atom_indices="all", skip_digestion=False
):
    """
    Converting from file:cif to mmcif.PdbxContainers.DataContainer.


    Parameters
    ----------
    item : molecular system
        Argument item.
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

    from molsysmt.native.cif_file_handler import CifFileHandler, first_cif_container

    return first_cif_container(
        CifFileHandler(item).read_containers(),
        file_format="CIF",
        caller="molsysmt.form.file_cif.to_mmcif_PdbxContainers_DataContainer",
    )
