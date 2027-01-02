"""Checking the single-polymer Boltz profile without importing a model runtime."""

import hashlib
import json
from math import prod
from zipfile import ZipFile

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt.element.group.amino_acid.codes import aa3_to_aa1

_STANDARD = frozenset("ACDEFGHIKLMNPQRSTVWY")


def _unique_pairs(pairs):
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError("duplicate_json_field")
    return data


def read_object(raw):
    data = json.loads(raw, object_pairs_hook=_unique_pairs)
    if not isinstance(data, dict):
        raise ValueError("expected_json_object")
    # JSON decoders can accept NaN, infinity and overflowing exponents.
    json.dumps(data, allow_nan=False)
    return data


def _array(path, key, shape):
    with ZipFile(path) as zipped:
        if zipped.namelist() != [key + ".npy"]:
            raise ValueError(f"invalid_{key}_archive")
        if zipped.infolist()[0].file_size > 8 * prod(shape) + 16384:
            raise ValueError(f"oversized_{key}_array")
    with np.load(path, allow_pickle=False) as archive:
        values = archive[key]
    if (
        values.shape != shape
        or values.dtype.kind not in "iuf"
        or not np.isfinite(values).all()
        or (values < 0).any()
    ):
        raise ValueError(f"invalid_{key}")
    return values


def confidence(files, length):
    result = {"plddt": None, "ptm": None, "pae": None}
    if "plddt" in files:
        values = _array(files["plddt"], "plddt", (length,))
        if (values > 1).any():
            raise ValueError("invalid_plddt")
        result["plddt"] = values
    if "pae" in files:
        values = _array(files["pae"], "pae", (length, length))
        result["pae"] = puw.quantity(values, "angstrom")
    if "confidence" in files:
        summary = read_object(files["confidence"].read_bytes())
        if "ptm" in summary:
            score = summary["ptm"]
            if type(score) not in (int, float) or not 0 <= score <= 1:
                raise ValueError("invalid_ptm")
            result["ptm"] = score
    return result


def _category(container, name, columns):
    category = container.getObj(name)
    if category is None or not category.data:
        raise ValueError(f"missing_{name}")
    fields = category.getAttributeList()
    if not set(columns).issubset(fields):
        raise ValueError(f"incomplete_{name}")
    for row in category.data:
        yield dict(zip(fields, row, strict=True))


def _check_labels(container, length, plddt):
    polymers = list(_category(container, "entity_poly", ("entity_id", "type")))
    if len(polymers) != 1 or polymers[0]["type"] != "polypeptide(L)":
        raise ValueError("expected_one_protein")
    entity = polymers[0]["entity_id"]
    sequence = list(
        _category(container, "entity_poly_seq", ("entity_id", "num", "mon_id"))
    )
    if len(sequence) != length:
        raise ValueError("invalid_polymer_axis")
    labels = [str(i + 1) for i in range(length)]
    if [r["num"] for r in sequence] != labels or any(
        r["entity_id"] != entity for r in sequence
    ):
        raise ValueError("invalid_polymer_axis")
    names = [r["mon_id"] for r in sequence]
    if any(aa3_to_aa1.get(name) not in _STANDARD for name in names):
        raise ValueError("nonstandard_polymer")
    atom_ids, positions, atom_names, xyz = [], [], [], []
    author_ids, chain_ids, models, sites = {}, set(), set(), set()
    columns = (
        "id",
        "label_atom_id",
        "label_comp_id",
        "label_seq_id",
        "label_asym_id",
        "label_entity_id",
        "auth_seq_id",
        "Cartn_x",
        "Cartn_y",
        "Cartn_z",
    )
    for row in _category(container, "atom_site", columns):
        pos = int(row["label_seq_id"]) - 1
        atom = row["label_atom_id"]
        if (
            not 0 <= pos < length
            or row["label_seq_id"] != labels[pos]
            or names[pos] != row["label_comp_id"]
            or row["label_entity_id"] != entity
            or row.get("auth_comp_id") not in (None, ".", "?", names[pos])
            or row.get("auth_atom_id") not in (None, ".", "?", atom)
        ):
            raise ValueError("inconsistent_polymer_site")
        if (pos, atom) in sites or row.get("label_alt_id") not in (None, ".", "?"):
            raise ValueError("ambiguous_atom_site")
        sites.add((pos, atom))
        if author_ids.setdefault(pos, row["auth_seq_id"]) != row["auth_seq_id"]:
            raise ValueError("inconsistent_author_id")
        chain_ids.add((row["label_asym_id"], row.get("auth_asym_id")))
        models.add(row.get("pdbx_PDB_model_num", "1"))
        if plddt is not None and row.get("B_iso_or_equiv") not in (None, ".", "?"):
            # Allow for provider rounding and the final precision of CIF site values.
            if not np.isclose(
                float(row["B_iso_or_equiv"]),
                100 * float(plddt[pos]),
                rtol=0,
                atol=0.00551,
            ):
                raise ValueError("inconsistent_site_plddt")
        atom_ids.append(row["id"])
        atom_names.append(atom)
        positions.append(pos)
        xyz.append([float(row["Cartn_" + axis]) for axis in "xyz"])
    if len(chain_ids) != 1 or len(models) != 1:
        raise ValueError("expected_one_chain_and_model")
    if len(set(atom_ids)) != len(atom_ids) or set(atom_ids).intersection({".", "?"}):
        raise ValueError("invalid_atom_ids")
    if (
        set(author_ids.values()).intersection({".", "?"})
        or len(author_ids) != length
        or positions != sorted(positions)
        or len(set(author_ids.values())) != length
    ):
        raise ValueError("incomplete_or_reordered_positions")
    if not np.isfinite(xyz).all():
        raise ValueError("nonfinite_coordinates")
    label_chain, author_chain = chain_ids.pop()
    if label_chain in (".", "?"):
        raise ValueError("invalid_chain_label")
    file_ids = {
        "label_seq_id": labels,
        "group_id": list(author_ids.values()),
        "chain_id": label_chain,
        "auth_asym_id": author_chain,
    }
    return names, atom_ids, atom_names, positions, xyz, file_ids


