from molsysmt._private.argdigest import arg_digest


@arg_digest(form="mmcif.PdbxContainers.DataContainer")
def to_openmm_Topology(
    item,
    atom_indices="all",
    structure_indices="all",
    skip_digestion=False,
    *,
    get_missing_bonds=True,
):
    """
    Converting from mmcif.PdbxContainers.DataContainer to openmm.Topology.


    Parameters
    ----------
    item : mmcif.PdbxContainers.DataContainer
        Parsed categories for one deposited entry.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    get_missing_bonds : bool, default=True
        Apply the native CIF reader's missing bond policy. False keeps only
        mapped declarations.

    Returns
    -------
    openmm.Topology
        Inventory, bonds and formal charges from the common chemical state of
        the selected models, with the single crystallographic cell if present.

    Raises
    ------
    StructuralInconsistencyError
        If the selected models have incompatible inventories or chemical states.


    .. versionadded:: 1.0.0
    """

    from molsysmt.form.molsysmt_MolSys.to_openmm_Topology import (
        to_openmm_Topology as export_topology,
    )

    from ._model_axis import project_ensemble

    native = project_ensemble(
        item,
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        get_missing_bonds=get_missing_bonds,
    )
    # The container has one _cell shared by all models. Resolve the state
    # across the complete selection before reading a single copy of the box.
    state = native._resolve_structure_chemical_state_index()
    return export_topology(
        native, structure_indices=[0], chemical_state=state, skip_digestion=True
    )
