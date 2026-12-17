"""Read only the group and chain labels declared by an OpenFF molecule."""


def _label(metadata, key):
    value = metadata.get(key)
    return None if value is None or not str(value).strip() else str(value)


def atom_parents(atom):
    metadata = atom.metadata
    return (
        _label(metadata, "chain_id"),
        _label(metadata, "residue_number"),
        _label(metadata, "residue_name"),
        _label(metadata, "insertion_code"),
    )


def assign_hierarchy(topology, atoms):
    """Keep contiguous runs within one molecule, including insertion boundaries."""
    import pandas as pd

    from molsysmt._private.name_resolution import classify_group_name

    chains, groups = [], []
    chain_indices, group_indices = [], []
    previous = (None,) * 4
    for atom in atoms:
        key = atom_parents(atom)
        chain, number, name, _ = key
        if chain is not None and chain != previous[0]:
            chains.append(chain)
        chain_indices.append(None if chain is None else len(chains) - 1)
        if name is None or number is None:
            group_indices.append(None)
        else:
            if key != previous:
                groups.append((number, name))
            group_indices.append(len(groups) - 1)
        previous = key

    if chains:
        topology.reset_chains(n_chains=len(chains))
        topology.chains["chain_id"] = chains
        topology.chains["chain_name"] = chains
        topology.atoms["chain_index"] = pd.array(chain_indices, dtype="Int64")
    if groups:
        topology.reset_groups(n_groups=len(groups))
        topology.groups["group_id"] = [number for number, _ in groups]
        topology.groups["group_name"] = [name for _, name in groups]
        topology.groups["group_type"] = [
            classify_group_name(name) for _, name in groups
        ]
        topology.atoms["group_index"] = pd.array(group_indices, dtype="Int64")


def record_hierarchy(topology):
    """Record the selected inventory once, after combining source molecules."""
    from molsysmt._recorda import captures_outputs, record_conversion_result

    if captures_outputs():
        record_conversion_result(
            "openff_hierarchy",
            source="atom.metadata",
            n_groups=topology.n_groups,
            n_chains=topology.n_chains,
            n_molecules=topology.n_molecules,
            n_atoms_without_group=int(topology.atoms["group_index"].isna().sum()),
            n_atoms_without_chain=int(topology.atoms["chain_index"].isna().sum()),
        )
