from molsysmt._private.argdigest import arg_digest


@arg_digest(form="mdtraj.HDF5TrajectoryFile")
def to_molsysmt_Structures(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from mdtraj.HDF5TrajectoryFile to molsysmt.Structures.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom positions (0-based) in query order, including repeats.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Source structure positions (0-based), preserving order and repetitions.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysmt.Structures
        Resulting object in molsysmt.Structures form.


    .. versionadded:: 1.0.0
    """

    from molsysmt.native import Structures

    from ._selection import read_fields

    fields = read_fields(item, atom_indices, structure_indices)
    return Structures(**fields, skip_digestion=True)
