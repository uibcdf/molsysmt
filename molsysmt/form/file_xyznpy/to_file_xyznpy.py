from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:xyznpy")
def to_file_xyznpy(
    item,
    atom_indices="all",
    structure_indices="all",
    output_name=None,
    copy_if_all=True,
    skip_digestion=False,
    *,
    output_filename=None,
):
    """
    Converting from file:xyznpy to file:xyznpy.


    Parameters
    ----------
    item : molecular system
        NumPy shape record followed by a coordinate array in nm.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom positions in request order, including repetitions.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    output_name : str or pathlib.Path, default=None
        Legacy alias for output_filename. Supply at most one destination.
    output_filename : str or pathlib.Path, default=None
        Canonical destination forwarded to the registered extraction route,
        with its documented copy, selection and availability limits.
    copy_if_all : object, default=True
        Copy all bytes by default. False permits reuse on a full selection.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    file:xyznpy
        A path to an independent copy or a selected coordinate stream in nm.


    Raises
    ------
    ArgumentConflictError
        If both destination spellings are supplied.


    .. versionadded:: 1.0.0
    """

    from molsysmt._private.files_and_directories import resolve_output_filename

    output_filename = resolve_output_filename(
        output_filename, output_name, caller="molsysmt.form.file_xyznpy.to_file_xyznpy"
    )
    from .extract import extract

    return extract(
        item,
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        output_filename=output_filename,
        copy_if_all=copy_if_all,
        skip_digestion=True,
    )
