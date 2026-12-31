"""Assembling explicitly selected peptide chemistry from versioned fragments."""

import json
from copy import deepcopy
from functools import lru_cache
from hashlib import sha256
from importlib.resources import files

import numpy as np
import pandas as pd

from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError


@lru_cache(maxsize=1)
def _fragments():
    raw = (
        files("molsysmt.data")
        .joinpath("databases/peptide_templates/residue_fragments.json")
        .read_bytes()
    )
    data = json.loads(raw)
    if data["schema"] != "molsysmt.peptide_fragments@1" or data.get("units") != {
        "formal_charge": "elementary_charge"
    }:
        raise StructuralInconsistencyError(
            reason="The peptide fragment schema or formal-charge unit is unsupported.",
            caller="molsysmt.physchem.get_peptide_chemical_template",
        )
    return data, sha256(raw).hexdigest()


@lru_cache(maxsize=1)
def _terminal_fragments():
    raw = (
        files("molsysmt.data")
        .joinpath("databases/peptide_templates/terminal_fragments.json")
        .read_bytes()
    )
    data = json.loads(raw)
    library, _ = _fragments()
    if (
        data["schema"] != "molsysmt.peptide_terminal_fragments@1"
        or data["units"] != library["units"]
        or data["source_sha256"] != library["source"]["sha256"]
    ):
        raise StructuralInconsistencyError(
            reason="Terminal fragments must share the residue snapshot and charge units.",
            caller="molsysmt.physchem.get_peptide_chemical_template",
        )
    return data, sha256(raw).hexdigest()


def _single(a, b, *, conjugated=False):
    return dict(
        atom1_index=a,
        atom2_index=b,
        bond_order=1,
        is_aromatic=False,
        is_conjugated=conjugated,
    )


def _index_hydrogens(atoms, bonds, local, attached):
    """Replace each stored H exactly once, using the curated parent and atom names."""
    for name, parent in list(local.items()):
        atom = atoms[parent]
        hydrogens = attached.get(name, ())
        if len(hydrogens) != atom["hydrogen_count"] or any(
            h in local for h in hydrogens
        ):
            raise StructuralInconsistencyError(
                reason="Hydrogen names disagree with the peptide fragment counts.",
                caller="molsysmt.physchem.get_peptide_chemical_template",
            )
        atom["hydrogen_count"] = 0
        for h in hydrogens:
            local[h] = len(atoms)
            bonds.append(_single(parent, len(atoms)))
            atoms.append(
                dict(
                    name=h,
                    element="H",
                    group_index=atom["group_index"],
                    formal_charge=0,
                    hydrogen_count=0,
                    is_aromatic=False,
                )
            )


def _disulfides(disulfide_group_pairs, residue_names, offset, caller):
    """Check the template group axis, including a possible leading ACE."""
    pairs = (
        np.empty((0, 2), dtype=np.int64)
        if disulfide_group_pairs is None
        else np.asarray(disulfide_group_pairs)
    )
    pairs = np.sort(pairs, axis=1)
    pairs = pairs[np.lexsort((pairs[:, 1], pairs[:, 0]))]
    cyx = {i + offset for i, name in enumerate(residue_names) if name == "CYX"}
    participants = pairs.ravel().tolist()
    if len(set(participants)) != len(participants) or set(participants) != cyx:
        raise ArgumentError(
            "disulfide_group_pairs",
            value=pairs,
            caller=caller,
            message="Every CYX group must occur in exactly one declared disulfide pair; no other state can participate.",
        )
    return pairs


