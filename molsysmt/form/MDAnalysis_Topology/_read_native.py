import numpy as np
import pandas as pd

from molsysmt._private.name_resolution import (
    classify_group_name as get_group_type_from_group_name,
)


def _chain_inventory(item):
    """Keep separate segment occurrences even when their chain labels coincide."""
    segments = item.tt.atoms2segments(np.arange(item.n_atoms))
    names = (
        list(item.segids.values)
        if hasattr(item, "segids")
        else [str(i) for i in range(item.n_segments)]
    )
    if not hasattr(item, "chainIDs"):
        return segments, names, names

    keys = {}
    indices = np.empty(item.n_atoms, dtype=np.int64)
    for i, (segment, label) in enumerate(
        zip(segments, item.chainIDs.values, strict=True)
    ):
        if pd.isna(label) or not str(label).strip():
            label = names[segment]
        indices[i] = keys.setdefault((segment, label), len(keys))
    return (
        indices,
        [label for _, label in keys],
        [names[segment] for segment, _ in keys],
    )


def _atom_elements(item):
    """Prefer chemical symbols when the provider supplies a separate type table."""
    types = item.types.values if hasattr(item, "types") else [""] * item.n_atoms
    if not hasattr(item, "elements"):
        return list(types)
    return [
        symbol if pd.notna(symbol) and str(symbol).strip() else fallback
        for symbol, fallback in zip(item.elements.values, types, strict=True)
    ]


def read_native(item, atom_indices="all", skip_digestion=False):
    """
    Reading the MDAnalysis inventory and available chemical evidence.


    Parameters
    ----------
    item : molecular system
        MDAnalysis topology without trajectory data.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysmt.MolSys
        Inventory and any retained bond table or formal charge assignments.
        Without either source of evidence the chemical domain is absent.


    .. versionadded:: 1.0.0
    """

    from molsysmt._private.variables import is_all
    from molsysmt.native import MolSys, Topology

    n_atoms = item.n_atoms
    n_groups = item.n_residues
    chain_indices, chain_ids, chain_names = _chain_inventory(item)
    n_chains = len(chain_ids)

    charges = getattr(item, "formalcharges", None)
    has_charges = charges is not None and np.any(pd.notna(charges.values))
    has_bonds = hasattr(item, "bonds")
    # An explicitly empty table describes a graph with zero retained edges.
    # A missing table provides no evidence for isolated atoms.
    if has_bonds or has_charges:
        native = MolSys(n_atoms=n_atoms, n_groups=n_groups, n_chains=n_chains)
    else:
        native = MolSys._from_partial_domains(
            topology=Topology(n_atoms=n_atoms, n_groups=n_groups, n_chains=n_chains)
        )

    tmp_item = native.topology

    # Atoms
    atom_name = (
        list(item.names.values)
        if hasattr(item, "names")
        else [str(i) for i in range(n_atoms)]
    )
    atom_id = (
        list(item.ids.values.astype(str))
        if hasattr(item, "ids")
        else [str(i) for i in range(n_atoms)]
    )
    atom_type = _atom_elements(item)
    group_index_of_atoms = list(item.tt.atoms2residues(np.arange(n_atoms)))

    tmp_item.atoms["atom_id"] = atom_id
    tmp_item.atoms["atom_name"] = atom_name
    tmp_item.atoms["atom_type"] = atom_type
    tmp_item.atoms["group_index"] = group_index_of_atoms

    # Groups
    group_name = (
        list(item.resnames.values)
        if hasattr(item, "resnames")
        else ["" for _ in range(n_groups)]
    )
    group_id = (
        list(item.resids.values.astype(str))
        if hasattr(item, "resids")
        else [str(i) for i in range(n_groups)]
    )
    group_type = [get_group_type_from_group_name(name) for name in group_name]

    tmp_item.groups["group_id"] = group_id
    tmp_item.groups["group_name"] = group_name
    tmp_item.groups["group_type"] = group_type
    tmp_item.atoms["chain_index"] = chain_indices
    tmp_item.chains["chain_id"] = chain_ids
    tmp_item.chains["chain_name"] = chain_names

    if has_bonds:
        from ._chemical_state import bond_table_from_topology

        bond_table = bond_table_from_topology(item)
        native.chemical_states._set_chemical_state_bonds(bond_table)
        native.chemical_states._states[0].connectivity_completeness = "partial"

    if has_charges:
        native.chemical_states._set_chemical_state_atom_attribute(
            "formal_charge", pd.array(charges.values, dtype="Int16")
        )

    # Rebuild remaining hierarchy
    if has_bonds:
        native.rebuild_components()
    native.rebuild_molecules()
    tmp_item.rebuild_entities()

    if not is_all(atom_indices):
        native = native.extract(atom_indices=atom_indices, skip_digestion=True)

    from molsysmt._recorda import captures_outputs, record_conversion_result

    if captures_outputs():
        from ._chemical_state import count_opaque_bond_types

        retained = None if is_all(atom_indices) else set(atom_indices)
        record_conversion_result(
            "mdanalysis_labels",
            chain_source="chainIDs" if hasattr(item, "chainIDs") else "segids",
            segment_labels=hasattr(item, "segids"),
            element_source="elements" if hasattr(item, "elements") else "types",
            n_chains=native.topology.n_chains,
        )
        count = count_opaque_bond_types(item, retained)
        if count:
            record_conversion_result(
                "mdanalysis_chemistry", n_omitted_bond_source_types=count
            )

    return native
