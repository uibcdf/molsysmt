from molsysmt._private.argdigest import arg_digest


@arg_digest(form="mdtraj.Topology")
def to_molsysmt_MolSys(item, atom_indices="all", skip_digestion=False):
    """Converting declared inventory and chemistry to independent native domains.

    Parameters
    ----------
    item : molecular system
        Source form supplying its declared atom inventory and connectivity.
    atom_indices : str or array-like of int, default='all'
        Source atom indices to retain together with their induced chemistry.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    Returns
    -------
    molsysmt.MolSys
        Native domains preserving available source chemistry without coordinates.

    .. versionadded:: 1.0.0
    """
    from ._read_native import read_native
    from ._selection import retained_atoms

    atom_indices = retained_atoms(item, atom_indices, to_molsysmt_MolSys)

    return read_native(item, atom_indices=atom_indices, skip_digestion=True)
