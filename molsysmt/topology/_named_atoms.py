"""Address atoms by name within stable topology groups."""

import pandas as pd


def named_atoms(topology):
    """Return name indices for each group, retaining ambiguous names."""
    tables = [{} for _ in range(topology.n_groups)]
    for index, (group, name) in enumerate(
        topology.atoms[["group_index", "atom_name"]].itertuples(index=False, name=None)
    ):
        if pd.notna(group) and pd.notna(name):
            tables[group].setdefault(name, []).append(index)
    return tables
