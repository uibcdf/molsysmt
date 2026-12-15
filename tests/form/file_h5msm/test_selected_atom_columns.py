"""Guard selective atom-label delivery across modular H5MSM versions."""

import h5py
import numpy as np
import pandas as pd
import pytest

import molsysmt as msm
from molsysmt.native import MolSys


@pytest.fixture(params=["0.5", "0.6", "1.0"])
def labels(tmp_path, request):
    path = tmp_path / "atoms.h5msm"
    source = MolSys(n_atoms=5)
    atoms = source.topology.atoms
    atoms["atom_id"] = ["13", "14", "19", "20", "27"]
    atoms["atom_name"] = ["P", "O1", "O2", "O3", "O4"]
    atoms["atom_type"] = ["P", "O", "O", "O", "O"]
    atoms["isotope"] = pd.array([31, None, 18, None, 16], dtype="UInt16")
    msm.h5msm.write(source, path, format_version=request.param)
    return path


def _observe(monkeypatch, rows, fields):
    calls = []
    original = h5py.Dataset.__getitem__

    def projected(dataset, key, *args, **kwargs):
        if dataset.name.startswith(("/topology/", "/chemical_states/", "/structures/")):
            parts = dataset.name.split("/")
            assert parts[1:3] == ["topology", "atoms"] and parts[3] in fields
            actual = np.arange(dataset.shape[0])[key]
            assert set(np.asarray(actual).reshape(-1)) <= set(rows)
            calls.append((parts[3], parts[4], len(actual)))
        return original(dataset, key, *args, **kwargs)

    def forbidden(dataset, *args, **kwargs):
        pytest.fail(f"Unexpected full-array read {dataset.name}")

    monkeypatch.setattr(h5py.Dataset, "__getitem__", projected)
    monkeypatch.setattr(h5py.Dataset, "read_direct", forbidden)
    monkeypatch.setattr(h5py.Dataset, "__array__", forbidden)
    return calls


def test_sparse_labels_read_selected_values_and_null_masks(labels, monkeypatch):
    fields = ["atom_id", "atom_type", "atom_name", "isotope"]
    rows = [4, 1, 4, 0]
    calls = _observe(monkeypatch, rows, fields)
    result = msm.get(
        labels,
        element="atom",
        selection=rows,
        atom_index=True,
        output_type="dictionary",
        **dict.fromkeys(fields, True),
    )
    assert result == dict(
        atom_index=rows,
        atom_id=["27", "14", "27", "13"],
        atom_name=["O4", "O1", "O4", "P"],
        atom_type=["O", "O", "O", "P"],
        isotope=[16, None, 16, 31],
    )
    assert sorted(calls) == sorted(
        (field, part, 3) for field in fields for part in ("values", "null_mask")
    )


def test_single_field_and_empty_selection(labels, monkeypatch):
    calls = _observe(monkeypatch, [2, 0], {"atom_id"})
    assert msm.get(labels, element="atom", selection=[2, 0, 2], atom_id=True) == [
        "19",
        "13",
        "19",
    ]
    assert sorted(calls) == [("atom_id", "null_mask", 2), ("atom_id", "values", 2)]
    calls.clear()
    assert msm.get(labels, element="atom", selection=[], atom_id=True) == []
    assert not calls


def test_malformed_mask_fails_even_if_selected_positions_exist(labels):
    with h5py.File(labels, "r+") as file:
        field = file["topology/atoms/atom_id"]
        del field["null_mask"]
        field.create_dataset("null_mask", data=np.zeros(4, dtype=bool))
    with pytest.raises(ValueError, match="wrong length"):
        msm.get(labels, element="atom", selection=[1], atom_id=True)


@pytest.mark.parametrize(
    "system,filename",
    [("Barnase-Barstar", "1brs.h5msm"), ("Hexokinase 2", "2nzt.h5msm")],
)
def test_selected_labels_on_packaged_proteins(system, filename, monkeypatch):
    path = msm.systems[system][filename]
    with h5py.File(path) as file:
        labels = file["topology/atoms/atom_id/values"].asstr()[:]
    rows = [2, 0, 2]
    calls = _observe(monkeypatch, rows, {"atom_id"})
    assert (
        msm.get(path, element="atom", selection=rows, atom_id=True)
        == labels[rows].tolist()
    )
    assert sorted(calls) == [("atom_id", "null_mask", 2), ("atom_id", "values", 2)]
