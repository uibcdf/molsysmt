"""Validating bundled demo assets against their independent manifest."""

from __future__ import annotations

import json
from hashlib import file_digest
from pathlib import Path

import h5py

REPOSITORY = Path(__file__).resolve().parents[2]
DATA_DIR = REPOSITORY / "molsysmt" / "data"
MANIFEST = DATA_DIR / "demo_manifest.json"
LEGACY_DIR = REPOSITORY / "tests/form/file_h5msm/data"


def _column_length(column):
    if isinstance(column, h5py.Dataset):
        return len(column)
    values, null_mask = column["values"], column["null_mask"]
    assert values.shape == null_mask.shape, column.name
    return len(values)


def validate() -> None:
    """Validating schema version, hierarchy sizes, state metadata, and recipes."""

    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    order = manifest["expected_order"]
    version = manifest["h5msm_target_version"]
    assert version == "1.0", version
    catalog = DATA_DIR / "h5msm"
    names = [artifact["file"] for artifact in manifest["artifacts"]]
    assert len(names) == len(set(names)), "Duplicate H5MSM demo manifest entries"
    assert set(names) == {path.name for path in catalog.glob("*.h5msm")}
    old_hashes = manifest["upgrade_to_1_0"]["source_sha256"]
    paths = {
        "atoms": "topology/atoms/atom_id",
        "groups": "topology/groups/group_id",
        "components": "chemical_states/0/components/component_id",
        "molecules": "topology/molecules/molecule_id",
        "entities": "topology/entities/entity_id",
        "chains": "topology/chains/chain_id",
        "bonds": "chemical_states/0/bonds/atom1_index",
        "structures": "structures/coordinates",
    }

    for artifact in manifest["artifacts"]:
        path = catalog / artifact["file"]
        recipe = artifact["recipe"]
        if recipe.endswith(".py") and not (REPOSITORY / recipe).is_file():
            raise AssertionError(f"Missing generation recipe: {recipe}")
        with h5py.File(path, "r") as file:
            assert file.attrs["type"] == "h5msm", path
            assert file.attrs["version"] == version, path
            expected = dict(zip(order, artifact["expected"], strict=True))
            if artifact.get("domains") == ["structures"]:
                assert set(file) == {"structures"}, path
                assert set(file["structures"]) == {"coordinates", "time", "box"}, path
                assert {
                    key for key, count in expected.items() if count is not None
                } == {"atoms", "structures"}, path
                assert file["structures/time"].shape == (expected["structures"],), path
                assert file["structures/box"].shape == (expected["structures"], 3, 3), (
                    path
                )
            else:
                observed = [_column_length(file[paths[name]]) for name in order]
                assert observed == artifact["expected"], (path.name, observed)
                states = file["chemical_states"]
                assert states.attrs["n_chemical_states"] == 1, path
                assert states.attrs["reference_chemical_state_index"] == 0, path
                assert states.attrs["n_atoms"] == expected["atoms"], path
                state = states["0"]
                assert state.attrs["connectivity_completeness"] == "complete", path
                assert state.attrs["component_evidence"] == "unknown", path
                assert "formal_charge" not in state["atom_attributes"], path
            coordinates = file["structures/coordinates"]
            assert coordinates.shape == (
                expected["structures"],
                expected["atoms"],
                3,
            ), path
            for name, unit in manifest["units"].items():
                dataset = file["structures"].get(name)
                if dataset is not None:
                    assert dataset.attrs["unit"] == unit, (path.name, name)

    with h5py.File(LEGACY_DIR / "alanine_dipeptide_v03.h5msm", "r") as file:
        assert file.attrs["version"] == "0.3"
    legacy = sorted((LEGACY_DIR / "v04").glob("*.h5msm"))
    assert {path.name for path in legacy} == set(
        manifest["upgrade_to_1_0"]["legacy_fixtures"]
    )
    for path in legacy:
        with path.open("rb") as stream:
            assert file_digest(stream, "sha256").hexdigest() == old_hashes[path.name], (
                path
            )
        with h5py.File(path, "r") as file:
            assert file.attrs["version"] == "0.4", path
    print(
        f"Validated {len(names)} H5MSM {version} demos, one 0.3 fixture and {len(legacy)} 0.4 fixtures"
    )


if __name__ == "__main__":
    validate()
