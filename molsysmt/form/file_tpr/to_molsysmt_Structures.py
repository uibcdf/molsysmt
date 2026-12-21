from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:tpr")
def to_molsysmt_Structures(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """Reading the initial coordinates, velocities and box of a TPR.

    Parameters
    ----------
    item : str or pathlib.Path
        TPR file in the supported structural profile.
    atom_indices : int, array-like or 'all', default='all'
        Zero-based particle positions in output order.
    structure_indices : int, array-like or 'all', default='all'
        Positions of the initial structure on its length-one axis.
    skip_digestion : bool, default=False
        Skip validation of already normalized arguments.

    Returns
    -------
    molsysmt.Structures
        Available coordinates and box in nm and velocities in nm/ps.
    """
    from molsysmt.native.tpr_file_handler import TprFileHandler

    return TprFileHandler(item).to_structures(atom_indices, structure_indices)
