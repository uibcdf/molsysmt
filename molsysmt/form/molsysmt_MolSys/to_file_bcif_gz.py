from molsysmt._private.argdigest import arg_digest


@arg_digest(form="molsysmt.MolSys")
def to_file_bcif_gz(
    item,
    atom_indices="all",
    structure_indices="all",
    output_filename=None,
    skip_digestion=False,
):
    """Writing selected native atom sites to a new bcif.gz file.

    Parameters
    ----------
    item : molsysmt.MolSys
        One inventory with coordinates and a shared chemical state.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Zero-based atom positions in the source.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Zero-based structures in output order.
    output_filename : str or pathlib.Path, default=None
        New destination path. Existing files are protected.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    str or pathlib.Path
        Destination containing the selected sites in angstroms.

    Notes
    -----
    Use get_missing_bonds=False when reading only the exported connectivity.
    One conventional cell and one primary site per atom are supported.

    .. versionadded:: 1.0.0
    """
    from ._cif_export import write_file

    return write_file(
        item, output_filename, "file:bcif.gz", atom_indices, structure_indices
    )
