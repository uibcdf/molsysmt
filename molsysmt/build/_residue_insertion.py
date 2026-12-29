"""Staging residue insertion on native molecular domains."""

from collections import defaultdict

import numpy as np
import pandas as pd

from molsysmt import pyunitwizard as puw
from molsysmt._private.reconstruction import expansion
from molsysmt._private.smonitor import StructuralInconsistencyError
from molsysmt.native._chemical_state import (
    _concatenate_bond_tables,
    _remap_bond_atom_indices,
)

from ._native_placers import (
    _assemble_expanded_molsys,
    _check_mechanics_expansion,
    carry_structures_through_atom_change,
)
from ._peptide_junctions import group_atom, named_atoms
from ._residue_insertion_plan import CALLER


def _endpoint_changes(source, plans, bonds):
    atoms = named_atoms(source.topology)
    types = source.topology.atoms["atom_type"].astype("string").fillna("").str.upper()
    groups = source.topology.atoms["group_index"]
    neighbors = defaultdict(set)
    for left, right in bonds[["atom1_index", "atom2_index"]].itertuples(
        index=False, name=None
    ):
        neighbors[left].add(right)
        neighbors[right].add(left)

    removed = set()
    replaced = set()
    changed = set()
    uncertain_orders = set()
    for plan in plans:
        left, right = plan.previous, plan.next
        carbon = None if left is None else group_atom(atoms, left, "C", CALLER)
        nitrogen = None if right is None else group_atom(atoms, right, "N", CALLER)
        if carbon is not None and nitrogen in neighbors[carbon]:
            replaced.add(tuple(sorted((carbon, nitrogen))))
        for atom, partner, group in (
            (carbon, nitrogen, left),
            (nitrogen, carbon, right),
        ):
            if atom is None:
                continue
            if any(
                index != partner
                and (pd.isna(groups.iat[index]) or groups.iat[index] != group)
                for index in neighbors[atom]
            ):
                raise StructuralInconsistencyError(
                    reason="A peptide junction endpoint already has a different inter-group bond.",
                    caller=CALLER,
                )
            changed.add(atom)
        if left is not None:
            if "OXT" in atoms[left]:
                terminal = group_atom(atoms, left, "OXT", CALLER)
                if any(
                    index != carbon and types.iat[index] != "H"
                    for index in neighbors[terminal]
                ):
                    raise StructuralInconsistencyError(
                        reason="The old OXT has an unexpected covalent attachment.",
                        caller=CALLER,
                    )
                removed.add(terminal)
                removed.update(
                    index for index in neighbors[terminal] if types.iat[index] == "H"
                )
            oxygen = group_atom(atoms, left, "O", CALLER)
            changed.add(oxygen)
            oxygen_hydrogens = {i for i in neighbors[oxygen] if types.iat[i] == "H"}
            removed.update(oxygen_hydrogens)
            if "OXT" in atoms[left] or oxygen_hydrogens:
                uncertain_orders.add(tuple(sorted((carbon, oxygen))))
        if right is not None:
            hydrogens = sorted(
                (index for index in neighbors[nitrogen] if types.iat[index] == "H"),
                key=lambda index: (
                    source.topology.atoms["atom_name"].iat[index] != "H",
                    index,
                ),
            )
            retain = (
                0 if source.topology.groups["group_name"].iat[right] == "PRO" else 1
            )
            removed.update(hydrogens[retain:])
    return removed, replaced, changed, uncertain_orders


def _group_layout(topology, plans):
    rows = []
    at_slot = defaultdict(list)
    # Refer to appended rows while planning, then publish a single ordered table.
    for plan in plans:
        groups = list(
            range(
                topology.n_groups + len(rows),
                topology.n_groups + len(rows) + len(plan.residues),
            )
        )
        for residue in plan.residues:
            rows.append(
                dict(
                    group_id=residue.label,
                    group_name=residue.name,
                    group_type="amino acid",
                    molecule_index=plan.molecule,
                )
            )
        at_slot[plan.slot].extend(groups)
    order = []
    for group in range(topology.n_groups):
        order.extend(at_slot[group])
        order.append(group)
    order.extend(at_slot[topology.n_groups])
    groups = pd.concat([topology.groups, pd.DataFrame(rows)], ignore_index=True)
    groups = groups.iloc[order].reset_index(drop=True)
    groups["group_id"] = groups["group_id"].astype("string")
    groups["molecule_index"] = groups["molecule_index"].astype("Int64")
    return groups, np.argsort(order), np.asarray(order, dtype=np.int64)


