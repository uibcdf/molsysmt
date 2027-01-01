"""One atom-site and connection inventory for both native PDBx writers."""

from pathlib import Path

import numpy as np
import pandas as pd

from molsysmt import pyunitwizard as puw
from molsysmt._private.atom_types import CHEMICAL_ATOM_TYPES
from molsysmt._private.smonitor import NotCompatibleConversionError
from molsysmt._private.variables import is_all
from molsysmt._recorda import record_conversion_result

_POLYMERS = {
    "protein": "other",
    "peptide": "other",
    "DNA": "polydeoxyribonucleotide",
    "RNA": "polyribonucleotide",
}
_ORDER = {1: "sing", 2: "doub", 3: "trip", 4: "quad"}


def _refuse(target, key, reason):
    raise NotCompatibleConversionError(
        "molsysmt.MolSys", target, {key}, caller="molsysmt.convert", message=reason
    )


def _label(value, target, field):
    if pd.isna(value) or str(value).strip() in {"", "?", "."}:
        _refuse(target, field, f"CIF export requires an unambiguous {field}.")
    value = str(value)
    if any(ord(c) < 32 for c in value) or ("'" in value and '"' in value):
        _refuse(target, field, f"Unsupported control or quote in {field}.")
    return value


def _token(value):
    if value is None:
        return "?"
    value = str(value)
    if (
        any(c.isspace() for c in value)
        or value[0] in "_#$;'\"[]"
        or value.lower().startswith(("data_", "save_", "loop_", "stop_", "global_"))
    ):
        quote = '"' if "'" in value else "'"
        return quote + value + quote
    return value


def _encode(tables, binary):
    """Keep missing and inapplicable cells distinct through either encoding."""
    payload = []
    for category, fields, rows in tables:
        if not rows:
            continue
        if binary:
            cols = []
            for field, values in zip(fields, zip(*rows, strict=True), strict=True):
                mask = [2 if v is None else 1 if v == "." else 0 for v in values]
                numeric = any(isinstance(v, float) for v in values)
                missing = 0.0 if numeric else None
                data = [
                    missing if code else v for code, v in zip(mask, values, strict=True)
                ]
                cols.append((field, data, mask if any(mask) else None))
            payload.append(("_" + category, len(rows), cols))
        else:
            tags = [f"_{category}.{field}" for field in fields]
            payload.append((True, tags, [_token(v) for row in rows for v in row]))
    return [("MolSysMT", payload)]


def _model_ids(structures):
    labels = structures.structure_id
    if labels is not None:
        values = list(map(str, labels))
        if all(v.isascii() and v.isdigit() and 0 < int(v) < 2**63 for v in values):
            keys = list(map(int, values))
            if keys == sorted(set(keys)):
                return values, False
    return [str(i + 1) for i in range(structures.n_structures)], labels is not None


def _cell(structures, target):
    if structures.box is None:
        return []
    box = puw.get_value(structures.box, to_unit="angstrom")
    if not np.isfinite(box).all() or not np.allclose(box, box[0], atol=1e-10, rtol=0):
        _refuse(target, "box", "A single CIF block requires one finite shared cell.")
    vectors = box[0]
    if np.any(np.diag(vectors) <= 0) or np.any(abs(np.triu(vectors, 1)) > 1e-10):
        _refuse(
            target,
            "box",
            "The CIF cell requires a conventional lower-triangular basis.",
        )
    lengths = np.linalg.norm(vectors, axis=1)
    axes = vectors / lengths[:, None]
    angles = np.degrees(
        np.arccos(np.clip((axes @ axes.T)[[1, 0, 0], [2, 2, 1]], -1, 1))
    )
    return [list(map(float, (*lengths, *angles)))]


