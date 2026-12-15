"""Independent projections of the two archived single-state protein controls."""

from contextlib import nullcontext

import h5py


def stored_rows(source):
    """Read endpoints and parent positions directly, including unbonded atoms."""
    stream = (
        nullcontext(source.file) if hasattr(source, "file") else h5py.File(source, "r")
    )
    with stream as data:
        if "chemical_states" in data:
            membership = data["topology/atoms/group_index"]
            assert not membership["null_mask"][:].any()
            groups = membership["values"][:]
            n_groups = len(data["topology/groups/group_id/values"])
            bonds = data["chemical_states/0/bonds"]
        else:
            groups = data["topology/atoms/group_index"][:]
            n_groups = len(data["topology/groups/group_id"])
            bonds = data["topology/bonds"]
        pairs = list(
            zip(
                bonds["atom1_index"][:].tolist(),
                bonds["atom2_index"][:].tolist(),
                strict=True,
            )
        )
    neighbors = [[] for _ in groups]
    internal = [[] for _ in range(n_groups)]
    for a, b in pairs:
        neighbors[a].append(b)
        neighbors[b].append(a)
        if groups[a] == groups[b]:
            internal[groups[a]].append([a, b])
    return neighbors, internal
