"""Interpret ParmEd charge assignments and short-range exclusions."""

from itertools import combinations


class UnsupportedParameterTerm(ValueError):
    """Identify a rejected term family without recording raw provider data."""

    def __init__(self, family, message, **facts):
        super().__init__(message)
        self.family = family
        self.facts = facts


def short_range_pairs(n_atoms, bonds):
    """Return unique unordered 1–2 and 1–3 pairs for the default nrexcl=3 graph."""
    neighbors = [set() for _ in range(n_atoms)]
    pairs = set()
    for a, b in bonds:
        neighbors[a].add(b)
        neighbors[b].add(a)
        pairs.add(tuple(sorted((a, b))))
    for group in neighbors:
        pairs.update(combinations(sorted(group), 2))
    return pairs


def assigned_partial_charges(item):
    """Return known charges and None for atoms with no charge assignment.

    ParmEd's public ``charge`` property supplies 0.0 for unassigned atoms.
    ``_charge`` is the provider's stored atom assignment; an assigned AtomType
    can supply the charge when that field is absent. No chemistry is perceived.
    """
    return [assigned_partial_charge(atom) for atom in item.atoms]


def assigned_partial_charge(atom):
    """Distinguish an assigned zero from ParmEd's fallback for missing data."""
    value = getattr(atom, "_charge", None)
    if value is None:
        value = getattr(getattr(atom, "atom_type", None), "charge", None)
    return None if value is None else float(atom.charge)