def _inventory(item, target):
    t = item.topology
    atoms, groups = t.atoms, t.groups
    if len(atoms) == 0 or atoms[["chain_index", "group_index"]].isna().any().any():
        _refuse(
            target,
            "group_index",
            "CIF export needs atoms with assigned groups and chains.",
        )
    chains, entities = {}, {}
    used_groups, owners, segments, comp_types = {}, {}, {}, {}
    sites, identifiers = [], set()
    for atom in atoms.itertuples(index=False):
        g, c = int(atom.group_index), int(atom.chain_index)
        if g not in used_groups:
            group, chain = groups.iloc[g], t.chains.iloc[c]
            if pd.isna(group.molecule_index):
                _refuse(
                    target,
                    "molecule_index",
                    "A CIF group requires a molecule assignment.",
                )
            molecule = t.molecules.iloc[int(group.molecule_index)]
            if pd.isna(molecule.entity_index):
                _refuse(
                    target,
                    "entity_index",
                    "A CIF molecule requires an entity assignment.",
                )
            e = int(molecule.entity_index)
            entity = t.entities.iloc[e]
            cid = _label(chain.chain_id, target, "chain_id")
            gid = _label(group.group_id, target, "group_id")
            name = _label(group.group_name, target, "group_name")
            eid = _label(entity.entity_id, target, "entity_id")
            if (
                not (gid.isascii() and gid.removeprefix("-").isdigit())
                or str(int(gid)) != gid
            ):
                _refuse(
                    target,
                    "group_id",
                    "This profile requires canonical integer author group IDs.",
                )
            if chains.setdefault(cid, (c, eid)) != (c, eid):
                _refuse(
                    target,
                    "chain_id",
                    "Each label asymmetry must identify one chain and entity.",
                )
            if eid not in entities:
                description = (
                    eid
                    if pd.isna(entity.entity_name)
                    else _label(entity.entity_name, target, "entity_name")
                )
                entities[eid] = (e, str(entity.entity_type), description, {})
            previous, kind, _, copies = entities[eid]
            if e != previous:
                _refuse(target, "entity_id", "Entity IDs must be unique.")
            mid = int(group.molecule_index)
            segment = ("polymer", c) if kind in _POLYMERS else ("group", g)
            if (
                owners.setdefault(segment, mid) != mid
                or segments.setdefault(mid, segment) != segment
            ):
                _refuse(
                    target,
                    "molecule_index",
                    "This CIF profile expects one molecule per polymer chain or nonpolymer group.",
                )
            component_type = "other"
            if kind in ("protein", "peptide"):
                if str(group.group_type) != "amino acid":
                    _refuse(
                        target,
                        "group_type",
                        "Peptide export requires amino-acid groups.",
                    )
                component_type = "peptide linking"
            if comp_types.setdefault(name, component_type) != component_type:
                _refuse(
                    target, "group_type", "A component cannot have conflicting types."
                )
            sequence = copies.setdefault(cid, [])
            sequence.append(name)
            seq = str(len(sequence)) if kind in _POLYMERS else "."
            auth = (
                cid
                if pd.isna(chain.chain_name)
                else _label(chain.chain_name, target, "chain_name")
            )
            used_groups[g] = (c, cid, gid, name, eid, seq, auth)
        elif sites[-1][0] != g or used_groups[g][0] != c:
            _refuse(
                target,
                "group_index",
                "Each selected group must occupy one contiguous chain segment.",
            )
        _, cid, gid, name, eid, seq, auth = used_groups[g]
        aname = _label(atom.atom_name, target, "atom_name")
        atom_id = _label(atom.atom_id, target, "atom_id")
        if atom_id in identifiers:
            _refuse(
                target, "atom_id", "CIF atom IDs must be unique within one inventory."
            )
        identifiers.add(atom_id)
        symbol = str(atom.atom_type)
        if not pd.isna(atom.isotope):
            if symbol != "H" or atom.isotope not in (2, 3):
                _refuse(
                    target, "isotope", "Only hydrogen isotopes D and T can be emitted."
                )
            symbol = "D" if atom.isotope == 2 else "T"
        if symbol not in CHEMICAL_ATOM_TYPES and symbol not in ("D", "T"):
            _refuse(
                target, "atom_type", "CIF export requires explicit element symbols."
            )
        sites.append((g, atom_id, symbol, aname, name, cid, eid, seq, gid, auth))
    keys = [(s[5], s[8], s[3]) for s in sites]
    if len(set(keys)) != len(keys) or len(
        {(site[1], site[2]) for site in used_groups.values()}
    ) != len(used_groups):
        _refuse(
            target,
            "atom_name",
            "CIF site and group identifiers must be unique within their parent.",
        )
    erows, poly, sequence, nonpoly = [], [], [], []
    for eid, (_, kind, description, copies) in entities.items():
        if kind in _POLYMERS:
            names = next(iter(copies.values()))
            if any(other != names for other in copies.values()):
                _refuse(
                    target,
                    "entity_id",
                    "All copies of a selected polymer must have the same sequence.",
                )
            poly.append((eid, _POLYMERS[kind]))
            sequence.extend((eid, str(i + 1), n) for i, n in enumerate(names))
            category = "polymer"
        else:
            comps = {n for seq in copies.values() for n in seq}
            if len(comps) != 1:
                _refuse(
                    target,
                    "entity_id",
                    "Nonpolymer entities must have one component type.",
                )
            category = "water" if kind == "water" else "non-polymer"
            if category == "non-polymer":
                nonpoly.append((eid, next(iter(comps))))
        erows.append((eid, category, description))
    tables = [
        ("entry", ["id"], [("MolSysMT",)]),
        ("entity", ["id", "type", "pdbx_description"], erows),
        (
            "struct_asym",
            ["id", "entity_id"],
            [(cid, eid) for cid, (_, eid) in chains.items()],
        ),
        ("entity_poly", ["entity_id", "type"], poly),
        ("entity_poly_seq", ["entity_id", "num", "mon_id"], sequence),
        ("pdbx_entity_nonpoly", ["entity_id", "comp_id"], nonpoly),
        (
            "chem_comp",
            ["id", "type"],
            list(comp_types.items()),
        ),
    ]
    return sites, tables


