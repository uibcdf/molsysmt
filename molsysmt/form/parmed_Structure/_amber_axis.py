"""Match a complete AMBER inventory to one native chemical state."""

from collections import Counter

import numpy as np
import pandas as pd

_CALLER = "molsysmt.third_party.parmed.get_particle_parameters"


def _provider_groups(parm):
    """Verify the ordered labels and group boundaries used for particle identity."""
    data = parm.parm_data
    groups = []
    starts = []
    for index, residue in enumerate(parm.residues):
        if (
            residue.idx != index
            or not residue.atoms
            or not isinstance(residue.name, str)
            or not residue.name.strip()
        ):
            raise ValueError("Invalid AMBER group inventory.")
        starts.append(len(groups) + 1)
        for atom in residue.atoms:
            if (
                atom.residue is not residue
                or atom.idx != len(groups)
                or atom.idx >= len(parm.atoms)
                or parm.atoms[atom.idx] is not atom
            ):
                raise ValueError("Inconsistent AMBER group membership.")
            groups.append(index)
    # Without ATOMIC_NUMBER ParmEd may have assigned elements from masses.
    if (
        len(groups) != len(parm.atoms)
        or len(starts) != parm.ptr("NRES")
        or starts != data.get("RESIDUE_POINTER")
        or [r.name for r in parm.residues] != data.get("RESIDUE_LABEL")
        or [a.name for a in parm.atoms] != data.get("ATOM_NAME")
        or [a.atomic_number for a in parm.atoms] != data.get("ATOMIC_NUMBER")
        or [a.nb_idx for a in parm.atoms] != data.get("ATOM_TYPE_INDEX")
        or [a.type for a in parm.atoms] != data.get("AMBER_ATOM_TYPE")
    ):
        raise ValueError(
            "The AMBER inventory requires matching stored labels, group boundaries and atomic numbers."
        )
    return groups


def _match_caps(parm, names, atoms, groups, bonds):
    """Apply only declared cap layouts to a private copy of the provider names."""
    from collections import defaultdict

    from molsysmt._private.terminal_cap_templates import matching_cap_names

    targets = {r.idx: [] for r in parm.residues if r.name in {"ACE", "NME"}}
    for group, label in zip(atoms.group_index, atoms.atom_name, strict=True):
        if group in targets:
            targets[group].append(label)
    edges = defaultdict(set)
    for i, j in bonds:
        if groups[i] == groups[j] and groups[i] in targets:
            edges[groups[i]].add(frozenset((names[i], names[j])))
    cache = {}
    for group, labels in targets.items():
        residue = parm.residues[group]
        first = residue.atoms[0].idx
        window = slice(first, first + len(residue.atoms))
        if set(names[window]) != set(labels):
            names[window] = matching_cap_names(
                residue.name, names[window], labels, edges[group], cache, _CALLER
            )


def reference_axis(parm, source, chemical_state, bonds, *, match_terminal_caps):
    """Match exact names within each ordered group, then compare mapped edges."""
    from parmed.periodic_table import Element

    from molsysmt.native import MolSys
    from molsysmt.topology.get_atom_name_correspondence import (
        _match_named_axes,
        _named_axis,
    )

    from ._chemical_state import _engine_omission

    if (
        not isinstance(source, MolSys)
        or source.topology is None
        or source.chemical_states is None
    ):
        raise ValueError("Supply a MolSys with a topology and a chemical state.")
    topology = source.topology
    states = source.chemical_states
    size = len(parm.atoms)
    if topology.n_atoms != size or states.n_atoms != size:
        raise ValueError("A complete one-to-one AMBER atom inventory is required.")
    state = states._states[chemical_state]
    groups = _provider_groups(parm)
    if any(a.atomic_number >= len(Element) for a in parm.atoms):
        raise ValueError("An AMBER atomic number is outside the element table.")
    if (
        topology.groups.group_name.isna().any()
        or topology.groups.group_name.tolist() != [r.name for r in parm.residues]
    ):
        raise ValueError("AMBER and native group names must agree in group order.")
    atoms = topology.atoms
    if atoms.group_index.isna().any():
        raise ValueError("Every native atom requires a group.")
    if atoms.isotope.notna().any() or atoms.atom_type.isin(["D", "T"]).any():
        raise ValueError("AMBER masses do not verify a declared isotope.")
    axis = np.arange(size)
    native = _named_axis(
        axis, atoms.atom_name, atoms.atom_type, _CALLER, groups=atoms.group_index
    )
    names = [a.name for a in parm.atoms]
    if match_terminal_caps:
        _match_caps(parm, names, atoms, groups, bonds)
    amber = _named_axis(
        axis,
        names,
        [Element[a.atomic_number] for a in parm.atoms],
        _CALLER,
        groups=groups,
    )
    forward = _match_named_axes(native, amber, _CALLER)[:, 1]

    # AMBER provides endpoints, not reliable chemical bond orders. Accept
    # untyped stored edges but never equate a dative edge with a covalent bond.
    edges = state.bonds
    if any(_engine_omission(b) for b in parm.bonds) or (
        "bond_type" in edges and edges.bond_type.eq("dative").any()
    ):
        raise ValueError("The AMBER profile supports covalent bonds only.")
    endpoints = edges[["atom1_index", "atom2_index"]].to_numpy(dtype=np.int64)
    if (
        np.any(endpoints < 0)
        or np.any(endpoints >= size)
        or Counter(map(tuple, np.sort(forward[endpoints], axis=1)))
        != Counter(tuple(sorted(pair)) for pair in bonds)
    ):
        raise ValueError(
            "Mapped AMBER bonds disagree with the selected chemical state."
        )
    checked_charges = 0
    charges = state.atom_attributes.get("formal_charge")
    if charges is not None:
        for charge, particle in zip(charges, forward, strict=True):
            declared = parm.atoms[particle].formal_charge
            if declared is not None and pd.notna(charge):
                if charge != declared:
                    raise ValueError(
                        "Conflicting formal charge assignments on mapped atoms."
                    )
                checked_charges += 1
    translations = [
        dict(
            atom_index=i,
            particle_index=int(p),
            group_index=groups[p],
            amber_name=parm.atoms[p].name,
            native_name=names[p],
        )
        for i, p in enumerate(forward)
        if names[p] != parm.atoms[p].name
    ]
    return forward, translations, checked_charges
