from molsysmt._private.argdigest import arg_digest


@arg_digest(form="MDAnalysis.Topology")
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
        Native inventory without coordinates. Formal charges can be retained
        independently of bonds. With neither a bond table nor formal charges,
        the chemical domain is absent.

    .. versionadded:: 1.0.0
    """
    from ._read_native import read_native

    return read_native(item, atom_indices=atom_indices, skip_digestion=True)
