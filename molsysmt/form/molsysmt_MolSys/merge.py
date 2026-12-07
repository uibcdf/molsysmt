from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError
from molsysmt._private.variables import is_all


@arg_digest(form="molsysmt.MolSys")
def merge(
    items,
    atom_indices="all",
    structure_indices="all",
    keep_ids=True,
    skip_digestion=False,
):
    """
    Merging multiple items into a single item of form molsysmt.MolSys.


    Parameters
    ----------
    items : object
        Argument items.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    keep_ids : object, default=True
        Argument keep_ids.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysmt.MolSys
        Combined system with a chemical domain only when its inputs supply
        chemical states. The topology domain also remains absent when every
        input lacks it.


    .. versionadded:: 1.0.0
    """

    from molsysmt.native import MolSys

    from ..molsysmt_MolecularMechanics.merge import (
        merge as merge_molsysmt_MolecularMechanics,
    )
    from ..molsysmt_Structures.merge import merge as merge_molsysmt_Structures
    from ..molsysmt_Topology.merge import merge as merge_molsysmt_Topology

    n_items = len(items)

    if is_all(atom_indices):
        atom_indices = ["all" for ii in range(n_items)]

    if is_all(structure_indices):
        structure_indices = ["all" for ii in range(n_items)]

    if len(atom_indices) != n_items:
        raise ArgumentError(
            "atom_indices",
            value=atom_indices,
            caller="molsysmt.form.molsysmt_MolSys.merge.py",
        )

    if len(structure_indices) != n_items:
        raise ArgumentError(
            "structure_indices",
            value=structure_indices,
            caller="molsysmt.form.molsysmt_MolSys.merge.py",
        )

    caller = "molsysmt.form.molsysmt_MolSys.merge"
    if any(item.interactions for item in items):
        raise ValueError(
            "Merging source analyses requires an explicit analysis-merge policy."
        )

    chemistries = [item.chemical_states for item in items]
    has_chemistry = any(current is not None for current in chemistries)
    if has_chemistry and any(
        current is None or current.n_chemical_states != 1 for current in chemistries
    ):
        raise StructuralInconsistencyError(
            reason=(
                "Molecular merge requires one state per source when a chemical "
                "domain is present. For a geometry-only result, use "
                "to_form='molsysmt.Structures'."
            ),
            caller=caller,
        )

    topologies = [item.topology for item in items]
    if all(topology is not None for topology in topologies):
        topology = merge_molsysmt_Topology(
            topologies,
            atom_indices=atom_indices,
            keep_ids=keep_ids,
            skip_digestion=True,
        )
    elif has_chemistry or any(topology is not None for topology in topologies):
        raise StructuralInconsistencyError(
            reason=(
                "Molecular merge requires a topology from each source when a "
                "topology or chemical domain is present. For a geometry-only "
                "result, use to_form='molsysmt.Structures'."
            ),
            caller=caller,
        )
    else:
        topology = None

    states = None
    if has_chemistry:
        from molsysmt.native._chemical_merge import union

        offset_topology = None
        for source_topology, current, selected in zip(
            topologies, chemistries, atom_indices
        ):
            projected = source_topology.extract(
                atom_indices=selected, copy_if_all=True, skip_digestion=True
            )
            if states is None:
                states = (
                    current.copy()
                    if is_all(selected)
                    else current._extract_atoms(selected)
                )
                offset_topology = projected
            else:
                offset_topology.add(projected, keep_ids=keep_ids, skip_digestion=True)
                states = union(states, current, selected, offset_topology, keep_ids)
    structures = merge_molsysmt_Structures(
        [ii.structures for ii in items],
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        skip_digestion=True,
    )
    output = MolSys._from_partial_domains(
        topology=topology,
        chemical_states=states,
        structures=structures,
    )
    output.molecular_mechanics = merge_molsysmt_MolecularMechanics(
        [ii.molecular_mechanics for ii in items],
        atom_indices=atom_indices,
        skip_digestion=True,
    )

    return output