def _atom_layout(source, plans, removed, group_map):
    from molsysmt.element.atom import get_atom_type_from_atom_name

    topology = source.topology
    rows, positions = [], []
    used_ids = set(topology.atoms["atom_id"].dropna().astype(str))
    next_id = topology.n_atoms
    drafts = {}
    added = topology.n_groups
    for plan in plans:
        drafts[(plan.chain, plan.position)] = []
        for residue in plan.residues:
            drafts[(plan.chain, plan.position)].append(int(group_map[added]))
            for name, coords in residue.coordinates.items():
                while str(next_id) in used_ids:
                    next_id += 1
                rows.append(
                    dict(
                        atom_id=str(next_id),
                        atom_name=name,
                        atom_type=get_atom_type_from_atom_name(name),
                        chain_index=plan.chain,
                        group_index=added,
                    )
                )
                used_ids.add(str(next_id))
                next_id += 1
                positions.append(coords)
            added += 1
    retained = np.flatnonzero(~np.isin(np.arange(topology.n_atoms), list(removed)))
    atoms = pd.concat(
        [topology.atoms.iloc[retained], pd.DataFrame(rows)], ignore_index=True
    )
    atoms["group_index"] = (
        atoms["group_index"].map(dict(enumerate(group_map))).astype("Int64")
    )
    atoms["chain_index"] = atoms["chain_index"].astype("Int64")
    atoms["atom_id"] = atoms["atom_id"].astype("string")
    order = np.argsort(
        atoms["group_index"].to_numpy(dtype=np.int64, na_value=len(group_map)),
        kind="stable",
    )
    origin = np.concatenate((retained, np.full(len(rows), -1, dtype=np.int64)))[order]
    observed = puw.get_value(source.structures.coordinates, to_unit="nm")[0, retained]
    coordinates = np.concatenate((observed, positions), axis=0)[order][None, ...]
    return atoms.iloc[order].reset_index(drop=True), coordinates, origin, drafts


def _set_hierarchy(topology, source, group_map, group_order, drafts):
    from molsysmt.native._group_naming import project

    n_source = source.n_groups
    topology._group_naming_codes = project(
        source, np.where(group_order < n_source, group_order, -1)
    )
    chains = []
    for chain, members in enumerate(source.chain_groups):
        result = []
        for position, group in enumerate(members):
            result.extend(drafts.get((chain, position), ()))
            result.append(int(group_map[group]))
        result.extend(drafts.get((chain, len(members)), ()))
        chains.append(result)
    topology.set_chain_groups(chains, skip_digestion=True)


def _new_bonds(topology, plans, group_map, drafts):
    tables = named_atoms(topology)
    bonds, group_pairs, records = [], [], []

    def bond(left_group, left_name, right_group, right_name, order):
        bonds.append(
            dict(
                atom1_index=group_atom(tables, left_group, left_name, CALLER),
                atom2_index=group_atom(tables, right_group, right_name, CALLER),
                bond_type="covalent",
                bond_order=order,
                evidence="inferred",
            )
        )

    for plan in plans:
        added = drafts[(plan.chain, plan.position)]
        all_groups = [] if plan.previous is None else [int(group_map[plan.previous])]
        all_groups.extend(added)
        if plan.next is not None:
            all_groups.append(int(group_map[plan.next]))
        for left, right in zip(all_groups, all_groups[1:]):
            group_pairs.append((left, right))
            bond(left, "C", right, "N", 1)
        for group, residue in zip(added, plan.residues, strict=True):
            for (first, second), order in residue.bonds:
                bond(group, first, group, second, order)
        records.append(
            {
                "source_chain_index": plan.chain,
                "insertion_position": plan.position,
                "previous_source_group_index": None
                if plan.previous is None
                else int(plan.previous),
                "next_source_group_index": None
                if plan.next is None
                else int(plan.next),
                "output_group_indices": added,
                "group_ids": [residue.label for residue in plan.residues],
                "names": [residue.name for residue in plan.residues],
            }
        )
    output = pd.DataFrame(bonds)
    output["atom1_index"] = output["atom1_index"].astype("Int64")
    output["atom2_index"] = output["atom2_index"].astype("Int64")
    output["bond_order"] = output["bond_order"].astype("Int64")
    return output, np.array(group_pairs, dtype=np.int64).reshape(-1, 2), records


