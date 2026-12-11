"""Match complete groups to existing rotamer templates on the source atom axis."""

from heapq import heappop, heappush

import numpy as np

from . import _side_chain_rotamers as library


def target(system, graph, group, xyz):
    atoms = system.topology.atoms
    name = str(system.topology.groups.iloc[group].group_name)
    geometry = library._geometry(name)
    if geometry is None or not geometry.rotations:
        return None, "unsupported_chemistry"
    members = atoms.index[atoms.group_index == group].tolist()
    heavy = {}
    hydrogens = {}
    for i in members:
        atom = atoms.iloc[i]
        label = str(atom.atom_name)
        links = set(graph[i])
        if str(atom.atom_type) == "H":
            if len(links) != 1 or not links.issubset(members):
                return None, "unsupported_hydrogen_connectivity"
            hydrogens[i] = next(iter(links))
            continue
        if label in heavy or label[:1] != str(atom.atom_type):
            return None, "unsupported_chemistry"
        heavy[label] = i
        if label not in ("C", "N") and links.difference(members):
            if label == "SG" and any(
                str(atoms.iloc[j].atom_name) == "SG" for j in links.difference(members)
            ):
                return None, "disulfide"
            return None, "cross_link"
    if not set(geometry.indices).issubset(heavy):
        return None, "incomplete_side_chain"
    if set(heavy).difference(geometry.indices, {"OXT"}) or not set(
        hydrogens.values()
    ).issubset(heavy.values()):
        return None, "unsupported_chemistry"
    positions = [heavy[atom] for atom in geometry.indices]
    expected = {frozenset((positions[i], positions[j])) for i, j in geometry.bonds}
    if "OXT" in heavy:
        expected.add(frozenset((heavy["C"], heavy["OXT"])))
    if expected != {frozenset(edge) for edge in graph.subgraph(heavy.values()).edges}:
        return None, "connectivity_mismatch"
    if not library._preserves_chirality(xyz[positions], geometry):
        return None, "invalid_chirality"
    rotations = []
    for quartet, distal in geometry.rotations:
        moving = {positions[i] for i in distal}
        moving.add(positions[quartet[2]])
        attached = [
            len(positions) + i
            for i, parent in enumerate(hydrogens.values())
            if parent in moving
        ]
        rotations.append((quartet, np.array([*distal, *attached], dtype=int)))
    rows = library._library()[0]["residues"][name]["rotamers"]
    return (group, name, np.array([*positions, *hydrogens]), rotations, rows), None


def combinations(targets):
    """Traverse the finite rank lattice, including single and coupled alternatives."""
    start = (0,) * len(targets)
    queue = [(0, start)]
    seen = {start}
    while queue:
        rank, indices = heappop(queue)
        if rank:
            active = [
                (target, target[-1][i - 1])
                for target, i in zip(targets, indices, strict=True)
                if i
            ]
            yield zip(*active, strict=True)
        for k, site in enumerate(targets):
            if indices[k] < len(site[-1]):
                child = (*indices[:k], indices[k] + 1, *indices[k + 1 :])
                if child not in seen:
                    heappush(queue, (rank + 1, child))
                    seen.add(child)


def mobile_atoms(targets):
    """Collect the distal atoms of each active site's first chi rotation."""
    mobile = set()
    for _, _, positions, rotations, _ in targets:
        mobile.update(positions[rotations[0][1]].tolist())
    return mobile


def check_pose(initial, pose, targets, graph):
    if pose is None or not np.isfinite(pose).all():
        return "degenerate_torsion"
    mobile = mobile_atoms(targets)
    changed = np.flatnonzero(np.any(initial != pose, axis=1))
    if not set(changed).issubset(mobile):
        return "fixed_atom_moved"
    if not len(changed) or np.max(np.abs(initial[changed] - pose[changed])) < 1e-12:
        return "unchanged"
    for _, name, positions, _, _ in targets:
        geometry = library._geometry(name)
        if not library._preserves_chirality(pose[positions], geometry):
            return "invalid_chirality"
    for i, j in graph.edges(mobile):
        if (
            abs(
                np.linalg.norm(initial[i] - initial[j])
                - np.linalg.norm(pose[i] - pose[j])
            )
            > 1e-9
        ):
            return "bond_length_changed"
    return None
