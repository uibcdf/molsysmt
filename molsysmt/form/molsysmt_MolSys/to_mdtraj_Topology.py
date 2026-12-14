from molsysmt._private.argdigest import arg_digest


@arg_digest(form="molsysmt.MolSys")
def to_mdtraj_Topology(
    item,
    atom_indices="all",
    skip_digestion=False,
    *,
    structure_indices="all",
    chemical_state="reference",
):
    """
    Converting from molsysmt.MolSys to mdtraj.Topology.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Select the structures whose state links to resolve with 'structure'.
        The topology itself carries no coordinates.
    chemical_state : str or int, default='reference'
        Use the reference state, an explicit state index or 'structure'.
        The latter requires one known state shared by the selected structures.
        The state supplies both bonds and formal charges.

    Returns
    -------
    mdtraj.Topology
        Resulting object in mdtraj.Topology form.


    .. versionadded:: 1.0.0
    """

    from molsysmt.form.mdtraj_Topology._from_native import export_native

    from ._engine_state import resolve_export_state

    state_index = resolve_export_state(
        item, chemical_state, structure_indices, record=True
    )
    return export_native(
        item.topology,
        atom_indices=atom_indices,
        chemical_states=item.chemical_states,
        chemical_state_index=state_index,
        skip_digestion=True,
    )
