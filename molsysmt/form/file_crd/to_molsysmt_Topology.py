from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:crd")
def to_molsysmt_Topology(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from file:crd to molsysmt.Topology.


    Parameters
    ----------
    item : file:crd
        Input CHARMM coordinate file in standard or extended format.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Source atom positions to retain. Native topological extraction uses
        sorted atom-index order, including in the combined MolSys output.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices to retain from the single available structure.
        A topological-only output does not depend on this axis.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysmt.Topology
        Resulting object in molsysmt.Topology form.


    Notes
    -----
    Atom, group and chain IDs are string labels. Positional indices remain
    integers. Metadata conversion does not establish covalent connectivity
    or a complete chemical state.

    Examples
    --------
    >>> import molsysmt as msm
    >>> molsys = msm.systems['POPC']['popc.crd']
    >>> converted = to_molsysmt_Topology(molsys, atom_indices=[2, 0])
    >>> converted.n_atoms
    2

    .. versionadded:: 1.0.0
    """

    from ._card import read_card, topology

    return topology(read_card(item), atom_indices)
