"""Match the expanded ParmEd inventory against retained GROMACS templates."""

from collections import defaultdict


def _group_signature(group):
    return group.name, tuple((a.name, a.type) for a in group.atoms)


def _neighbors(structure):
    # Compare complete neighbor lists so a cross-boundary bond cannot be
    # mistaken for two independent copies. Offsets are local to each atom.
    rows = [[] for _ in structure.atoms]
    for bond in structure.bonds:
        a, b = bond.atom1.idx, bond.atom2.idx
        rows[a].append(b - a)
        rows[b].append(a - b)
    return [tuple(sorted(row)) for row in rows]


def match_occurrences(item):
    """Return ordered (template name, group count) pairs only for a unique match.

    ParmEd stores a template dictionary and expands the molecule list but
    discards its ordered counts. Never assume dictionary order, a single
    molecule per chain, or a single connected component per template.
    """
    if not getattr(item, "molecules", None):
        return None
    patterns = defaultdict(list)
    for name, (template, _) in item.molecules.items():
        groups = [_group_signature(group) for group in template.residues]
        if groups:
            patterns[groups[0]].append((name, groups, _neighbors(template)))
    groups = [_group_signature(group) for group in item.residues]
    neighbors = _neighbors(item)
    result = []
    g = a = 0
    while g < len(groups):
        matches = [
            (name, len(block), len(edges))
            for name, block, edges in patterns.get(groups[g], ())
            if groups[g : g + len(block)] == block
            and neighbors[a : a + len(edges)] == edges
        ]
        if len(matches) != 1:
            return None
        name, n_groups, n_atoms = matches[0]
        result.append((name, n_groups))
        g += n_groups
        a += n_atoms
    return result if result and a == len(neighbors) else None
