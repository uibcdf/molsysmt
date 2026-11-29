"""H5MSM 1.0 preserves named scalar data without reading geometry for column queries."""

import subprocess
import sys
from pathlib import Path

import h5py
import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt.native import MolSys, Structures


@pytest.mark.parametrize("order", ["h5msm_first", "native_first"])
def test_named_column_round_trip_in_a_fresh_process(tmp_path, order):
    script = """
import sys

import molsysmt as msm

order, filename = sys.argv[1:]
assert "molsysmt.native" not in sys.modules
if order == "native_first":
    import molsysmt.native
assert callable(msm.h5msm.read_layers)

from molsysmt import pyunitwizard as puw
from molsysmt.native import Structures

source = Structures(structure_id=[11, 24])
source.set_column("score", puw.quantity([-0.25, -0.5], "kcal/mol"))
msm.h5msm.write_layers(filename, structures=source)

restored = msm.h5msm.read_layers(filename, layers="structures")["structures"]
assert restored.column_names == ("score",)
assert restored.structure_id.tolist() == [11, 24]
for result in (
    restored.get_column("score", [1, 0, 1]),
    msm.h5msm.read_structure_column(filename, "score", [1, 0, 1]),
):
    assert puw.get_value(result["values"], to_unit="kcal/mol").tolist() == [-0.5, -0.25, -0.5]
    assert result["covered"].tolist() == [True, True, True]
"""
    result = subprocess.run(
        [sys.executable, "-c", script, order, str(tmp_path / "scores.h5msm")],
        cwd=Path(__file__).resolve().parents[3],
        capture_output=True,
        text=True,
        timeout=45,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def _poses():
    molsys = MolSys(n_atoms=1)
    molsys.structures = Structures(coordinates=puw.quantity(np.zeros((2, 1, 3)), "nm"))
    molsys.structures.set_column(
        "vina/score",
        puw.quantity([-0.332, -0.331], "kcal/mol"),
        source={"software": "Vina", "evaluation": "two-pose-control"},
        depends_on_geometry=True,
    )
    molsys.structures.set_column("replica", ["A", "β"], [0, 1])
    molsys.structures.set_column("accepted", [False], [1])
    return molsys


def test_named_column_h5msm_round_trip_with_selected_and_historical_rows(tmp_path):
    molsys = _poses()
    molsys.structures.set_coordinates(
        structure_indices=[0], value=puw.quantity([[[0.1, 0, 0]]], "nm")
    )
    path = tmp_path / "poses.h5msm"
    msm.convert(molsys, to_form=path)

    with h5py.File(path, "r") as file:
        assert file.attrs["version"] == "1.0"
        assert file["structures"].attrs["schema_version"] == 2
    selection = [1, 0, 1]
    expected_values = [-0.331, -0.332, -0.331]
    expected_source = {"software": "Vina", "evaluation": "two-pose-control"}
    recovered = msm.h5msm.read(path)
    projected = msm.convert(
        path, to_form="molsysmt.MolSys", structure_indices=selection
    )
    structures = msm.convert(
        path, to_form="molsysmt.Structures", structure_indices=selection
    )
    for result in (
        recovered.structures.get_column("vina/score", selection),
        projected.structures.get_column("vina/score"),
        structures.get_column("vina/score"),
        msm.h5msm.read_structure_column(path, "vina/score", selection),
    ):
        np.testing.assert_array_equal(
            puw.get_value(result["values"], to_unit="kcal/mol"), expected_values
        )
        assert result["covered"].tolist() == [True, True, True]
        assert result["current"].tolist() == [True, False, True]
        assert result["source"] == expected_source

    direct = msm.h5msm.read_structure_column(path, "replica", selection)
    assert direct["values"].tolist() == ["β", "A", "β"]
    assert direct["structure_indices"].tolist() == selection
    flags = msm.h5msm.read_structure_column(path, "accepted", selection)
    assert flags["values"].dtype == np.dtype("bool")
    assert flags["values"].tolist() == [False, False, False]
    assert flags["covered"].tolist() == [True, False, True]
    assert msm.h5msm.read_structure_column(path, "replica", [])["values"].shape == (0,)


def test_direct_column_query_skips_geometry_and_other_columns(tmp_path, monkeypatch):
    path = tmp_path / "poses.h5msm"
    msm.h5msm.write(_poses(), path)
    original = h5py.Dataset.__getitem__
    visited = []

    def read(dataset, key):
        visited.append(dataset.name)
        assert dataset.name in {
            "/structures/columns/0/values",
            "/structures/columns/0/status",
        }
        return original(dataset, key)

    monkeypatch.setattr(h5py.Dataset, "__getitem__", read)
    result = msm.h5msm.read_structure_column(path, "vina/score", [1, 1])
    assert result["covered"].tolist() == [True, True]
    assert len(visited) == 2


@pytest.mark.parametrize("version", ["0.5", "0.6"])
def test_older_h5msm_writers_refuse_to_drop_columns(tmp_path, version):
    path = tmp_path / "older.h5msm"
    with pytest.raises(ValueError, match="Named structure columns require H5MSM 1.0"):
        msm.h5msm.write(_poses(), path, format_version=version)
    assert not path.exists()


def test_file_extraction_and_native_append_preserve_columns(tmp_path):
    source = tmp_path / "source.h5msm"
    subset = tmp_path / "subset.h5msm"
    molsys = _poses()
    msm.h5msm.write(molsys, source)
    msm.extract(source, structure_indices=[1, 0, 1], output_filename=subset)
    projected = msm.h5msm.read_structure_column(subset, "replica")
    assert projected["values"].tolist() == ["β", "A", "β"]

    combined = msm.append_structures(molsys, source, structure_indices=[1, 0, 1])
    result = combined.structures.get_column("replica")
    assert result["values"].tolist() == ["A", "β", "β", "A", "β"]
    assert result["current"].tolist() == [True] * 5


def test_append_to_disk_checks_column_compatibility_before_resizing(tmp_path):
    source = _poses().structures
    path = tmp_path / "columns.h5msm"
    msm.h5msm.write_layers(path, structures=source)
    snapshot = path.read_bytes()
    with pytest.raises(ValueError, match="In-file append.*named structure columns"):
        msm.h5msm.append_structures(path, source)
    assert path.read_bytes() == snapshot


def test_column_free_h5msm_retains_original_structures_schema(tmp_path):
    path = tmp_path / "old-structures.h5msm"
    msm.h5msm.write_layers(path, structures=Structures(structure_id=[0, 1]))
    with h5py.File(path, "r") as file:
        assert file["structures"].attrs["schema_version"] == 1
        assert "columns" not in file["structures"]
    assert msm.h5msm.read(path).structures.column_names == ()
    with pytest.raises(KeyError, match="score"):
        msm.h5msm.read_structure_column(path, "score")


def test_historical_metadata_and_corruption_are_checked(tmp_path):
    path = tmp_path / "corrupt.h5msm"
    msm.h5msm.write(_poses(), path)
    with h5py.File(path, "r+") as file:
        file["structures/columns/0/status"][1] = 7
    with pytest.raises(ValueError, match="column status"):
        msm.h5msm.read_structure_column(path, "vina/score", [1])
    with pytest.raises(ValueError, match="column status"):
        msm.h5msm.read(path)
