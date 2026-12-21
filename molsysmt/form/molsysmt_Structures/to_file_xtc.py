from molsysmt._private.argdigest import arg_digest


@arg_digest(form="molsysmt.Structures")
def to_file_xtc(
    item,
    output_filename=None,
    atom_indices="all",
    structure_indices="all",
    skip_digestion=False,
):
    """Writing selected native structures to an XTC trajectory.

    Parameters
    ----------
    item : molsysmt.Structures
        Native structures with Cartesian coordinates.
    output_filename : str or pathlib.Path, default=None
        Destination path for a complete XTC file.
    atom_indices : int, array-like or 'all', default='all'
        Zero-based atom indices in output order.
    structure_indices : int, array-like or 'all', default='all'
        Zero-based structure indices in output order.
    skip_digestion : bool, default=False
        Skip validation for previously digested arguments.

    Returns
    -------
    file:xtc
        Path to the written trajectory.

    Notes
    -----
    XTC stores positions, boxes, times and signed 32-bit step labels.
    Missing times and steps use the output structure positions. Missing
    boxes use the zero matrix. For compressed structures, the writer uses
    the stored ``xtc_precision`` column where covered, with a default scale
    of 1000 inverse nanometers.

    Examples
    --------
    >>> from pathlib import Path
    >>> from tempfile import TemporaryDirectory
    >>> import molsysmt as msm
    >>> source = msm.systems["rhodopsin"]["md_1u19.xtc"]
    >>> molsys = msm.convert(source, to_form="molsysmt.Structures",
    ...                      selection=[3, 1], structure_indices=[2, 0])
    >>> with TemporaryDirectory() as folder:
    ...     output = to_file_xtc(molsys, Path(folder) / "selected.xtc")
    ...     assert msm.get(output, n_atoms=True, n_structures=True) == [2, 2]
    """
    from molsysmt.native.xtc_file_handler import write_structures

    selected = item.extract(
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        copy_if_all=False,
        skip_digestion=True,
    )
    return write_structures(selected, output_filename)
