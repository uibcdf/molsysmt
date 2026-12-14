"""
Private helpers for the engine='MolSysMT' branches of add_missing_heavy_atoms,
add_missing_terminal_cappings, and add_missing_hydrogens.

Public API (internal use only):
  - load_residue_template(group_name)
  - place_missing_in_group(topo, all_coords_nm, group_idx, missing_names, template)
  - append_atoms_to_molsys(native_molsys, new_atom_info, new_bonds_info)
  - place_oxt_atom(C_pos, CA_pos, O_pos, n_structures)
  - place_ace_group(N_pos, CA_pos, C_pos, template, n_structures)
  - place_nme_group(C_pos, CA_pos, N_pos_last, template, n_structures)
  - rebuild_molsys_with_new_groups(native_molsys, ...)
  - h_bond_length(parent_element)
  - place_hydrogens_on_parent(parent_pos, neighbor_positions, n_hs, hybridization,
                               bond_length, n_structures)
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from molsysmt._private.residue_templates import load_residue_template

_ATOM_MECHANICS_FIELDS = (
    "atoms_ff",
    "partial_charge_assignment",
    "atom_type_assignment",
)


def _check_mechanics_expansion(mechanics, policy, caller):
    if policy == "strict" and mechanics is not None:
        fields = [
            name
            for name in _ATOM_MECHANICS_FIELDS
            if getattr(mechanics, name) is not None
        ]
        if fields:
            from molsysmt._private.smonitor import StructuralInconsistencyError

            raise StructuralInconsistencyError(
                reason="Atom-domain expansion cannot retain these mechanical attributes: "
                + ", ".join(fields),
                caller=caller,
            )


# ---------------------------------------------------------------------------
# Least-RMSD placement of missing atoms within an existing group
# ---------------------------------------------------------------------------


def place_missing_in_group(
    topo, all_coords_nm, group_idx, missing_names, template, anchor_names=None
):
    """
    Compute coordinates through the native quaternion least-RMSD alignment.


    Parameters
    ----------
    topo : object
        Argument topo.
    all_coords_nm : object
        Argument all_coords_nm.
    group_idx : object
        Argument group_idx.
    missing_names : object
        Argument missing_names.
    template : object
        Argument template.

    Returns
    -------
    dict  {atom_name: ndarray(n_structures, 3)}
    """
    from molsysmt._private.rust_backend import (
        get_least_rmsd_rotation_and_translation_single_structure,
    )

    template_atoms = template["atoms"]
    template_coords = np.asarray(template["coords_nm"], dtype=np.float64)
    template_name_to_idx = {n: i for i, n in enumerate(template_atoms)}

    # Atoms currently present in this group
    group_mask = topo.atoms["group_index"] == group_idx
    existing_rows = topo.atoms[group_mask]
    existing_atom_indices = existing_rows.index.tolist()
    existing_atom_names = existing_rows["atom_name"].tolist()

    # Anchor pairs: atoms present in both structure and template
    common = [
        (aidx, template_name_to_idx[aname])
        for aidx, aname in zip(existing_atom_indices, existing_atom_names)
        if aname in template_name_to_idx
        and (anchor_names is None or aname in anchor_names)
    ]
    if not common:
        return {}

    struct_idxs = [c[0] for c in common]
    tmpl_idxs = [c[1] for c in common]
    P_template = template_coords[tmpl_idxs].astype(np.float64)  # (k, 3)

    n_structures = all_coords_nm.shape[0]
    result = {}

    for missing_name in missing_names:
        if missing_name not in template_name_to_idx:
            continue
        t_pos = template_coords[template_name_to_idx[missing_name]]  # (3,)
        atom_coords = np.empty((n_structures, 3), dtype=np.float64)

        for frame in range(n_structures):
            P_struct = all_coords_nm[frame, struct_idxs, :].astype(np.float64)  # (k, 3)
            # kernel(coordinates=mobile, reference_coordinates=reference)
            # We want to map template → structure, so template=mobile, struct=reference
            center_rot, rotation, translation = (
                get_least_rmsd_rotation_and_translation_single_structure(
                    P_template, P_struct
                )
            )
            # new_pos = R @ (t_pos - c_mob) + c_mob + t = R @ (t_pos - c_tmpl) + c_struct
            atom_coords[frame] = (
                rotation @ (t_pos - center_rot) + center_rot + translation
            )

        result[missing_name] = atom_coords

    return result


# ---------------------------------------------------------------------------
# Append atoms to an existing native MolSys (no group-index changes)
# ---------------------------------------------------------------------------


def _remap_alternate_locations(series, old_to_new):
    """Re-key an alternate-location series after the atom order changed.

    The series is a list of dictionaries, one per structure, keyed by atom index. The
    labels stay valid when atoms move; only the keys have to follow them.
    """

    remapped = []
    for entry in series:
        if not entry:
            remapped.append({})
            continue
        remapped.append(
            {
                old_to_new[int(key)]: value
                for key, value in entry.items()
                if int(key) in old_to_new
            }
        )
    return remapped


def carry_structures_through_atom_change(
    structs, new_coordinates_nm, old_to_new, caller, attribute_policy="intersection"
):
    """Return the structural block for a system whose atom axis has just changed.

    The placers supply coordinates for the edited atom axis. By default,
    incomplete atom-aligned series are dropped and reported. When requested,
    measured B factors and occupancies follow the retained atom correspondence.
    Generated positions receive NaN.

    `temperature` and the energies are dropped for the reason `Structures.add` gives:
    they describe the system, and the system just changed. They matter more than the
    rest here — having no atom axis, no dimension check can ever catch them, so a stale
    kinetic energy would survive every downstream validation.
    """

    from warnings import warn

    from molsysmt import pyunitwizard as puw
    from molsysmt._private.smonitor import (
        StructuralAttributeDropWarning,
        StructuralInconsistencyError,
    )
    from molsysmt.native._atom_attribute_projection import (
        project_partial_atom_attribute,
    )
    from molsysmt.native.structures import (
        _ATOM_ALIGNED_ATTRIBUTES,
        _SYSTEM_LEVEL_OBSERVABLES,
    )

    new_structs = structs.copy()

    dropped = []
    preserve = attribute_policy if isinstance(attribute_policy, dict) else {}
    source_fields = structs._frame_payload()
    if preserve:
        source_atoms = list(old_to_new)
        output_atoms = list(old_to_new.values())
    for name in _ATOM_ALIGNED_ATTRIBUTES:
        if name == "coordinates":
            continue
        values = source_fields[name]
        if values is None:
            continue
        if name in preserve:
            setattr(
                new_structs,
                name,
                project_partial_atom_attribute(
                    values,
                    new_coordinates_nm.shape[1],
                    output_atoms,
                    source_indices=source_atoms,
                ),
            )
        else:
            setattr(new_structs, name, None)
            dropped.append(name)

    for name in _SYSTEM_LEVEL_OBSERVABLES:
        if getattr(new_structs, name) is not None:
            setattr(new_structs, name, None)
            dropped.append(name)

    # Kept rather than dropped: this one is a sparse mapping keyed by atom index, so the
    # labels survive the operation and only the keys need to follow the reordering.
    if new_structs.alternate_location is not None and old_to_new:
        new_structs.alternate_location = _remap_alternate_locations(
            new_structs.alternate_location, old_to_new
        )

    if dropped and attribute_policy == "strict":
        raise StructuralInconsistencyError(
            reason="Atom-domain expansion cannot retain attributes without new values: "
            + ", ".join(dropped),
            caller=caller,
        )
    # Finish preparing the independent domain before publishing its larger atom axis.
    new_structs.coordinates = puw.quantity(new_coordinates_nm, "nm")
    if dropped:
        warn(
            StructuralAttributeDropWarning(attributes=dropped, caller=caller),
            stacklevel=3,
        )

    return new_structs


def append_atoms_to_molsys(
    native_molsys,
    new_atom_info,
    new_bonds_info,
    attribute_policy="intersection",
    *,
    return_report=False,
):
    """
    Return a new MolSys with extra atoms inserted in stable group order.


    Parameters
    ----------
    native_molsys : object
        Argument native_molsys.
    new_atom_info : object
        Group index, atom name and coordinates in nm for each added row.
        An optional fourth field supplies the element. Explicit None
        represents an elementless particle without a covalent component.
    new_bonds_info : sequence
        Inferred covalent atom pairs on the expanded axis, optionally
        followed by a known integer bond order.

    Returns
    -------
    molsysmt.MolSys
    """
    from molsysmt import pyunitwizard as puw
    from molsysmt._private.smonitor import StructuralInconsistencyError
    from molsysmt.element.atom import get_atom_type_from_atom_name
    from molsysmt.native._chemical_state import (
        Bonds_DataFrame,
        _concatenate_bond_tables,
        _remap_bond_atom_indices,
    )

    topo = native_molsys.topology
    structs = native_molsys.structures
    if (
        native_molsys.chemical_states is None
        or native_molsys.chemical_states.n_chemical_states != 1
    ):
        raise StructuralInconsistencyError(
            reason="Native atom repair requires one chemical state; extract it explicitly first.",
            caller="molsysmt.build._native_placers.append_atoms_to_molsys",
        )
    _check_mechanics_expansion(
        native_molsys.molecular_mechanics,
        attribute_policy,
        "molsysmt.build._native_placers.append_atoms_to_molsys",
    )
    n_orig = topo.n_atoms
    component_indices = native_molsys.chemical_states._get_component_indices()

    all_coords = puw.get_value(structs.coordinates, to_unit="nm")  # (n_s, n_a, 3)

    # --- Build new atom rows ---
    new_rows = []
    new_coords_list = []

    used_ids = set(topo.atoms["atom_id"].dropna().astype(str))
    next_id = n_orig
    first_groups = topo.atoms["group_index"].dropna().drop_duplicates()
    first_atoms = pd.Series(first_groups.index, index=first_groups.array)
    for entry in new_atom_info:
        group_idx, atom_name, atom_coords = entry[:3]
        atom_type = (
            entry[3] if len(entry) > 3 else get_atom_type_from_atom_name(atom_name)
        )
        first_atom = first_atoms.at[group_idx]
        comp_idx = pd.NA if atom_type is None else component_indices.at[first_atom]
        chain_idx = topo.atoms.at[first_atom, "chain_index"]

        while str(next_id) in used_ids:
            next_id += 1
        atom_id = str(next_id)
        used_ids.add(atom_id)
        next_id += 1
        new_rows.append(
            {
                "atom_id": atom_id,
                "atom_name": atom_name,
                "atom_type": atom_type,
                "group_index": group_idx,
                "component_index": comp_idx,
                "chain_index": chain_idx,
            }
        )
        new_coords_list.append(atom_coords)

    # --- Build new topology ---
    base_atoms = topo.atoms.copy()
    base_atoms["component_index"] = component_indices.array
    new_atoms = pd.concat(
        [base_atoms, pd.DataFrame(new_rows)],
        ignore_index=True,
    )
    new_atoms["group_index"] = new_atoms["group_index"].astype("Int64")
    new_atoms["component_index"] = new_atoms["component_index"].astype("Int64")
    new_atoms["chain_index"] = new_atoms["chain_index"].astype("Int64")
    new_atoms["atom_id"] = new_atoms["atom_id"].astype("string")

    # Sort atoms by group_index so that atoms of each residue are contiguous.
    # This is required by OpenMM and is good practice in general.
    # Build old→new index mapping before and after sort.
    sort_order = new_atoms["group_index"].to_numpy(dtype="float64")
    new_order = list(np.argsort(sort_order, kind="stable"))
    old_to_new = {old: new for new, old in enumerate(new_order)}
    new_atoms = new_atoms.iloc[new_order].reset_index(drop=True)
    # Also reorder coordinates accordingly
    if new_coords_list:
        extra_coords = np.stack(new_coords_list, axis=1)  # (n_s, n_new, 3)
        all_coords_combined = np.concatenate([all_coords, extra_coords], axis=1)
    else:
        all_coords_combined = all_coords.copy()
    new_all_coords = all_coords_combined[:, new_order, :]

    new_component_indices = new_atoms["component_index"].copy()
    new_topo = topo.copy()
    new_states = native_molsys.chemical_states.copy()
    state = new_states._states[0]
    state.atom_attributes = (
        state.atom_attributes.reindex(range(len(new_atoms)))
        .iloc[new_order]
        .reset_index(drop=True)
    )
    state.component_indices = new_component_indices.reset_index(drop=True)
    if state.component_completeness == "complete" and any(
        row["atom_type"] is None for row in new_rows
    ):
        state.component_completeness = "partial"
    new_topo.atoms = new_atoms.drop(columns="component_index")
    new_states._resize_atom_domain(len(new_atoms))
    # Placement does not assign all chemical fields for the new atoms or edges.
    state.connectivity_completeness = "partial"

    # Build new bonds: first combine old bonds and new bonds, then remap indices.
    bonds_copy = native_molsys.chemical_states._get_chemical_state_bonds().copy()
    if new_bonds_info:
        extra = Bonds_DataFrame(n_bonds=len(new_bonds_info))
        # The placement identifies covalent partners even without a formal order.
        extra["bond_type"] = "covalent"
        extra["evidence"] = "inferred"
        for k, bond in enumerate(new_bonds_info):
            i1, i2 = bond[:2]
            extra.loc[k, "atom1_index"] = int(i1)
            extra.loc[k, "atom2_index"] = int(i2)
            if len(bond) > 2:
                extra.loc[k, "bond_order"] = int(bond[2])
        new_bonds = _concatenate_bond_tables(bonds_copy, extra)
    else:
        new_bonds = bonds_copy
    # Remap all atom indices to account for the sort reordering
    if old_to_new:
        new_bonds = _remap_bond_atom_indices(new_bonds, old_to_new)
    new_states._set_chemical_state_bonds(new_bonds)

    # --- Assemble new MolSys ---
    new_structures = carry_structures_through_atom_change(
        structs,
        new_all_coords,
        old_to_new,
        caller="molsysmt.build._native_placers.append_atoms_to_molsys",
        attribute_policy=attribute_policy,
    )

    output = _assemble_expanded_molsys(
        native_molsys,
        new_topo,
        new_structures,
        {old: new for old, new in old_to_new.items() if old < n_orig},
        new_states,
    )
    if return_report:
        from molsysmt._private.reconstruction import expansion

        pairs = [(old_to_new[int(b[0])], old_to_new[int(b[1])]) for b in new_bonds_info]
        return output, expansion(native_molsys, output, old_to_new, pairs)
    return output


def _assemble_expanded_molsys(
    native_molsys, new_topo, new_structures, old_to_new, new_states
):
    """Retain independent domains and invalidate observations after atom changes."""
    from molsysmt.native import MolSys
    from molsysmt.native._atom_molecules import transport
    from molsysmt.native.molsys import _extend_interaction_atoms

    stable_map = np.full(new_topo.n_atoms, -1, dtype=np.int64)
    for old, new in old_to_new.items():
        stable_map[new] = old
    analyses = {}
    if native_molsys.interactions:
        existing = stable_map >= 0
        retained = stable_map[existing]
        removed = len(retained) != native_molsys.get_n_atoms()
        expanded_order = stable_map.copy()
        if removed:
            retained_source = np.sort(retained)
            expanded_order[existing] = np.searchsorted(retained_source, retained)
        expanded_order[~existing] = np.arange(len(retained), new_topo.n_atoms)
        for name, analysis in native_molsys.interactions.items():
            pending = analysis.invalidate_structures(np.arange(analysis.n_structures))
            if removed:
                pending = pending.remap(atom_indices=retained_source)
            expanded = _extend_interaction_atoms(pending, new_topo.n_atoms)
            analyses[name] = expanded.remap(atom_indices=expanded_order)
    new_topo._atom_molecule_membership = transport(native_molsys.topology, stable_map)
    new_molsys = MolSys._from_partial_domains(
        topology=new_topo,
        chemical_states=new_states,
        structures=new_structures,
        interactions=analyses,
    )
    links = native_molsys._structure_chemical_state_indices
    new_molsys._structure_chemical_state_indices = (
        None if links is None else links.copy()
    )
    mechanics = native_molsys.molecular_mechanics
    if mechanics is not None:
        new_molsys.molecular_mechanics = mechanics.copy()
        dropped = [
            name
            for name in _ATOM_MECHANICS_FIELDS
            if getattr(mechanics, name) is not None
        ]
        if dropped:
            from warnings import warn

            from molsysmt._private.smonitor import StructuralAttributeDropWarning

            for name in dropped:
                setattr(new_molsys.molecular_mechanics, name, None)
            warn(
                StructuralAttributeDropWarning(
                    attributes=dropped,
                    caller="molsysmt.build._native_placers._assemble_expanded_molsys",
                ),
                stacklevel=3,
            )
    else:
        new_molsys.molecular_mechanics = None

    return new_molsys


# ---------------------------------------------------------------------------
# Geometric placement helpers
# ---------------------------------------------------------------------------


def _normalize(v):
    n = np.linalg.norm(v)
    return v / n if n > 1e-12 else None


def _perpendicular_component(vec, axis):
    """Component of *vec* perpendicular to *axis* (unit vector)."""
    return vec - np.dot(vec, axis) * axis


def place_oxt_atom(C_pos, CA_pos, O_pos, n_structures):
    """
    Place the OXT carboxylate oxygen at the C-terminus.

    OXT is the mirror image of O reflected through the C→CA axis (in the
    CA-C-O plane).  Both C=O and C-OXT bonds are approximately 1.23 Å; the
    O-C-OXT angle is approximately 125°.


    Parameters
    ----------
    C_pos : object
        Argument C_pos.
    CA_pos : object
        Argument CA_pos.
    O_pos : object
        Argument O_pos.
    n_structures : object
        Argument n_structures.

    Returns
    -------
    np.ndarray, shape (n_structures, 3)
    """
    coords = np.empty((n_structures, 3), dtype=np.float64)
    for s in range(n_structures):
        C = C_pos[s]
        CA = CA_pos[s]
        oxygen = O_pos[s]
        # Unit vector along C→CA
        v_CCA = CA - C
        norm = np.linalg.norm(v_CCA)
        if norm < 1e-12:
            coords[s] = oxygen.copy()
            continue
        v_CCA = v_CCA / norm
        # Mirror O through the line through C in direction v_CCA
        O_rel = oxygen - C
        proj = np.dot(O_rel, v_CCA) * v_CCA  # projection of O_rel onto C-CA axis
        OXT_rel = 2.0 * proj - O_rel
        coords[s] = C + OXT_rel
    return coords


def place_ace_group(N_pos, CA_pos, C_pos, template, n_structures):
    """
    Place an ACE capping group at the N-terminus of a residue.


    Parameters
    ----------
    N_pos : object
        Argument N_pos.
    CA_pos : object
        Argument CA_pos.
    C_pos : object
        Argument C_pos.
    template : object
        Argument template.
    n_structures : object
        Argument n_structures.

    Returns
    -------
    dict  {atom_name: ndarray(n_structures, 3)}
    """
    template_atoms = template["atoms"]
    template_coords = np.asarray(template["coords_nm"], dtype=np.float64)
    tname2idx = {n: i for i, n in enumerate(template_atoms)}

    # Bond lengths from template
    r_C_O = float(
        np.linalg.norm(
            template_coords[tname2idx["C"]] - template_coords[tname2idx["O"]]
        )
    )
    r_C_CH3 = float(
        np.linalg.norm(
            template_coords[tname2idx["C"]] - template_coords[tname2idx["CH3"]]
        )
    )

    result = {
        name: np.empty((n_structures, 3), dtype=np.float64) for name in template_atoms
    }

    for frame in range(n_structures):
        N = N_pos[frame]
        CA = CA_pos[frame]
        C_res = C_pos[frame]

        v_NCA = _normalize(CA - N)
        if v_NCA is None:
            for name in template_atoms:
                result[name][frame] = N
            continue

        # Perpendicular component of C_res relative to N-CA axis
        C_perp = _normalize(_perpendicular_component(C_res - N, v_NCA))
        if C_perp is None:
            fallback = (
                np.array([1.0, 0.0, 0.0])
                if abs(v_NCA[0]) < 0.9
                else np.array([0.0, 1.0, 0.0])
            )
            C_perp = _normalize(_perpendicular_component(fallback, v_NCA))

        # Trans omega: C_ACE anti to C_res → use -C_perp
        # Angle C(ACE)−N−CA = 121°
        angle = np.deg2rad(121.0)
        v_N_to_CACE = np.cos(angle) * v_NCA + np.sin(angle) * (-C_perp)
        C_ACE = N + 0.133 * v_N_to_CACE

        # Sp2 plane at C_ACE: defined by C_ACE, N_res0, CA_res0
        v_CN = _normalize(N - C_ACE)  # C_ACE → N direction
        n_plane = _normalize(np.cross(N - C_ACE, CA - C_ACE))
        if n_plane is None or v_CN is None:
            for name in template_atoms:
                result[name][frame] = C_ACE
            continue

        # In-plane direction perpendicular to C_ACE→N, pointing toward CA
        v_perp = _normalize(np.cross(n_plane, v_CN))
        if v_perp is None:
            v_perp = np.array([0.0, 1.0, 0.0])

        # O: 120° from N, cis to CA (same side as v_perp)
        # CH3: 120° from N, trans to CA (anti v_perp)
        cos120 = np.cos(np.deg2rad(120.0))
        sin120 = np.sin(np.deg2rad(120.0))
        v_O = cos120 * v_CN + sin120 * v_perp
        v_CH3 = cos120 * v_CN - sin120 * v_perp

        result["C"][frame] = C_ACE
        result["O"][frame] = C_ACE + r_C_O * v_O
        result["CH3"][frame] = C_ACE + r_C_CH3 * v_CH3

    # Add methyl H atoms: three H atoms around CH3, sp3, neighbour = C
    h_arrays = place_hydrogens_on_parent(
        result["CH3"], [result["C"]], 3, "sp3", h_bond_length("C"), n_structures
    )
    result["HH31"] = h_arrays[0]
    result["HH32"] = h_arrays[1]
    result["HH33"] = h_arrays[2]

    return result


def place_nme_group(C_pos, CA_pos, N_pos_last, template, n_structures):
    """
    Place an NME capping group at the C-terminus of a residue.


    Parameters
    ----------
    C_pos : object
        Argument C_pos.
    CA_pos : object
        Argument CA_pos.
    N_pos_last : object
        Argument N_pos_last.
    template : object
        Argument template.
    n_structures : object
        Argument n_structures.

    Returns
    -------
    dict  {atom_name: ndarray(n_structures, 3)}
    """
    template_atoms = template["atoms"]
    template_coords = np.asarray(template["coords_nm"], dtype=np.float64)
    tname2idx = {n: i for i, n in enumerate(template_atoms)}

    # NME bond length N-C from template
    r_NC = float(
        np.linalg.norm(
            template_coords[tname2idx["N"]] - template_coords[tname2idx["C"]]
        )
    )

    result = {
        name: np.empty((n_structures, 3), dtype=np.float64) for name in template_atoms
    }

    for frame in range(n_structures):
        C = C_pos[frame]
        CA = CA_pos[frame]
        N_last = N_pos_last[frame]

        v_CAC = _normalize(C - CA)  # CA → C direction
        if v_CAC is None:
            for name in template_atoms:
                result[name][frame] = C
            continue

        # N_last perpendicular to CA→C axis at C
        N_perp = _normalize(_perpendicular_component(N_last - C, v_CAC))
        if N_perp is None:
            fallback = (
                np.array([1.0, 0.0, 0.0])
                if abs(v_CAC[0]) < 0.9
                else np.array([0.0, 1.0, 0.0])
            )
            N_perp = _normalize(_perpendicular_component(fallback, v_CAC))

        # Trans omega: N_NME anti to N_last → use -N_perp
        # Angle N(NME)−C−CA = 117° (angle between C→N_NME and C→CA)
        # v_CCA = -v_CAC (C toward CA direction)
        v_CCA = -v_CAC
        angle = np.deg2rad(117.0)
        v_C_to_NNME = np.cos(angle) * v_CCA + np.sin(angle) * (-N_perp)
        N_NME = C + 0.133 * v_C_to_NNME

        # C_NME: bonded to N_NME, in the peptide plane, trans to CA
        v_NC = _normalize(C - N_NME)  # N_NME → C direction
        n_plane = _normalize(np.cross(C - N_NME, CA - N_NME))
        if n_plane is None or v_NC is None:
            result["N"][frame] = N_NME
            result["C"][frame] = N_NME + r_NC * np.array([0.0, 0.0, 1.0])
            continue

        v_perp = _normalize(np.cross(n_plane, v_NC))
        if v_perp is None:
            v_perp = np.array([0.0, 1.0, 0.0])

        # C_NME at 120° from C_last, trans to CA (same side as v_perp by construction)
        cos120 = np.cos(np.deg2rad(120.0))
        sin120 = np.sin(np.deg2rad(120.0))
        v_CNME = cos120 * v_NC + sin120 * v_perp
        C_NME = N_NME + r_NC * v_CNME

        result["N"][frame] = N_NME
        result["C"][frame] = C_NME

    # Add H on N: neighbours are C (methyl) and C_pos (last-residue C)
    h_N = place_hydrogens_on_parent(
        result["N"], [result["C"], C_pos], 1, "sp3", h_bond_length("N"), n_structures
    )
    result["H"] = h_N[0]
    # Add methyl H atoms on C: neighbour is N
    h_C = place_hydrogens_on_parent(
        result["C"], [result["N"]], 3, "sp3", h_bond_length("C"), n_structures
    )
    result["H1"] = h_C[0]
    result["H2"] = h_C[1]
    result["H3"] = h_C[2]

    return result


# ---------------------------------------------------------------------------
# Full topology rebuild — used when new groups are inserted
# ---------------------------------------------------------------------------


def rebuild_molsys_with_new_groups(
    native_molsys,
    component_group_ranges,
    extra_groups_before,
    extra_groups_after,
    *,
    attribute_policy="intersection",
    return_report=False,
):
    """
    Rebuild a MolSys inserting ACE/NME groups at the correct positions.


    Parameters
    ----------
    native_molsys : object
        Argument native_molsys.
    component_group_ranges : object
        Argument component_group_ranges.
    extra_groups_before : object
        Argument extra_groups_before.
    extra_groups_after : object
        Argument extra_groups_after.

    Returns
    -------
    molsysmt.MolSys
    """
    from molsysmt import pyunitwizard as puw
    from molsysmt._private.smonitor import StructuralInconsistencyError
    from molsysmt.element.atom import get_atom_type_from_atom_name
    from molsysmt.native._chemical_state import (
        Bonds_DataFrame,
    )

    topo = native_molsys.topology
    structs = native_molsys.structures
    if (
        native_molsys.chemical_states is None
        or native_molsys.chemical_states.n_chemical_states != 1
    ):
        raise StructuralInconsistencyError(
            reason="Native atom repair requires one chemical state; extract it explicitly first.",
            caller="molsysmt.build._native_placers.rebuild_molsys_with_new_groups",
        )
    if not extra_groups_before and not extra_groups_after:
        output = native_molsys.copy()
        if return_report:
            from molsysmt._private.reconstruction import expansion

            return output, expansion(
                native_molsys, output, dict(enumerate(range(topo.n_atoms))), []
            )
        return output
    _check_mechanics_expansion(
        native_molsys.molecular_mechanics,
        attribute_policy,
        "molsysmt.build._native_placers.rebuild_molsys_with_new_groups",
    )
    component_indices = native_molsys.chemical_states._get_component_indices()

    all_coords = puw.get_value(structs.coordinates, to_unit="nm")  # (n_s, n_orig, 3)

    # group_idx → molecule_idx (via group → molecule_index in groups DataFrame)
    group_to_mol = {}
    for g in range(topo.n_groups):
        mol_idx = (
            topo.groups.loc[g, "molecule_index"] if g < len(topo.groups) else pd.NA
        )
        group_to_mol[g] = mol_idx

    before_by_group = {
        component_group_ranges[component][0]: component
        for component in extra_groups_before
    }
    after_by_group = {
        component_group_ranges[component][1]: component
        for component in extra_groups_after
    }
    if len(before_by_group) != len(extra_groups_before) or len(after_by_group) != len(
        extra_groups_after
    ):
        raise StructuralInconsistencyError(
            reason="Terminal capping requires an unambiguous endpoint group per covalent component.",
            caller="molsysmt.build._native_placers.rebuild_molsys_with_new_groups",
        )

    # Running lists for the new topology
    new_atom_rows = []  # list of dicts
    new_atom_coords = []  # list of ndarray(n_structures, 3)
    old_to_new_atom = {}  # old_atom_idx → new_atom_idx

    new_group_rows = []  # list of dicts
    new_group_to_old_group = {}  # new_g → old_g (or None for inserted)
    new_group_mol = []  # new_g → mol_idx

    used_atom_ids = set(topo.atoms["atom_id"].dropna().astype(str))
    next_atom_id = topo.n_atoms

    def _add_group_from_dict(
        group_name, group_id, group_type, atoms_dict, comp_idx, chain_idx, mol_idx
    ):
        """Append an entirely new group (ACE or NME) from a name→coords dict."""
        nonlocal next_atom_id
        new_g = len(new_group_rows)
        for atom_name, atom_coords_arr in atoms_dict.items():
            while str(next_atom_id) in used_atom_ids:
                next_atom_id += 1
            atom_id = str(next_atom_id)
            used_atom_ids.add(atom_id)
            next_atom_id += 1
            new_atom_rows.append(
                {
                    "atom_id": atom_id,
                    "atom_name": atom_name,
                    "atom_type": get_atom_type_from_atom_name(atom_name),
                    "group_index": new_g,
                    "component_index": comp_idx,
                    "chain_index": chain_idx,
                }
            )
            new_atom_coords.append(atom_coords_arr)  # (n_structures, 3)
        new_group_rows.append(
            {
                "group_id": str(group_id),
                "group_name": group_name,
                "group_type": group_type if group_type else pd.NA,
            }
        )
        new_group_to_old_group[new_g] = None
        new_group_mol.append(mol_idx)

    for g in range(topo.n_groups):
        mol_idx = group_to_mol.get(g, pd.NA)

        # Cap keys describe covalent components. Stable molecule membership is
        # inherited independently from the anchor group and may have other indices.
        if g in before_by_group:
            comp_idx = before_by_group[g]
            cap_name, cap_atoms = extra_groups_before[comp_idx]
            anchors = topo.atoms[
                (topo.atoms["group_index"] == g) & component_indices.eq(comp_idx)
            ]
            if anchors.empty:
                raise StructuralInconsistencyError(
                    reason="A terminal cap's component has no atoms in its declared anchor group.",
                    caller="molsysmt.build._native_placers.rebuild_molsys_with_new_groups",
                )
            chain_idx = anchors.iloc[0]["chain_index"]
            _add_group_from_dict(
                cap_name,
                str(len(new_group_rows)),
                "terminal capping",
                cap_atoms,
                comp_idx,
                chain_idx,
                mol_idx,
            )

        # Add the original group
        orig_g_new = len(new_group_rows)
        gmask = topo.atoms["group_index"] == g
        orig_rows = topo.atoms[gmask]
        orig_idxs = orig_rows.index.tolist()
        chain_idx = orig_rows.iloc[0]["chain_index"] if len(orig_rows) > 0 else pd.NA

        for old_idx in orig_idxs:
            new_idx = len(new_atom_rows)
            old_to_new_atom[int(old_idx)] = new_idx
            row = topo.atoms.iloc[int(old_idx)].to_dict()
            row["group_index"] = orig_g_new
            row["component_index"] = component_indices.iloc[int(old_idx)]
            new_atom_rows.append(row)
            new_atom_coords.append(all_coords[:, int(old_idx), :])  # (n_structures, 3)

        grow = topo.groups.iloc[g].to_dict()
        grow.pop("molecule_index", None)  # will be re-added below
        new_group_rows.append(grow)
        new_group_to_old_group[orig_g_new] = g
        new_group_mol.append(mol_idx)

        if g in after_by_group:
            comp_idx = after_by_group[g]
            cap_name, cap_atoms = extra_groups_after[comp_idx]
            anchors = topo.atoms[
                (topo.atoms["group_index"] == g) & component_indices.eq(comp_idx)
            ]
            if anchors.empty:
                raise StructuralInconsistencyError(
                    reason="A terminal cap's component has no atoms in its declared anchor group.",
                    caller="molsysmt.build._native_placers.rebuild_molsys_with_new_groups",
                )
            chain_idx = anchors.iloc[-1]["chain_index"]
            _add_group_from_dict(
                cap_name,
                str(len(new_group_rows)),
                "terminal capping",
                cap_atoms,
                comp_idx,
                chain_idx,
                mol_idx,
            )

    n_new_groups = len(new_group_rows)

    # --- Atoms DataFrame ---
    atoms_df = pd.DataFrame(new_atom_rows)
    atoms_df["group_index"] = atoms_df["group_index"].astype("Int64")
    atoms_df["component_index"] = atoms_df["component_index"].astype("Int64")
    atoms_df["chain_index"] = atoms_df["chain_index"].astype("Int64")
    atoms_df["atom_id"] = atoms_df["atom_id"].astype("string")

    # --- Groups DataFrame (re-attach molecule_index) ---
    old_group_mol = topo.groups["molecule_index"].to_dict()
    mol_col = []
    for new_g in range(n_new_groups):
        old_g = new_group_to_old_group.get(new_g)
        if old_g is not None:
            mol_col.append(old_group_mol.get(old_g, pd.NA))
        else:
            # Inserted cap: molecule_index is already tracked in new_group_mol
            m = new_group_mol[new_g]
            mol_col.append(m if m is not pd.NA else pd.NA)
    groups_df = pd.DataFrame(new_group_rows, index=range(n_new_groups))
    groups_df["molecule_index"] = pd.array(mol_col, dtype="Int64")
    groups_df["group_id"] = groups_df["group_id"].astype("string")

    # --- Remap existing bonds ---
    new_bonds_rows = []
    for _, brow in native_molsys.chemical_states._get_chemical_state_bonds().iterrows():
        o1 = int(brow["atom1_index"])
        o2 = int(brow["atom2_index"])
        if o1 in old_to_new_atom and o2 in old_to_new_atom:
            remapped_row = brow.to_dict()
            for column in (
                "atom1_index",
                "atom2_index",
                "stereo_atom1_index",
                "stereo_atom2_index",
                "donor_atom_index",
                "acceptor_atom_index",
            ):
                value = remapped_row.get(column, pd.NA)
                if pd.notna(value):
                    remapped_row[column] = old_to_new_atom.get(int(value), pd.NA)
            if any(
                pd.isna(remapped_row.get(column, pd.NA))
                for column in ("stereo_atom1_index", "stereo_atom2_index")
                if column in remapped_row
            ):
                for column in (
                    "stereo_atom1_index",
                    "stereo_atom2_index",
                    "stereochemistry",
                ):
                    if column in remapped_row:
                        remapped_row[column] = pd.NA
            new_bonds_rows.append(remapped_row)

    # --- Peptide bonds for inserted groups ---
    n_old_bonds = len(new_bonds_rows)

    # Build name→idx lookup per new group
    def _name_to_idx_for_group(new_g):
        mask = atoms_df["group_index"] == new_g
        rows = atoms_df[mask]
        return dict(zip(rows["atom_name"], rows.index.tolist()))

    for new_g in range(n_new_groups):
        if new_group_to_old_group.get(new_g) is not None:
            continue  # original group
        cap_name = new_group_rows[new_g]["group_name"]
        cap_n2i = _name_to_idx_for_group(new_g)

        # Intra-group bonds from template
        tmpl = load_residue_template(cap_name)
        if tmpl:
            for b1, b2 in tmpl["bonds"]:
                if b1 in cap_n2i and b2 in cap_n2i:
                    new_bonds_rows.append(
                        {
                            "atom1_index": cap_n2i[b1],
                            "atom2_index": cap_n2i[b2],
                        }
                    )

        # Inter-group peptide bond
        if cap_name == "ACE" and new_g + 1 < n_new_groups:
            next_n2i = _name_to_idx_for_group(new_g + 1)
            if "C" in cap_n2i and "N" in next_n2i:
                new_bonds_rows.append(
                    {
                        "atom1_index": cap_n2i["C"],
                        "atom2_index": next_n2i["N"],
                    }
                )
        elif cap_name == "NME" and new_g - 1 >= 0:
            prev_n2i = _name_to_idx_for_group(new_g - 1)
            if "C" in prev_n2i and "N" in cap_n2i:
                new_bonds_rows.append(
                    {
                        "atom1_index": prev_n2i["C"],
                        "atom2_index": cap_n2i["N"],
                    }
                )

    # Only cap-template and peptide links are newly inferred here.
    for row in new_bonds_rows[n_old_bonds:]:
        row.update(bond_type="covalent", evidence="inferred")

    # Build bonds DataFrame
    bonds_df = (
        pd.DataFrame(new_bonds_rows) if new_bonds_rows else Bonds_DataFrame(n_bonds=0)
    )
    if new_bonds_rows:
        bonds_df["atom1_index"] = bonds_df["atom1_index"].astype("Int64")
        bonds_df["atom2_index"] = bonds_df["atom2_index"].astype("Int64")

    # --- Coordinates ---
    new_coords = np.stack(new_atom_coords, axis=1)  # (n_structures, n_new_atoms, 3)

    # --- Assemble Topology ---
    new_topo = topo.copy()
    new_to_old = np.full(len(atoms_df), -1, dtype=np.int64)
    for old, new in old_to_new_atom.items():
        new_to_old[new] = old
    new_states = native_molsys.chemical_states.copy()
    state = new_states._states[0]
    state.atom_attributes = state.atom_attributes.reindex(new_to_old).reset_index(
        drop=True
    )
    state.connectivity_completeness = "partial"
    new_component_indices = atoms_df["component_index"].copy()
    new_topo.atoms = atoms_df.drop(columns="component_index")
    state.component_indices = new_component_indices.reset_index(drop=True)
    new_states._resize_atom_domain(len(atoms_df))
    new_topo.groups = groups_df
    from molsysmt.native._group_naming import project as project_naming

    new_topo._group_naming_codes = project_naming(
        topo,
        [
            -1
            if new_group_to_old_group.get(index) is None
            else new_group_to_old_group[index]
            for index in range(n_new_groups)
        ],
    )
    new_topo.molecules = topo.molecules.copy()
    new_topo.entities = topo.entities.copy()
    new_topo.chains = topo.chains.copy()
    new_states._set_chemical_state_bonds(bonds_df)

    # --- Assemble MolSys ---
    new_structures = carry_structures_through_atom_change(
        structs,
        new_coords,
        old_to_new_atom,
        caller="molsysmt.build._native_placers.rebuild_molsys_with_new_groups",
        attribute_policy=attribute_policy,
    )

    output = _assemble_expanded_molsys(
        native_molsys, new_topo, new_structures, old_to_new_atom, new_states
    )
    if return_report:
        from molsysmt._private.reconstruction import expansion

        pairs = [
            (r["atom1_index"], r["atom2_index"]) for r in new_bonds_rows[n_old_bonds:]
        ]
        return output, expansion(native_molsys, output, old_to_new_atom, pairs)
    return output


# ---------------------------------------------------------------------------
# Hydrogen placement helpers
# ---------------------------------------------------------------------------

# Standard covalent bond lengths (nm) for X-H bonds in proteins
_H_BOND_LENGTHS = {
    "C": 0.109,  # sp3 C-H
    "N": 0.101,  # N-H
    "O": 0.096,  # O-H
    "S": 0.134,  # S-H
}
_H_BOND_LENGTH_DEFAULT = 0.109


def h_bond_length(parent_element: str) -> float:
    """
    Return the standard X-H bond length in nm for a given element.

    Parameters
    ----------
    parent_element : object
        Argument parent_element.
    """
    return _H_BOND_LENGTHS.get(parent_element.upper(), _H_BOND_LENGTH_DEFAULT)


def _get_arbitrary_perpendicular(v):
    """Return a unit vector perpendicular to *v* (unit vector)."""
    if abs(v[0]) < 0.9:
        ref = np.array([1.0, 0.0, 0.0])
    else:
        ref = np.array([0.0, 1.0, 0.0])
    perp = np.cross(v, ref)
    n = np.linalg.norm(perp)
    return perp / n if n > 1e-12 else np.array([0.0, 1.0, 0.0])


def _rotate_around_axis(v, axis, angle):
    """Rodrigues rotation: rotate vector *v* around *axis* by *angle* (radians)."""
    c = np.cos(angle)
    s = np.sin(angle)
    return v * c + np.cross(axis, v) * s + axis * np.dot(axis, v) * (1.0 - c)


def place_hydrogens_on_parent(
    parent_pos, neighbor_positions, n_hs, hybridization, bond_length, n_structures
):
    """
    Compute positions for *n_hs* hydrogen atoms bonded to *parent_pos*.


    Parameters
    ----------
    parent_pos : object
        Argument parent_pos.
    neighbor_positions : object
        Argument neighbor_positions.
    n_hs : object
        Argument n_hs.
    hybridization : object
        Argument hybridization.
    bond_length : object
        Argument bond_length.
    n_structures : object
        Argument n_structures.

    Returns
    -------
    list of ndarray(n_structures, 3)
        One array per H atom to be placed.
    """

    results = [np.empty((n_structures, 3), dtype=np.float64) for _ in range(n_hs)]
    n_neigh = len(neighbor_positions)

    for frame in range(n_structures):
        P = parent_pos[frame]
        neighs = [nb[frame] for nb in neighbor_positions]

        if hybridization == "sp" or (
            hybridization == "sp2" and n_neigh == 1 and n_hs == 1
        ):
            # Linear / one neighbor: H points straight away from the neighbor
            A = neighs[0]
            v = _normalize(P - A)
            if v is None:
                v = np.array([0.0, 0.0, 1.0])
            if hybridization == "sp":
                results[0][frame] = P + bond_length * v
            else:
                # sp2, 1 neighbor, 1 H — same as sp for proteins (e.g. =C-H terminal)
                results[0][frame] = P + bond_length * v

        elif hybridization == "sp2" and n_neigh == 2 and n_hs == 1:
            # In the plane of the two neighbors, bisecting the exterior angle
            A = neighs[0]
            B = neighs[1]
            vPA = _normalize(A - P)
            vPB = _normalize(B - P)
            if vPA is None or vPB is None:
                v = np.array([0.0, 0.0, 1.0])
            else:
                # bisector of (A-P-B) pointing outward
                bisect = _normalize(vPA + vPB)
                if bisect is None:
                    # A and B are collinear with P — use perpendicular
                    bisect = _get_arbitrary_perpendicular(
                        _normalize(A - B) or np.array([1.0, 0.0, 0.0])
                    )
                v = -bisect  # outward (opposite of bisector toward neighbors)
            results[0][frame] = P + bond_length * v

        elif hybridization == "sp3" and n_neigh >= 3 and n_hs == 1:
            # H completes tetrahedral: opposite to centroid of unit vectors to neighbors
            unit_sum = np.zeros(3, dtype=np.float64)
            for nb in neighs[:3]:
                u = _normalize(nb - P)
                if u is not None:
                    unit_sum += u
            v = _normalize(-unit_sum)
            if v is None:
                v = _get_arbitrary_perpendicular(
                    _normalize(neighs[0] - P) or np.array([1.0, 0.0, 0.0])
                )
            results[0][frame] = P + bond_length * v

        elif hybridization == "sp3" and n_neigh == 2 and n_hs == 1:
            # 3 bonds total (A-P-B + H): H bisects the exterior of A-P-B, displaced out of plane
            A = neighs[0]
            B = neighs[1]
            vPA = _normalize(A - P)
            vPB = _normalize(B - P)
            if vPA is None or vPB is None:
                results[0][frame] = P + bond_length * np.array([0.0, 0.0, 1.0])
                continue
            mid = _normalize(vPA + vPB)
            if mid is None:
                mid = _get_arbitrary_perpendicular(vPA)
            # For sp3: H is below the plane at tetrahedral angle
            # cos(109.5°) ≈ -0.333; angle from -mid to H is ~54.75° out of plane
            normal = _normalize(np.cross(vPA, vPB))
            if normal is None:
                normal = _get_arbitrary_perpendicular(mid)
            # H direction: tilted away from mid by tetrahedral half-angle
            # Component along -mid: cos(54.75°)≈0.577; component along normal: sin(54.75°)≈0.816
            # (these come from the tetrahedral geometry)
            v = _normalize(-mid * 0.577 + normal * 0.816)
            if v is None:
                v = normal
            results[0][frame] = P + bond_length * v

        elif hybridization == "sp3" and n_neigh == 2 and n_hs == 2:
            # NH2 / CH2: two Hs symmetric around the bisector plane, tetrahedral
            A = neighs[0]
            B = neighs[1]
            vPA = _normalize(A - P)
            vPB = _normalize(B - P)
            if vPA is None or vPB is None:
                for k in range(2):
                    results[k][frame] = P + bond_length * np.array([0.0, float(k), 1.0])
                continue
            mid = _normalize(vPA + vPB)
            if mid is None:
                mid = _get_arbitrary_perpendicular(vPA)
            normal = _normalize(np.cross(vPA, vPB))
            if normal is None:
                normal = _get_arbitrary_perpendicular(mid)
            v0 = _normalize(-mid * 0.577 + normal * 0.816)
            v1 = _normalize(-mid * 0.577 - normal * 0.816)
            if v0 is None:
                v0 = normal
            if v1 is None:
                v1 = -normal
            results[0][frame] = P + bond_length * v0
            results[1][frame] = P + bond_length * v1

        elif hybridization == "sp3" and n_neigh == 1 and n_hs == 1:
            # 2 bonds: A-P-H at tetrahedral angle; arbitrary rotation around A-P axis
            A = neighs[0]
            vAP = _normalize(P - A)
            if vAP is None:
                results[0][frame] = P + bond_length * np.array([0.0, 0.0, 1.0])
                continue
            perp = _get_arbitrary_perpendicular(vAP)
            # vAP points away from the neighbor. Its cone angle is arccos(1/3),
            # giving arccos(-1/3) to the actual parent-to-neighbor vector.
            theta = np.arccos(1.0 / 3.0)
            v = _normalize(np.cos(theta) * vAP + np.sin(theta) * perp)
            if v is None:
                v = vAP
            results[0][frame] = P + bond_length * v

        elif hybridization == "sp3" and n_neigh == 1 and n_hs == 2:
            # A-P with 2 Hs: tetrahedral angles, symmetric around A-P axis
            A = neighs[0]
            vAP = _normalize(P - A)
            if vAP is None:
                for k in range(2):
                    results[k][frame] = P + bond_length * np.array([0.0, float(k), 1.0])
                continue
            perp = _get_arbitrary_perpendicular(vAP)
            theta = np.arccos(1.0 / 3.0)
            base = np.cos(theta) * vAP + np.sin(theta) * perp
            for k, delta in enumerate([0.0, 2 * np.pi / 3 * 2]):
                v = _normalize(_rotate_around_axis(base, vAP, delta))
                if v is None:
                    v = vAP
                results[k][frame] = P + bond_length * v

        elif hybridization == "sp3" and n_neigh == 1 and n_hs == 3:
            # Methyl / ammonium: three Hs at 109.5° from A-P axis, 120° apart
            A = neighs[0]
            vAP = _normalize(P - A)
            if vAP is None:
                for k in range(3):
                    results[k][frame] = P + bond_length * np.array([0.0, float(k), 1.0])
                continue
            perp = _get_arbitrary_perpendicular(vAP)
            theta = np.arccos(1.0 / 3.0)
            base = np.cos(theta) * vAP + np.sin(theta) * perp
            for k in range(3):
                angle = k * 2.0 * np.pi / 3.0
                v = _normalize(_rotate_around_axis(base, vAP, angle))
                if v is None:
                    v = vAP
                results[k][frame] = P + bond_length * v

        elif n_neigh == 0:
            if hybridization == "sp3" and n_hs <= 4:
                # A tetrahedron has pairwise unit-vector products of -1/3.
                directions = np.array(
                    [
                        [1.0, 1.0, 1.0],
                        [1.0, -1.0, -1.0],
                        [-1.0, 1.0, -1.0],
                        [-1.0, -1.0, 1.0],
                    ]
                ) / np.sqrt(3.0)
                for k in range(n_hs):
                    results[k][frame] = P + bond_length * directions[k]
                continue
            # Other isolated geometries retain their planar distribution.
            for k in range(n_hs):
                angle = k * 2.0 * np.pi / max(n_hs, 1)
                v = np.array([np.cos(angle), np.sin(angle), 0.0])
                results[k][frame] = P + bond_length * v

        else:
            # Fallback: distribute Hs evenly in a cone around the centroid direction
            unit_sum = np.zeros(3, dtype=np.float64)
            for nb in neighs:
                u = _normalize(nb - P)
                if u is not None:
                    unit_sum += u
            axis = _normalize(-unit_sum)
            if axis is None:
                axis = np.array([0.0, 0.0, 1.0])
            perp = _get_arbitrary_perpendicular(axis)
            theta = np.deg2rad(109.5 - 90.0)
            base = np.cos(theta) * axis + np.sin(theta) * perp
            for k in range(n_hs):
                angle = k * 2.0 * np.pi / n_hs
                v = _normalize(_rotate_around_axis(base, axis, angle))
                if v is None:
                    v = axis
                results[k][frame] = P + bond_length * v

    return results


def _infer_hybridization(atom_name, heavy_neighbor_names, group_name):
    """Heuristic hybridization for *atom_name* in *group_name*.

    Uses atom-name patterns and heavy-neighbor count to decide sp/sp2/sp3.
    """
    n_heavy = len(heavy_neighbor_names)

    # Backbone carbonyl carbon: sp2 (C with O and CA and N)
    if atom_name == "C":
        return "sp2"
    # Sp2 carbons by name pattern in aromatic/planar groups
    _sp2_atoms = {
        "CG",
        "CD",
        "CE",
        "CZ",  # guanidinium / aromatic
        "CD1",
        "CD2",
        "CE1",
        "CE2",  # ring carbons
        "CG1",
        "CG2",
        "CZ2",
        "CZ3",
        "CH2",  # TRP
        "NE2",  # HIS (sp2 N in ring)
        "ND1",
    }
    if atom_name in _sp2_atoms:
        return "sp2"

    # Backbone N: sp2 (peptide bond) unless N-terminal (then sp3-ish with 3 Hs)
    if atom_name == "N":
        if n_heavy >= 2:
            return "sp2"
        return "sp3"  # N-terminal with only CA bond → sp3

    # sp3 by default for everything else
    return "sp3"
