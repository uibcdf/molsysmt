from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:mol2")
def to_file_mol2(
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
    Converting from file:mol2 to file:mol2.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Only 'all' is supported for a byte-preserving file copy.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Only 'all' is supported for a byte-preserving file copy.
    output_name : str or pathlib.Path, default=None
        Legacy destination alias. Prefer output_filename; do not provide both.
    output_filename : str or pathlib.Path, default=None
        Canonical destination forwarded to the registered extraction route,
        with its documented copy, selection and availability limits.
    copy_if_all : bool, default=True
        Create an independent session file when no destination is supplied.
        False returns the source path when the destination is absent or
        repeats the source path exactly. A distinct destination gets a copy.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    file:mol2
        Resulting object in file:mol2 form.


    Raises
    ------
    ArgumentConflictError
        If both destination spellings are supplied.


    .. versionadded:: 1.0.0
    """

    from molsysmt._private.files_and_directories import resolve_output_filename

    output_filename = resolve_output_filename(
        output_filename, output_name, caller="molsysmt.form.file_mol2.to_file_mol2"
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
