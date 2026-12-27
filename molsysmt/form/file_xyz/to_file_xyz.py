from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:xyz")
def to_file_xyz(
    item,
    atom_indices="all",
    structure_indices="all",
    output_filename=None,
    skip_digestion=False,
):
    """
    Converting from file:xyz to file:xyz.


    Parameters
    ----------
    item : molecular system
        ASCII dump with counts followed by one xyz triplet in nm per line.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom positions in request order, including repetitions.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    output_filename : str or pathlib.Path, default=None
        Output file path for serialization.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    file:xyz
        A path to an independent copy or a selected coordinate stream in nm.


    .. versionadded:: 1.0.0
    """

    from .extract import extract

    return extract(
        item,
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        output_filename=output_filename,
        skip_digestion=True,
    )
