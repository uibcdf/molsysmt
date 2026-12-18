from molsysmt._private.argdigest import arg_digest


@arg_digest(form="openmm.CharmmPsfFile")
def to_molsysmt_MolSys(item, atom_indices="all", skip_digestion=False):
    """Reading explicit PSF connectivity, charges and force-field labels.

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
        Selected atoms and covalent bonds with partial charges in elementary
        charge units and force-field types. No coordinates, particle masses,
        higher-order terms or chemical bond orders are supplied.

    .. versionadded:: 1.0.0
    """
    from ._projection import read_native

    return read_native(item, atom_indices)
