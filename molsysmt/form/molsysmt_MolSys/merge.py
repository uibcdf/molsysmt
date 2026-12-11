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
    *,
    return_report=False,
):
    """
    Merging multiple items into a single item of form molsysmt.MolSys.


    Parameters
    ----------
    items : object
        Native molecular systems in occurrence order.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    keep_ids : object, default=True
        Preserve source IDs or regenerate them on the merged inventory.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    return_report : bool, default=False
        Return a mapping for each occurrence of a native input with topology.

    Returns
    -------
    molsysmt.MolSys or dict
        Combined system with a chemical domain only when its inputs supply
        chemical states. The topology domain also remains absent when every
        input lacks it. With a report, return molecular_system and report.


    .. versionadded:: 1.0.0
    """

    from molsysmt.native import MolSys

    from ..molsysmt_MolecularMechanics.merge import (
        merge as merge_molsysmt_MolecularMechanics,
    )
    from ..molsysmt_Structures.merge import merge as merge_molsysmt_Structures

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
    from molsysmt.basic._index_validation import validate_structure_indices

    structure_indices = [
        validate_structure_indices(
            item,
            indices,
            caller,
            count_getter=lambda _, source=item: source.structures.n_structures,
        )
        for item, indices in zip(items, structure_indices, strict=True)
    ]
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
    topology = None
    states = None
    occurrences = []
    if all(current is not None for current in topologies):
        from molsysmt.native import Topology
        from molsysmt.native._chemical_merge import union

        from ._merge_report import occurrence

        topology = Topology(skip_digestion=True)
        for position, (source, current, selected) in enumerate(
            zip(topologies, chemistries, atom_indices, strict=True)
        ):
            # The structural and chemical domains both retain requested atom order.
            projected, groups, chains, molecules = source._project_inventory(
                selected, ordered=True
            )
            if return_report:
                starts = {
                    kind: len(getattr(topology, kind + "s"))
                    for kind in ("atom", "group", "chain", "molecule")
                }
            topology.add(projected, keep_ids=keep_ids, skip_digestion=True)
            if return_report:
                occurrences.append(
                    occurrence(
                        position,
                        items[position],
                        topology,
                        starts,
                        selected,
                        groups,
                        chains,
                        molecules,
                        structure_indices[position],
                    )
                )
            if has_chemistry:
                if states is None:
                    states = (
                        current.copy()
                        if is_all(selected)
                        else current._extract_atoms(selected)
                    )
                else:
                    states = union(states, current, selected, topology, keep_ids)
    elif has_chemistry or any(current is not None for current in topologies):
        raise StructuralInconsistencyError(
            reason=(
                "Molecular merge requires a topology from each source when a "
                "topology or chemical domain is present. For a geometry-only "
                "result, use to_form='molsysmt.Structures'."
            ),
            caller=caller,
        )
    elif return_report:
        raise NotImplementedError("Occurrence maps require a topology on every input.")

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

    if return_report:
        return {
            "molecular_system": output,
            "report": {
                "schema": "molsysmt.merge@1",
                "keep_ids": bool(keep_ids),
                "id_policy": "preserved" if keep_ids else "reassigned",
                "occurrences": occurrences,
            },
        }
    return output