def _assembly_tables(item, target):
    """Emit ordered, explicit operations on the selected label asymmetries."""
    from molsysmt.native._bioassembly import prepare_bioassembly

    try:
        prepared = prepare_bioassembly(item.structures.bioassembly)
    except (TypeError, ValueError, OverflowError) as error:
        _refuse(target, "bioassembly", str(error))
    definitions, generators, operators = [], [], []
    if prepared:
        present = set(item.topology.atoms["chain_index"].unique())
        labels = item.topology.chains["chain_id"].tolist()
        for key, scope, indices, offsets, rotations, translations in prepared:
            key = _label(key, target, "bioassembly")
            if not len(rotations):
                _refuse(target, "bioassembly", "An assembly requires an operation.")
            # Supply the dictionary fields used by independent readers. The
            # native operations carry no author attribution or oligomer count.
            definitions.append((key, None, None, None, None))
            # A separate ID per operation preserves order and repeated copies.
            for i, (matrix, vector) in enumerate(
                zip(rotations, translations, strict=True)
            ):
                j = i if scope == "per_operation" else 0
                selected = indices[offsets[j] : offsets[j + 1]]
                if not len(selected) or not present.issuperset(selected):
                    _refuse(
                        target,
                        "bioassembly",
                        "Assembly chains must occur in the selected inventory.",
                    )
                chain_ids = [_label(labels[c], target, "chain_id") for c in selected]
                if any("," in c or any(ch.isspace() for ch in c) for c in chain_ids):
                    _refuse(
                        target,
                        "bioassembly",
                        "Ambiguous or absent label asymmetry in assembly.",
                    )
                identifier = str(len(operators) + 1)
                generators.append((key, identifier, ",".join(chain_ids)))
                with np.errstate(over="ignore"):
                    angstroms = vector * 10.0
                if not np.isfinite(angstroms).all():
                    _refuse(
                        target,
                        "bioassembly",
                        "Assembly translation exceeds the coordinate range.",
                    )
                operators.append(
                    (
                        identifier,
                        None,
                        None,
                        None,
                        *map(float, matrix.ravel()),
                        *map(float, angstroms),
                    )
                )

    return [
        (
            "pdbx_struct_assembly",
            [
                "id",
                "details",
                "method_details",
                "oligomeric_details",
                "oligomeric_count",
            ],
            definitions,
        ),
        (
            "pdbx_struct_assembly_gen",
            ["assembly_id", "oper_expression", "asym_id_list"],
            generators,
        ),
        (
            "pdbx_struct_oper_list",
            [
                "id",
                "type",
                "name",
                "symmetry_operation",
                *(f"matrix[{i}][{j}]" for i in (1, 2, 3) for j in (1, 2, 3)),
                *(f"vector[{i}]" for i in (1, 2, 3)),
            ],
            operators,
        ),
    ]


