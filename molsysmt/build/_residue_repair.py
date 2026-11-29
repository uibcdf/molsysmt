"""Preflight exact residue templates before native heavy-atom repair."""

from __future__ import annotations

import numpy as np
import pandas as pd

from molsysmt._private.residue_templates import VALIDATED_MISSING_ATOMS


def assess_residue(
    topo,
    group_idx,
    missing_names,
    template,
    coordinates,
    *,
    chemical_states,
    require_observed_bonds=False,
):
    """Return local anchors and a reason when repair cannot be assessed."""

    permitted = VALIDATED_MISSING_ATOMS.get(template["name"])
    if permitted is not None:
        unsupported = set(missing_names) - permitted
        if unsupported:
            return None, (
                "no validated local placement for " + ", ".join(sorted(unsupported))
            )

    rows = topo.atoms[topo.atoms["group_index"] == group_idx]
    names = rows["atom_name"].tolist()
    heavy_rows = rows[~rows["atom_name"].str.match(r"^(?:H|[0-9]H)")]
    if "elements" not in template:
        heavy_rows = heavy_rows[~heavy_rows["atom_name"].eq("OXT")]
    heavy_names = heavy_rows["atom_name"].tolist()
    from molsysmt.element.atom import get_atom_type_from_atom_name

    elements = template.get("elements")
    if elements is None:
        elements = [get_atom_type_from_atom_name(name) for name in template["atoms"]]
    atom_to_element = dict(zip(template["atoms"], elements))
    if len(names) != len(set(names)):
        return None, "duplicate atom names"
    if not set(heavy_names) <= set(atom_to_element):
        return None, "observed atom names do not match the exact template"
    for row in heavy_rows.itertuples():
        if str(row.atom_type).capitalize() != atom_to_element[row.atom_name]:
            return None, f"element mismatch for {row.atom_name}"

    # Multiple missing side-chain atoms lack a validated local placement contract.
    sidechain = set(template["atoms"]) - {"N", "CA", "C", "O", "OXT"}
    if len(sidechain.intersection(missing_names)) > 1:
        return None, "multiple missing side-chain atoms lack validated placement"

    adjacency = {name: set() for name in template["atoms"]}
    for atom1, atom2 in template["bonds"]:
        adjacency[atom1].add(atom2)
        adjacency[atom2].add(atom1)

    current_bonds = chemical_states._get_chemical_state_bonds()
    group_indices = set(rows.index)
    template_pairs = {frozenset(pair) for pair in template["bonds"]}
    template_orders = {
        frozenset(pair): order
        for pair, order in zip(template["bonds"], template.get("bond_orders", []))
    }
    observed_pairs = set()
    for bond in current_bonds.itertuples():
        atom1, atom2 = int(bond.atom1_index), int(bond.atom2_index)
        if atom1 not in group_indices or atom2 not in group_indices:
            continue
        pair = frozenset(
            (topo.atoms.at[atom1, "atom_name"], topo.atoms.at[atom2, "atom_name"])
        )
        if any(name not in atom_to_element for name in pair):
            continue  # The curated template contains heavy-atom bonds only.
        if pair not in template_pairs:
            return None, "observed connectivity conflicts with the exact template"
        observed_pairs.add(pair)
        observed_order = getattr(bond, "bond_order", pd.NA)
        if (
            pair in template_orders
            and not pd.isna(observed_order)
            and int(observed_order) != template_orders[pair]
        ):
            return None, "observed bond order conflicts with the exact template"

    anchors_by_atom = {}
    present = set(heavy_names)
    if require_observed_bonds and any(
        pair <= present and pair not in observed_pairs for pair in template_pairs
    ):
        return None, "observed heavy-atom connectivity is incomplete"
    for missing in missing_names:
        distance = {missing: 0}
        frontier = [missing]
        while frontier:
            node = frontier.pop(0)
            for neighbor in adjacency[node]:
                if neighbor not in distance:
                    distance[neighbor] = distance[node] + 1
                    frontier.append(neighbor)
        anchors = []
        for radius in (2, 3):
            anchors = [
                name
                for name in template["atoms"]
                if name in present and distance.get(name, 99) <= radius
            ]
            if len(anchors) >= 3:
                break
        if len(anchors) < 3:
            return None, f"too few local anchors for {missing}"
        template_coords = np.asarray(template["coords_nm"])
        lookup = dict(zip(template["atoms"], template_coords))
        if (
            np.linalg.matrix_rank(
                np.array([lookup[name] for name in anchors]) - lookup[anchors[0]],
                tol=1e-4,
            )
            < 2
        ):
            return None, f"collinear template anchors for {missing}"
        actual_indices = [rows.index[names.index(name)] for name in anchors]
        for structure in coordinates:
            points = structure[actual_indices]
            if (
                not np.isfinite(points).all()
                or np.linalg.matrix_rank(points - points[0], tol=1e-4) < 2
            ):
                return None, f"invalid observed anchors for {missing}"
        anchors_by_atom[missing] = anchors
    return anchors_by_atom, None