def _native_template(groups, atoms, bonds, residues):
    """Populate the stable inventory and the one declared chemical state."""
    from molsysmt.native import MolSys
    from molsysmt.native._chemical_state import _coerce_bond_table

    template = MolSys(
        n_atoms=len(atoms),
        n_groups=len(groups),
        n_molecules=1,
        n_chains=1,
        n_entities=1,
    )
    template.structures = None
    topology = template.topology
    topology.atoms["atom_id"] = [str(i) for i in range(len(atoms))]
    topology.atoms["atom_name"] = [atom["name"] for atom in atoms]
    topology.atoms["atom_type"] = [atom["element"] for atom in atoms]
    topology.atoms["group_index"] = [atom["group_index"] for atom in atoms]
    topology.atoms["chain_index"] = [0] * len(atoms)
    topology.groups["group_id"] = [str(i) for i in range(len(groups))]
    topology.groups["group_name"] = groups
    topology.groups["group_type"] = [
        "amino acid" if name in residues else "terminal capping" for name in groups
    ]
    topology.set_group_naming_schemes("amber")
    topology.groups["molecule_index"] = [0] * len(groups)
    topology.molecules["molecule_id"] = ["0"]
    topology.molecules["entity_index"] = [0]
    topology.chains["chain_id"] = ["0"]
    topology.entities["entity_id"] = ["0"]
    table = pd.DataFrame(bonds)
    table["bond_type"] = "covalent"
    table["joins_components"] = True
    table["evidence"] = "user_defined"
    template.chemical_states._set_chemical_state_bonds(_coerce_bond_table(table))
    state = template.chemical_states._states[0]
    for field, values in {
        "formal_charge": [atom["formal_charge"] for atom in atoms],
        "is_aromatic": [atom["is_aromatic"] for atom in atoms],
        "n_explicit_hydrogens": [atom["hydrogen_count"] for atom in atoms],
        "n_implicit_hydrogens": [0] * len(atoms),
        "n_unpaired_electrons": [0] * len(atoms),
        "allows_implicit_hydrogens": [False] * len(atoms),
    }.items():
        state.set_atom_attribute(field, values)
    state.connectivity_completeness = "complete"
    template.rebuild_components(redefine_types=False, redefine_names=False)
    return template


def _center_rows(atoms, groups, residues, declarations, caller):
    """Resolve the tetrahedral sites supported by the curated fragment set."""
    by_name = {(int(a["group_index"]), a["name"]): i for i, a in enumerate(atoms)}
    sites = {}
    for group, name in enumerate(groups):
        if name in residues and name != "GLY":
            sites[group, "CA"] = by_name[group, "CA"]
        if name in {"ILE", "THR"}:
            sites[group, "CB"] = by_name[group, "CB"]
    labels = {(g, atom): label for g, atom, label in declarations}
    if not labels.keys() <= sites.keys():
        raise ArgumentError(
            "stereocenters",
            caller=caller,
            message="Use template group indices including caps. Only non-Gly CA and Ile/Thr CB are supported.",
        )
    return [
        dict(
            group_index=g, atom_name=atom, atom_index=index, label=labels.get((g, atom))
        )
        for (g, atom), index in sites.items()
    ]