def _connections(state, sites, target):
    keys = ["id", "conn_type_id"]
    for side in (1, 2):
        keys.extend(
            f"ptnr{side}_{s}"
            for s in (
                "label_asym_id",
                "label_comp_id",
                "label_seq_id",
                "auth_seq_id",
                "label_atom_id",
            )
        )
    keys.append("pdbx_value_order")
    rows = []
    if state is not None:
        for bond in state.bonds.itertuples(index=False):
            kind = getattr(bond, "bond_type", None)
            if pd.isna(kind) or kind != "covalent":
                _refuse(
                    target,
                    "bond_type",
                    "The CIF connection profile requires a declared covalent type.",
                )
            order = getattr(bond, "bond_order", None)
            if not pd.isna(order) and order not in _ORDER:
                _refuse(
                    target,
                    "bond_order",
                    "Unsupported order for a CIF covalent declaration.",
                )
            fields = [f"covale{len(rows) + 1}", "covale"]
            for i in (bond.atom1_index, bond.atom2_index):
                s = sites[int(i)]
                fields.extend((s[5], s[4], s[7], s[8], s[3]))
            fields.append(None if pd.isna(order) else _ORDER[order])
            rows.append(fields)
    return ("struct_conn", keys, rows)


def _project(item, target, atom_indices, structure_indices):
    if not (is_all(atom_indices) and is_all(structure_indices)):
        item = item.extract(
            atom_indices=atom_indices,
            structure_indices=structure_indices,
            copy_if_all=True,
            skip_digestion=True,
        )
    st = item.structures
    if st is None or st.coordinates is None or st.n_structures == 0:
        _refuse(
            target, "coordinates", "CIF export requires at least one coordinate set."
        )
    if st.alternate_location is not None and any(st.alternate_location):
        _refuse(
            target,
            "alternate_location",
            "Select one conformer explicitly before CIF export.",
        )
    states = item.chemical_states
    if states is not None and states.n_chemical_states != 1:
        _refuse(
            target,
            "chemical_state_index",
            "Select one shared chemical state before CIF export.",
        )
    return item


def _losses(item):
    st = item.structures
    losses = {}
    for table, fields in (
        (item.topology.molecules, ("molecule_id", "molecule_name", "molecule_type")),
        (item.topology.groups, ("group_type",)),
        (item.topology.chains, ("chain_type",)),
        (item.topology.entities, ("entity_type",)),
    ):
        for field in fields:
            if field in table and table[field].notna().any():
                losses[field] = "topology"
    for field in (
        "time",
        "velocities",
        "temperature",
        "potential_energy",
        "kinetic_energy",
    ):
        if getattr(st, field, None) is not None:
            losses[field] = "structures"
    if _model_ids(st)[1]:
        losses["structure_id"] = "structures"
    from molsysmt.native._mechanics_presence import has_stored_mechanics

    if has_stored_mechanics(item.molecular_mechanics):
        losses["molecular_mechanics"] = "molecular_mechanics"
    if item.chemical_states is not None:
        state = item.chemical_states._resolve_chemical_state()
        if state.atom_attributes is not None:
            for field in state.atom_attributes:
                if (
                    field != "formal_charge"
                    and state.atom_attributes[field].notna().any()
                ):
                    losses[
                        {
                            "is_aromatic": "atom_is_aromatic",
                            "stereochemistry": "atom_stereochemistry",
                        }.get(field, field)
                    ] = "chemical_state"
        for field in state.bonds:
            if field == "joins_components" and state.bonds[field].fillna(False).all():
                continue
            if (
                field not in {"atom1_index", "atom2_index", "bond_type", "bond_order"}
                and state.bonds[field].notna().any()
            ):
                losses[
                    {
                        "is_aromatic": "bond_is_aromatic",
                        "is_conjugated": "bond_is_conjugated",
                        "stereochemistry": "bond_stereochemistry",
                        "evidence": "bond_evidence",
                        "joins_components": "bond_joins_components",
                    }.get(field, field)
                ] = "chemical_state"
        if state.connectivity_completeness == "complete":
            losses["connectivity_completeness"] = "chemical_state"
    return losses