def _updated_state(source, topology, origin, old_to_new, kept, added, changed):
    states = source.chemical_states.copy()
    state = states._states[0]
    state.atom_attributes = state.atom_attributes.reindex(origin).reset_index(drop=True)
    endpoint_indices = [old_to_new[index] for index in changed if index in old_to_new]
    for field in (
        "formal_charge",
        "n_implicit_hydrogens",
        "n_explicit_hydrogens",
        "allows_implicit_hydrogens",
    ):
        if field in state.atom_attributes:
            state.atom_attributes.loc[endpoint_indices, field] = pd.NA
    state.component_indices = state.component_indices.reindex(origin).reset_index(
        drop=True
    )
    state.connectivity_completeness = "partial"
    state.bonds = _concatenate_bond_tables(
        _remap_bond_atom_indices(kept, old_to_new), added, n_atoms=topology.n_atoms
    )
    states._resize_atom_domain(topology.n_atoms)
    states.rebuild_components(
        redefine_ids=False,
        redefine_types=False,
        redefine_names=False,
        topology=topology,
    )
    return states


def insert(source, plans, attribute_policy):
    _check_mechanics_expansion(source.molecular_mechanics, attribute_policy, CALLER)
    bonds = source.chemical_states.get_bonds()
    removed, replaced, changed, uncertain_orders = _endpoint_changes(
        source, plans, bonds
    )
    bond_axes = ["atom1_index", "atom2_index"]
    retained_bonds = np.asarray(
        [
            first not in removed
            and second not in removed
            and (min(first, second), max(first, second)) not in replaced
            for first, second in bonds[bond_axes].itertuples(index=False, name=None)
        ],
        dtype=bool,
    )
    kept = bonds.loc[retained_bonds].copy()
    order_fields = kept.columns.intersection(["bond_order", "fractional_bond_order"])
    cleared_orders = np.empty((0, 2), dtype=np.int64)
    if uncertain_orders and len(order_fields):
        clear = np.asarray(
            [
                tuple(sorted(pair)) in uncertain_orders
                for pair in kept[bond_axes].itertuples(index=False, name=None)
            ]
        ) & kept[order_fields].notna().any(axis=1)
        cleared_orders = kept.loc[clear, bond_axes].to_numpy(dtype=np.int64)
        kept.loc[clear, order_fields] = pd.NA
        for column in ("bond_order_evidence", "multiplicity_basis"):
            if column in kept:
                kept.loc[clear, column] = pd.NA

    groups, group_map, group_order = _group_layout(source.topology, plans)
    atoms, coordinates, origin, drafts = _atom_layout(source, plans, removed, group_map)
    topology = source.topology.copy()
    topology.groups = groups
    topology.atoms = atoms
    _set_hierarchy(topology, source.topology, group_map, group_order, drafts)

    old_to_new = {int(old): new for new, old in enumerate(origin) if old >= 0}
    added_bonds, group_pairs, records = _new_bonds(topology, plans, group_map, drafts)
    states = _updated_state(
        source,
        topology,
        origin,
        old_to_new,
        kept,
        added_bonds,
        changed,
    )
    structures = carry_structures_through_atom_change(
        source.structures,
        coordinates,
        old_to_new,
        CALLER,
        attribute_policy=attribute_policy,
    )
    output = _assemble_expanded_molsys(source, topology, structures, old_to_new, states)
    report = dict(
        atom_map=expansion(
            source,
            output,
            old_to_new,
            added_bonds[["atom1_index", "atom2_index"]].to_numpy(),
        ),
        insertions=records,
        source_to_output_group_indices=group_map[: source.topology.n_groups].copy(),
        output_to_source_group_indices=np.where(
            group_order < source.topology.n_groups, group_order, -1
        ),
        introduced_group_pairs=group_pairs,
        generated_atom_indices=np.flatnonzero(origin < 0),
        removed_atom_indices=np.asarray(sorted(removed), dtype=np.int64),
        removed_bond_source_atom_pairs=bonds.loc[~retained_bonds, bond_axes].to_numpy(
            dtype=np.int64
        ),
        cleared_bond_order_source_atom_pairs=cleared_orders,
        changed_endpoint_source_atom_indices=np.asarray(
            sorted(changed), dtype=np.int64
        ),
    )
    return output, report
