"""Typed H5MSM 0.5 codec for system-level biological assemblies."""

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.hdf5_validation import numbered_group_count, schema_version
from molsysmt.native._bioassembly import prepare_bioassembly


def write_bioassembly(group, prepared):
    """Write one validated system-level assembly collection."""
    collection = group.create_group("bioassembly")
    collection.attrs["schema_version"] = 1
    collection.attrs["n_assemblies"] = len(prepared)
    for index, (
        assembly_id,
        scope,
        chains,
        offsets,
        rotations,
        translations,
    ) in enumerate(prepared):
        child = collection.create_group(str(index))
        child.attrs["assembly_id"] = assembly_id
        child.attrs["chain_scope"] = scope
        child.create_dataset("chain_indices", data=chains)
        child.create_dataset("chain_offsets", data=offsets)
        child.create_dataset("rotations", data=rotations)
        dataset = child.create_dataset("translations", data=translations)
        dataset.attrs["unit"] = "nm"


def same_bioassembly(left, right):
    """Compare two validated assembly collections in canonical units."""
    left_prepared = prepare_bioassembly(left)
    right_prepared = prepare_bioassembly(right)
    if left_prepared is None or right_prepared is None:
        return left_prepared is right_prepared
    if len(left_prepared) != len(right_prepared):
        return False
    right_by_id = {entry[0]: entry[1:] for entry in right_prepared}
    for assembly_id, scope, chains, offsets, rotations, translations in left_prepared:
        other = right_by_id.get(assembly_id)
        if other is None or other[0] != scope:
            return False
        if not all(
            np.array_equal(a, b)
            for a, b in zip((chains, offsets, rotations, translations), other[1:])
        ):
            return False
    return True


def read_bioassembly(group):
    """Read and validate one typed system-level assembly collection."""
    if "bioassembly" not in group:
        return None
    collection = group["bioassembly"]
    schema_version(collection, (1,), "H5MSM 0.5 bioassembly")
    n_assemblies = numbered_group_count(
        collection, "n_assemblies", "Bioassembly collection"
    )
    result = {}
    for index in range(n_assemblies):
        child = collection[str(index)]
        if set(child) != {
            "chain_indices",
            "chain_offsets",
            "rotations",
            "translations",
        }:
            raise ValueError("Bioassembly operation fields are incomplete.")
        assembly_id = child.attrs.get("assembly_id")
        if isinstance(assembly_id, bytes):
            assembly_id = assembly_id.decode()
        scope = child.attrs.get("chain_scope")
        if isinstance(scope, bytes):
            scope = scope.decode()
        if not isinstance(assembly_id, str) or not assembly_id or assembly_id in result:
            raise ValueError("Bioassembly IDs are invalid or duplicated.")
        if scope not in {"common", "per_operation"}:
            raise ValueError("Bioassembly chain scope is invalid.")
        chains = child["chain_indices"][:]
        offsets = child["chain_offsets"][:]
        rotations = child["rotations"][:]
        translations = child["translations"][:]
        if (
            chains.dtype != np.dtype("int64")
            or chains.ndim != 1
            or offsets.dtype != np.dtype("int64")
            or offsets.ndim != 1
            or rotations.dtype != np.dtype("float64")
            or translations.dtype != np.dtype("float64")
            or rotations.ndim != 3
            or rotations.shape[1:] != (3, 3)
            or translations.shape != (len(rotations), 3)
            or child["translations"].attrs.get("unit") != "nm"
            or len(offsets) != (2 if scope == "common" else len(rotations) + 1)
            or offsets[0] != 0
            or offsets[-1] != len(chains)
            or np.any(np.diff(offsets) < 0)
            or np.any(chains < 0)
            or not np.isfinite(rotations).all()
            or not np.isfinite(translations).all()
        ):
            raise ValueError("Bioassembly operation data are invalid.")
        chain_sets = [
            chains[offsets[pos] : offsets[pos + 1]].tolist()
            for pos in range(len(offsets) - 1)
        ]
        result[assembly_id] = {
            "chain_indices": chain_sets[0] if scope == "common" else chain_sets,
            "rotations": rotations,
            "translations": puw.quantity(translations, "nm"),
        }
    return result
