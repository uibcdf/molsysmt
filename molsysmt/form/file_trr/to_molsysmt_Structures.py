from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:trr")
def to_molsysmt_Structures(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """Reading selected GROMACS trajectory structures with the native Rust codec.

    Parameters
    ----------
    item : str or pathlib.Path
        TRR trajectory file.
    atom_indices : int, array-like or 'all', default='all'
        Zero-based atom positions in output order.
    structure_indices : int, array-like or 'all', default='all'
        Zero-based source structure positions in output order.
    skip_digestion : bool, default=False
        Skip validation for previously digested arguments.

    Returns
    -------
    molsysmt.Structures
        Coordinates and box in nm, velocities in nm/ps, time in ps, step
        labels and the scalar columns trr_lambda and trr_precision_bytes.

    Notes
    -----
    Coordinate, box and velocity blocks must each be consistently present
    or absent across the requested structures. The low-level TRR reader
    provides force data and field coverage on the original axes.
    """
    from molsysmt.native.trr_file_handler import TrrFileHandler

    with TrrFileHandler(item) as reader:
        return reader.read_structures(atom_indices, structure_indices, record=True)
