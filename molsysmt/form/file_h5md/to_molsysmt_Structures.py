from molsysmt._private.argdigest import arg_digest
from molsysmt.native.h5md_file_handler import H5mdFileHandler


@arg_digest(form="file:h5md")
def to_molsysmt_Structures(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """Reading selected H5MD coordinates and aligned structural fields.

    Parameters
    ----------
    item : str or pathlib.Path
        H5MD 1.0 or 1.1 trajectory with one fixed particle population.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom positions to include in output order.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure positions to include in output order.
    skip_digestion : bool, default=False
        Skip argument validation for an already validated internal call.

    Returns
    -------
    molsysmt.Structures
        Selected positions and cells in nm, aligned velocities in nm/ps,
        sample times in ps and step labels. Velocity is present when its
        samples align to the position axis.

    Examples
    --------
    >>> from molsysmt import get_form
    >>> get_form("trajectory.h5md")
    'file:h5md'
    """
    with H5mdFileHandler(item) as reader:
        return reader.read_structures(atom_indices, structure_indices, record=True)
