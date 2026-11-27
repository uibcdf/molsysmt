from smonitor import signal

from molsysmt._private.argdigest import arg_digest


def _openmm_chemical_state_index(item, chemical_state, structure_indices):
    states = item.chemical_states
    if chemical_state is None or chemical_state == "reference":
        return states.reference_chemical_state_index if states is not None else None
    if states is None:
        from molsysmt._private.smonitor import StructuralInconsistencyError

        raise StructuralInconsistencyError(
            reason="OpenMM export requires an existing chemical state for this selection.",
            caller=__name__,
        )
    if chemical_state == "structure":
        return item._resolve_structure_chemical_state_index(structure_indices)
    return states._resolve_index(chemical_state)


@signal(tags=["conversion"])
@arg_digest(form="molsysmt.MolSys")
def to_openmm_Topology(
    item,
    atom_indices="all",
    structure_indices="all",
    skip_digestion=False,
    *,
    chemical_state="reference",
    box_basis="preserve",
):
    """
    Converting from molsysmt.MolSys to openmm.Topology.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    chemical_state : str or int, default='reference'
        Chemical state that supplies the stored bonds and formal charges. Use an
        explicit index or 'structure' when all selected structures resolve to one state.
    box_basis : {'preserve', 'reduce'}, default='preserve'
        'reduce' uses integer shears for a single already aligned periodic box.
        The lattice and Cartesian axes are preserved.

    Returns
    -------
    openmm.Topology
        Resulting object in openmm.Topology form.

    Raises
    ------
    ArgumentError
        If any selected atom lacks a declared group for the OpenMM topology.

    .. versionadded:: 1.0.0
    """

    from molsysmt.form.openmm_Topology._from_native import export_native

    from . import get_box_from_system

    box = (
        None
        if item.structures is None
        else get_box_from_system(
            item, structure_indices=structure_indices, skip_digestion=True
        )
    )
    state_index = _openmm_chemical_state_index(item, chemical_state, structure_indices)
    topology = export_native(
        item.topology,
        atom_indices=atom_indices,
        chemical_states=item.chemical_states,
        chemical_state_index=state_index,
        box=box,
        box_basis=box_basis,
        skip_digestion=True,
    )
    topology._molsysmt_chemical_state_index = state_index
    return topology
