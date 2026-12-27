from molsysmt._private.argdigest import arg_digest


@arg_digest(form="openmm.GromacsTopFile")
def to_molsysmt_MolSys(
    item, atom_indices="all", skip_digestion=False, *, structure_indices="all"
):
    """Converting declared inventory and chemistry to independent native domains.

    Parameters
    ----------
    item : molecular system
        Source form supplying its declared atom inventory and connectivity.
    atom_indices : str or array-like of int, default='all'
        Source atom indices to retain together with their induced chemistry.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    structure_indices : int, list, tuple, or numpy.ndarray, or str, default='all'
        Select positions on the optional box axis. No coordinates are synthesized.

    Returns
    -------
    molsysmt.MolSys
        Native domains preserving available source chemistry without coordinates.

    .. versionadded:: 1.0.0
    """

    from ._inventory import read_native

    return read_native(item, atom_indices, structure_indices, topology_only=False)
