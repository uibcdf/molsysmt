from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:tpr")
def to_molsysmt_MolSys(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """Reading a versioned GROMACS TPR inventory and initial conformation.

    Parameters
    ----------
    item : str or pathlib.Path
        TPR file in the supported structural profile.
    atom_indices : int, array-like or 'all', default='all'
        Zero-based particle positions. The inventory retains source order.
    structure_indices : int, array-like or 'all', default='all'
        Positions of the initial structure on its length-one axis.
    skip_digestion : bool, default=False
        Skip validation of already normalized arguments.

    Returns
    -------
    molsysmt.MolSys
        Native inventory and explicit compiled chemical edges with coordinates
        in nm and velocities in nm/ps where present.

    Notes
    -----
    Structural projection supports release-tagged TPX versions 133–138,
    generations 28 and 29. Molecular mechanics parameters, alchemical
    assignments and the compiled run input remain in the source TPR file.
    """
    from molsysmt.native.tpr_file_handler import TprFileHandler

    return TprFileHandler(item).to_molsys(atom_indices, structure_indices)