def assemble(
    residue_names,
    n_terminal_state,
    c_terminal_state,
    disulfide_group_pairs,
    caller,
    *,
    hydrogen_policy="stored_counts",
    stereocenters=None,
):
    """Close every declared port before claiming complete peptide connectivity."""
    from molsysmt import __version__, _ackredit
    from molsysmt._private.scientific_citations import SOFTWARE

    library, library_sha256 = _fragments()
    unsupported = [name for name in residue_names if name not in library["residues"]]
    if not len(residue_names) or unsupported:
        raise ArgumentError(
            "residue_names",
            value=residue_names,
            caller=caller,
            message=f"Unsupported explicit residue states: {unsupported}. HIS requires HID, HIE or HIP.",
        )
    groups = list(residue_names)
    offset = int(n_terminal_state == "ACE")
    if offset:
        groups.insert(0, n_terminal_state)
    if c_terminal_state in {"NME", "NHE"}:
        groups.append(c_terminal_state)
    capped = len(groups) != len(residue_names)
    if not capped and hydrogen_policy == "explicit_caps":
        raise ArgumentError(
            "hydrogen_policy",
            value=hydrogen_policy,
            caller=caller,
            message="Indexed cap hydrogens require at least one declared cap.",
        )
    pairs = _disulfides(disulfide_group_pairs, residue_names, offset, caller)
    extended = capped or hydrogen_policy != "stored_counts"
    extra, extra_sha256 = _terminal_fragments() if extended else (None, None)
    atoms, bonds, ports, caps = [], [], [], []
    for group_index, name in enumerate(groups):
        is_cap = name not in library["residues"]
        fragment = extra["caps"][name] if is_cap else library["residues"][name]
        local = {}
        for atom in fragment["atoms"]:
            local[atom["name"]] = len(atoms)
            atoms.append(dict(**atom, group_index=group_index))
        for bond in fragment["bonds"]:
            left, right = bond["atom_names"]
            row = dict(bond, atom1_index=local[left], atom2_index=local[right])
            del row["atom_names"]
            # Both cap and residue carbonyls end in amides or carboxyl groups.
            if {left, right} == {"C", "O"}:
                row["is_conjugated"] = True
            bonds.append(row)
        ports.append({role: local[key] for role, key in fragment["ports"].items()})
        added_h = []
        if group_index == 0 and not is_cap:
            nitrogen = atoms[local["N"]]
            nitrogen["formal_charge"] = int(n_terminal_state == "ammonium")
            added_h = ["H2", "H3"] if nitrogen["formal_charge"] else ["H2"]
            nitrogen["hydrogen_count"] += len(added_h)
        if hydrogen_policy == "explicit_atoms" or (
            is_cap and hydrogen_policy == "explicit_caps"
        ):
            attached = dict(extra["hydrogen_names"][name])
            if added_h:
                attached["N"] = attached.get("N", []) + added_h
            _index_hydrogens(atoms, bonds, local, attached)
        if is_cap:
            caps.append(
                dict(
                    name=name,
                    group_index=group_index,
                    source_atom_names=list(fragment["source_atom_names"]),
                    atom_names=list(fragment["atom_names"]),
                    source_to_template_atom_indices=[
                        local.get(key) for key in fragment["atom_names"]
                    ],
                )
            )

    peptide_links, cap_links = [], []
    for i in range(len(groups) - 1):
        link = [ports[i]["peptide_C"], ports[i + 1]["peptide_N"]]
        bonds.append(_single(*link, conjugated=True))
        if "peptide_N" not in ports[i] or "peptide_C" not in ports[i + 1]:
            cap_links.append(link)
        else:
            peptide_links.append(link)
    for first, second in pairs:
        bonds.append(_single(ports[first]["disulfide_S"], ports[second]["disulfide_S"]))
    if "peptide_C" in ports[-1]:
        oxygen = len(atoms)
        charged = c_terminal_state == "carboxylate"
        atoms.append(
            dict(
                name="OXT",
                element="O",
                group_index=len(groups) - 1,
                formal_charge=-int(charged),
                hydrogen_count=int(not charged),
                is_aromatic=False,
            )
        )
        bonds.append(_single(ports[-1]["peptide_C"], oxygen, conjugated=True))
        if hydrogen_policy == "explicit_atoms":
            _index_hydrogens(
                atoms, bonds, {"OXT": oxygen}, {"OXT": [] if charged else ["HXT"]}
            )

    definition = dict(
        residue_names=residue_names,
        n_terminal_state=n_terminal_state,
        c_terminal_state=c_terminal_state,
        disulfide_group_pairs=pairs.tolist(),
        atoms=atoms,
        bonds=bonds,
        fragment_sha256=library_sha256,
        rule_version=2 if extended else 1,
    )
    if extended:
        definition.update(
            hydrogen_policy=hydrogen_policy, terminal_fragment_sha256=extra_sha256
        )
    centers = None
    if stereocenters is not None:
        centers = _center_rows(
            atoms, groups, library["residues"], stereocenters, caller
        )
        definition.update(rule_version=3, stereocenters=centers)
    checksum = sha256(
        json.dumps(definition, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    template = _native_template(groups, atoms, bonds, library["residues"])
    provenance = dict(
        identity="Explicit peptide chemical template",
        version=str(definition["rule_version"]),
        source_uri=library["source"]["url"],
        checksum=checksum,
        checksum_kind="graph_definition_sha256",
        # The generic transfer policy allows counts on a mixed indexed/stored axis.
        hydrogen_policy="explicit_atoms"
        if hydrogen_policy == "explicit_atoms"
        else "stored_counts",
        residue_names=list(residue_names),
        n_terminal_state=n_terminal_state,
        c_terminal_state=c_terminal_state,
        disulfide_group_pairs=pairs.tolist(),
        source=deepcopy(library["source"]),
        fragment_sha256=library_sha256,
        curation=deepcopy(library["curation"]),
        stereochemistry="unspecified",
        software={"molsysmt": __version__},
    )
    if extended:
        provenance.update(
            peptide_hydrogen_policy=hydrogen_policy,
            terminal_fragment_sha256=extra_sha256,
            terminal_curation=deepcopy(extra["curation"]),
            terminal_caps=deepcopy(caps),
        )
    if centers is not None:
        labels = ["unspecified"] * len(atoms)
        for center in centers:
            labels[center["atom_index"]] = center["label"] or "unspecified"
        template.chemical_states._states[0].set_atom_attribute(
            "stereochemistry", labels
        )
        assigned = sum(value != "unspecified" for value in labels)
        provenance.update(
            stereochemistry="unspecified"
            if not assigned
            else "declared"
            if assigned == len(centers)
            else "partially_declared",
            stereocenters=deepcopy(centers),
            stereochemistry_source="caller_absolute_cip",
        )
    items = [
        dict(
            id=f"software:molsysmt:{__version__}",
            type="software",
            **deepcopy(SOFTWARE["molsysmt"]),
            version=__version__,
            roles=["executed_software"],
        ),
        dict(
            id=f"dataset:meeko-residue-templates:{library['source']['sha256']}",
            type="dataset",
            title=library["source"]["title"],
            url=library["source"]["url"],
            version=library["source"]["commit"],
            roles=["chemical_reference_data"],
        ),
    ]
    report = dict(
        schema="molsysmt.peptide_template@1",
        method="declared_residue_fragment_assembly",
        rule_version=definition["rule_version"],
        status="constructed",
        template_provenance=deepcopy(provenance),
        n_atoms=len(atoms),
        n_groups=len(groups),
        n_indexed_hydrogens=sum(atom["element"] == "H" for atom in atoms),
        n_stored_hydrogens=sum(atom["hydrogen_count"] for atom in atoms),
        peptide_bond_pairs=np.asarray(peptide_links, dtype=np.int64).reshape(-1, 2),
        disulfide_bond_pairs=np.asarray(
            [[ports[a]["disulfide_S"], ports[b]["disulfide_S"]] for a, b in pairs],
            dtype=np.int64,
        ).reshape(-1, 2),
        units={"formal_charge": "elementary_charge"},
        software={"molsysmt": __version__},
        unassessed_checks=[
            "stereochemistry",
            "environmental_protonation",
            "geometry",
            "force_field_coverage",
        ],
        attribution=dict(
            schema="molsysmt.scientific_attribution@1", target=caller, items=items
        ),
    )
    if extended:
        report.update(
            hydrogen_policy=hydrogen_policy,
            residue_group_indices=np.arange(
                offset, offset + len(residue_names), dtype=np.int64
            ),
            cap_bond_pairs=np.asarray(cap_links, dtype=np.int64).reshape(-1, 2),
        )
    if centers is not None:
        report.update(
            stereocenters=centers,
            n_declared_centers=assigned,
            n_unassigned_centers=len(centers) - assigned,
        )
        report["unassessed_checks"][0] = "independent_stereochemistry_verification"
    with _ackredit.scope(caller) as provider:
        _ackredit.credit(provider, items, caller)
    from molsysmt._private.preparation_history import append_report

    append_report(template.chemical_states._states[0], report, 0)
    return dict(template=template, template_provenance=provenance, report=report)
