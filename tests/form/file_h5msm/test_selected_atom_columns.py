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


@pytest.mark.parametrize("version", ["0.5", "0.6", "1.0"])
def test_full_text_columns_keep_labels_mask_order_and_storage(
    tmp_path, monkeypatch, version
):
    path = tmp_path / "labels.h5msm"
    item = MolSys(n_atoms=7)
    labels = ["001", None, "NaN", "é", "e\u0301", "", "α₂"]
    item.topology.atoms["atom_id"] = pd.array(labels, dtype="string")
    item.topology.atoms["atom_name"] = pd.array(labels[::-1], dtype="string")
    msm.h5msm.write(item, path, format_version=version)
    result = msm.convert(path, to_form="molsysmt.MolSys")
    assert msm.get(result, element="atom", atom_id=True) == labels
    # Public labels use Python None. The stored nullable series keeps its mask.
    names = msm.get(result, element="atom", atom_name=True)
    assert names == labels[::-1]
    assert result.topology.atoms["atom_name"].iloc[5] is pd.NA
    assert names == msm.get(item, element="atom", atom_name=True)
    pd.testing.assert_series_equal(
        result.topology.atoms["atom_name"],
        item.topology.atoms["atom_name"],
        check_exact=True,
    )
    # Check the supported older h5py reader against the same stored bytes.
    monkeypatch.setattr(h5py.version, "version_tuple", (3, 11, 0))
    previous = msm.convert(path, to_form="molsysmt.MolSys")
    pd.testing.assert_frame_equal(
        result.topology.atoms, previous.topology.atoms, check_exact=True
    )
    result.topology.atoms.at[0, "atom_id"] = "edited"
    assert previous.topology.atoms.at[0, "atom_id"] == "001"
    assert msm.get(path, element="atom", selection=[0], atom_id=True) == ["001"]


@pytest.mark.parametrize("version", ["0.5", "0.6", "1.0"])
@pytest.mark.parametrize("field", ["atom_id", "atom_name", "atom_type"])
def test_projected_atom_labels_match_native_nulls_and_literal_text(
    tmp_path, version, field
):
    path = tmp_path / "ids.h5msm"
    labels = ["001", None, "<NA>", "é", "e\u0301", "None", "NaN"]
    native = MolSys(n_atoms=len(labels))
    native.topology.atoms[field] = pd.array(labels, dtype="string")
    msm.h5msm.write(native, path, format_version=version)
    rows = [4, 1, 3, 4, 2, 0, 5, 6, 1]
    expected = [labels[row] for row in rows]
    query = dict(element="atom", selection=rows, **{field: True})
    assert msm.get(native, **query) == expected
    assert msm.get(path, **query) == expected
    query.update(atom_index=True, output_type="dictionary")
    assert msm.get(path, **query) == {"atom_index": rows, field: expected}
    assert list(msm.Iterator(path, chunk=4, **query)) == [
        {"atom_index": rows[i : i + 4], field: expected[i : i + 4]}
        for i in range(0, len(rows), 4)
    ]


def test_invalid_utf8_is_not_replaced_or_hidden_by_the_null_mask(labels):
    from molsysmt.form._h5msm05_topology import read_independent_topology

    with h5py.File(labels, "r+") as file:
        column = file["topology/atoms/atom_id"]
        column["values"][1] = b"\xff"
        column["null_mask"][1] = True
        with pytest.raises(UnicodeDecodeError):
            read_independent_topology(file)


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


def test_selected_label_cursor_keeps_one_detached_read(labels, monkeypatch):
    rows = [4, 1, 4, 0]
    calls = _observe(monkeypatch, rows, {"atom_id"})
    cursor = msm.Iterator(labels, element="atom", selection=rows, atom_id=True, chunk=3)
    assert sorted(calls) == [("atom_id", "null_mask", 3), ("atom_id", "values", 3)]
    calls.clear()
    with h5py.File(labels, "r+") as file:
        file["topology/atoms/atom_id/values"][4] = "updated"
    assert list(cursor) == [["27", "14", "27"], ["13"]]
    assert not calls
    assert next(msm.Iterator(labels, selection=[4], atom_id=True, chunk=3)) == [
        "updated"
    ]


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
    with pytest.raises(ValueError, match="wrong length"):
        msm.Iterator(labels, selection=[1], atom_id=True)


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
