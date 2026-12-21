from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:trr")
def to_file_trr(
    item,
    atom_indices="all",
    structure_indices="all",
    output_filename=None,
    copy_if_all=True,
    skip_digestion=False,
):
    """Writing a complete or selected TRR trajectory with its stored fields.

    Parameters
    ----------
    item : str or pathlib.Path
        Source TRR trajectory.
    atom_indices : int, array-like or 'all', default='all'
        Zero-based atom positions in output order. Explicit indices can repeat.
    structure_indices : int, array-like or 'all', default='all'
        Zero-based record positions in output order, including repetitions.
    output_filename : str or pathlib.Path, default=None
        A distinct destination. None creates a session-owned output.
    copy_if_all : bool, default=True
        Whether to copy a complete selection when no destination is supplied.
    skip_digestion : bool, default=False
        Skip validation of already normalized arguments.

    Returns
    -------
    file:trr
        A trajectory with selected coordinates, velocities, forces, box,
        times, steps and lambda, where present in each source record.

    Notes
    -----
    Structure-only selections copy original records byte for byte. Atom
    selections preserve each retained vector in its encoded precision.
    Global virial and pressure survive a permutation of the complete atom
    set. An atom selection that changes that set omits these global blocks.

    Examples
    --------
    >>> from pathlib import Path
    >>> from tempfile import TemporaryDirectory
    >>> import molsysmt as msm
    >>> source = msm.systems["rhodopsin"]["md_1u19.trr"]
    >>> with TemporaryDirectory() as directory:
    ...     output = Path(directory) / "selected.trr"
    ...     _ = msm.convert(source, to_form=output, structure_indices=[2, 0, 2])
    ...     msm.get(output, n_structures=True)
    3
    """
    from ._adapter import extract

    return extract(
        item,
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        output_filename=output_filename,
        copy_if_all=copy_if_all,
        skip_digestion=True,
    )
