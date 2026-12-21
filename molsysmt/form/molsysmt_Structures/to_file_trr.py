from molsysmt._private.argdigest import arg_digest


@arg_digest(form="molsysmt.Structures")
def to_file_trr(
    item,
    output_filename=None,
    atom_indices="all",
    structure_indices="all",
    skip_digestion=False,
):
    """Writing selected native structures to an TRR trajectory.

    Parameters
    ----------
    item : molsysmt.Structures
        Native structures with coordinates or velocities.
    output_filename : str or pathlib.Path, default=None
        Destination path for a complete TRR file.
    atom_indices : int, array-like or 'all', default='all'
        Zero-based atom indices in output order.
    structure_indices : int, array-like or 'all', default='all'
        Zero-based structure indices in output order.
    skip_digestion : bool, default=False
        Skip validation for previously digested arguments.

    Returns
    -------
    file:trr
        Path to the written trajectory.

    Notes
    -----
    TRR stores coordinates, velocities, boxes, times and signed 32-bit step
    labels. Missing time and steps use the output structure positions.
    Covered TRR precision and lambda columns are preserved. Otherwise the
    output uses double precision and lambda zero.

    Examples
    --------
    >>> from pathlib import Path
    >>> from tempfile import TemporaryDirectory
    >>> import molsysmt as msm
    >>> source = msm.systems["rhodopsin"]["md_1u19.trr"]
    >>> molsys = msm.convert(source, to_form="molsysmt.Structures",
    ...                      selection=[3, 1], structure_indices=[2, 0])
    >>> with TemporaryDirectory() as folder:
    ...     output = to_file_trr(molsys, Path(folder) / "selected.trr")
    ...     assert msm.get(output, n_atoms=True, n_structures=True) == [2, 2]
    """
    from molsysmt.native.trr_file_handler import write_structures

    selected = item.extract(
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        copy_if_all=False,
        skip_digestion=True,
    )
    return write_structures(selected, output_filename)
