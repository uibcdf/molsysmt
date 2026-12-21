from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:tpr")
def to_molsysmt_Topology(item, atom_indices="all", skip_digestion=False):
    """Reading the stable atom, group and molecule inventory from a TPR.

    Parameters
    ----------
    item : str or pathlib.Path
        TPR file in the supported structural profile.
    atom_indices : int, array-like or 'all', default='all'
        Zero-based particle positions retained in source order.
    skip_digestion : bool, default=False
        Skip validation of already normalized arguments.

    Returns
    -------
    molsysmt.Topology
        Stable inventory. The MolSys conversion also provides the molecular
        connectivity and available geometry.
    """
    from molsysmt.native.tpr_file_handler import TprFileHandler

    return TprFileHandler(item).to_topology(atom_indices)