def audit_export(item, target, selection, structure_indices, syntax):
    from molsysmt.basic import select
    from molsysmt.basic.conversion_report import ConversionIssue

    indices = (
        "all" if is_all(selection) else select(item, selection=selection, syntax=syntax)
    )
    source = _project(item, target, indices, structure_indices)
    return [
        ConversionIssue(
            attribute=field,
            scope=scope,
            kind="adapter_limitation",
            reason=f"The CIF coordinate profile does not preserve {field}.",
        )
        for field, scope in _losses(source).items()
    ]


def write_file(item, output_filename, target, atom_indices, structure_indices):
    from molsysmt.native.bcif_file_handler import BinaryCifFileHandler
    from molsysmt.native.cif_file_handler import CifFileHandler

    if output_filename is None:
        _refuse(target, "output_filename", "A new output path is required.")
    item = _project(item, target, atom_indices, structure_indices)
    sites, tables = _inventory(item, target)
    structures = item.structures
    state = (
        item.chemical_states._resolve_chemical_state()
        if item.chemical_states is not None
        else None
    )
    charge = state.get_atom_attribute("formal_charge") if state is not None else None
    xyz = puw.get_value(structures.coordinates, to_unit="angstrom")
    if not np.isfinite(xyz).all():
        _refuse(target, "coordinates", "Nonfinite CIF coordinates are unsupported.")
    occupancy = structures.occupancy
    b = (
        None
        if structures.b_factor is None
        else puw.get_value(structures.b_factor, to_unit="angstrom**2")
    )
    fields = "group_PDB id type_symbol label_atom_id label_alt_id label_comp_id label_asym_id label_entity_id label_seq_id pdbx_PDB_ins_code Cartn_x Cartn_y Cartn_z auth_seq_id auth_comp_id auth_asym_id auth_atom_id pdbx_PDB_model_num pdbx_formal_charge".split()
    observations = []
    for field, values in (("occupancy", occupancy), ("B_iso_or_equiv", b)):
        if values is not None:
            if np.isinf(values).any():
                _refuse(target, field, "Infinite CIF measurements are unsupported.")
            fields.append(field)
            observations.append(values)
    labels, renumbered = _model_ids(structures)
    rows = []
    used_ids = {s[1] for s in sites}
    serial = 1
    for model, label in enumerate(labels):
        for i, (_, aid, symbol, name, comp, cid, eid, seq, gid, auth) in enumerate(
            sites
        ):
            if model:
                while str(serial) in used_ids:
                    serial += 1
                aid = str(serial)
                serial += 1
            q = (
                None
                if charge is None or pd.isna(charge.iloc[i])
                else str(int(charge.iloc[i]))
            )
            row = [
                "HETATM" if seq == "." else "ATOM",
                aid,
                symbol,
                name,
                ".",
                comp,
                cid,
                eid,
                seq,
                None,
                *map(float, xyz[model, i]),
                gid,
                comp,
                auth,
                name,
                label,
                q,
            ]
            row.extend(
                None if np.isnan(v[model, i]) else float(v[model, i])
                for v in observations
            )
            rows.append(row)
    tables.append(
        (
            "cell",
            "length_a length_b length_c angle_alpha angle_beta angle_gamma".split(),
            _cell(structures, target),
        )
    )
    tables.append(("atom_site", fields, rows))
    connections = _connections(state, sites, target)
    tables.append(connections)
    assemblies = _assembly_tables(item, target)
    tables.extend(assemblies)
    binary = target.startswith("file:bcif")
    handler = (BinaryCifFileHandler if binary else CifFileHandler)(
        Path(output_filename)
    )
    if handler.compressed != target.endswith(".gz"):
        _refuse(
            target,
            "output_filename",
            "The output extension and compression policy disagree.",
        )
    omitted = sorted(_losses(item))
    handler.write_document(_encode(tables, binary))
    record_conversion_result(
        "cif_writer",
        engine="rust",
        file_format=handler.file_format,
        n_structures=len(labels),
        n_sites=len(rows),
        n_connections=len(connections[2]),
        n_assemblies=len(assemblies[0][2]),
        n_assembly_operations=len(assemblies[2][2]),
        model_labels_regenerated=renumbered,
        omitted_fields=omitted,
    )
    return output_filename
