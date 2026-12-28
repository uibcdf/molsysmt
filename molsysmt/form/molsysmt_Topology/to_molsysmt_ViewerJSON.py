from molsysmt._private.argdigest import arg_digest


@arg_digest(form="molsysmt.Topology")
def to_molsysmt_ViewerJSON(item, skip_digestion=False, *, atom_indices="all"):
    """
    Converting from molsysmt.Topology to molsysmt.ViewerJSON.


    Parameters
    ----------
    item : molsysmt.Topology
        Source of the graphics projection.
    atom_indices : int, list, tuple or numpy.ndarray, default='all'
        Zero-based atoms to include.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysmt.ViewerJSON
        Graphics payload containing ordinary JSON scalars and containers.
        Missing table values become null; bond endpoints are positional indices.

    Notes
    -----
    Per-atom group_index, chain_index and entity_index columns retain distinct
    identities when labels repeat. ID columns remain strings; this graphics
    projection omits molecule metadata and is not a full topology archive.

    Examples
    --------
    >>> from molsysmt.native import Topology
    >>> payload = to_molsysmt_ViewerJSON(Topology(n_atoms=2))
    >>> len(payload.data["atoms"]["atom_id"])
    2

    .. versionadded:: 1.0.0
    """

    from molsysmt.form._graphics import require_axes
    from molsysmt.form.molsysmt_ViewerJSON._from_native import export_native

    require_axes(atom_indices)
    selected = item.extract(
        atom_indices=atom_indices, copy_if_all=False, skip_digestion=True
    )
    return export_native(selected, skip_digestion=True)