def read_candidate(files, length, sequence_sha256):
    import molsysmt as msm
    from molsysmt._private.mmcif_io import load_io

    data = confidence(files, length)
    blocks = load_io().IoAdapter().readFile(str(files["mmcif"]))
    if len(blocks) != 1:
        raise ValueError("expected_one_cif_block")
    names, ids, atoms, positions, xyz, file_ids = _check_labels(
        blocks[0], length, data["plddt"]
    )
    molsys = msm.convert(blocks[0], to_form="molsysmt.MolSys", get_missing_bonds=False)
    # Predicted site scores do not represent experimental displacement factors.
    molsys.structures.b_factor = None
    top = molsys.topology
    if (
        top.atoms["atom_id"].tolist() != ids
        or top.atoms["atom_name"].tolist() != atoms
        or top.atoms["group_index"].tolist() != positions
        or top.groups["group_name"].tolist() != names
        or len(top.chains) != 1
        or top.groups["group_id"].tolist() != file_ids["group_id"]
        or top.chains["chain_id"].iloc[0] != file_ids["chain_id"]
        or top.atoms["chain_index"].tolist() != [0] * len(ids)
    ):
        raise ValueError("native_mapping_mismatch")
    observed = puw.get_value(molsys.structures.coordinates, to_unit="angstrom")
    if observed.shape != (1, len(ids), 3) or not np.allclose(
        observed[0], xyz, rtol=0, atol=1e-8
    ):
        raise ValueError("coordinate_mismatch")
    letters = msm.convert(molsys, to_form="string:amino_acids_1")
    if hashlib.sha256(letters.encode("ascii")).hexdigest() != sequence_sha256:
        raise ValueError("sequence_mismatch")
    coverage = msm.build.get_residue_chemical_coverage(molsys)
    for row in coverage["groups"]:
        heavy = row["heavy_atoms"]
        if (
            heavy["status"] != "assessed"
            or heavy["missing_atom_names"]
            or heavy["unexpected_atom_names"]
            or heavy["duplicate_atom_names"]
            or len(heavy["element_conflict_atom_indices"])
            or len(heavy["element_unassessed_atom_indices"])
        ):
            raise ValueError("incomplete_heavy_atom_inventory")
    mapping = {
        "position_to_group_index": list(range(length)),
        "position_to_chain_index": [0] * length,
        "token_to_position": list(range(length)),
        **file_ids,
        "n_atoms": len(ids),
        "n_deposited_bonds": int(msm.get(molsys, n_bonds=True)),
        "unavailable_confidence": [key for key, value in data.items() if value is None],
    }
    return molsys, data, mapping


def verify_native(molsys, restored):
    """Require that an H5MSM snapshot preserves the original molecular axes."""
    for name in ("atoms", "groups", "chains", "molecules", "entities"):
        first = getattr(molsys.topology, name)
        second = getattr(restored.topology, name)
        if not first.astype(object).equals(second.astype(object)):
            raise ValueError("h5msm_inventory_mismatch")
    if not molsys.chemical_states._inventory_equals(restored.chemical_states):
        raise ValueError("h5msm_chemical_state_mismatch")
    before, after = molsys.structures.occupancy, restored.structures.occupancy
    if (before is None) != (after is None) or (
        before is not None and not np.array_equal(before, after, equal_nan=True)
    ):
        raise ValueError("h5msm_occupancy_mismatch")
    if restored.structures.b_factor is not None:
        raise ValueError("h5msm_unexpected_b_factor")
    if not np.array_equal(
        puw.get_value(molsys.structures.coordinates, to_unit="nm"),
        puw.get_value(restored.structures.coordinates, to_unit="nm"),
    ):
        raise ValueError("h5msm_coordinate_mismatch")
