"""Verify native trajectory writers with the GROMACS command-line reader."""

import os
import re
import struct
import subprocess
from pathlib import Path

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt.native import Structures

_VECTOR = re.compile(r"^\s*(box|x|v|f)\[\s*(\d+)\]\s*=\s*\{([^}]+)\}\s*$", re.MULTILINE)
_FRAME = re.compile(r"^.* frame \d+:\s*$", re.MULTILINE)
_FRAME_FIELDS = re.compile(
    r"natoms\s*=\s*(\d+)\s+step\s*=\s*(-?\d+)\s+time\s*=\s*([\d.Ee+-]+)"
)
_COUNT = re.compile(r"^\s*(Coords|Velocities|Forces|Box)\s+(\d+)\b", re.MULTILINE)


def _run_gromacs(executable, operation, path):
    return subprocess.run(
        [str(Path(executable).resolve(strict=True)), operation, "-f", path.name],
        cwd=path.parent,
        check=True,
        capture_output=True,
        text=True,
        timeout=20,
        env={**os.environ, "LC_ALL": "C", "OMP_NUM_THREADS": "1"},
    )


def _as_extended_xtc(path):
    """Use a 64-bit length in each record while retaining its encoded XTC payload."""
    original = path.read_bytes()
    output = bytearray()
    start = 0
    while start < len(original):
        assert struct.unpack_from(">i", original, start)[0] == 1995
        length = struct.unpack_from(">i", original, start + 88)[0]
        end = start + 92 + (-length % 4) + length
        output.extend(struct.pack(">i", 2023))
        output.extend(original[start + 4 : start + 88])
        output.extend(struct.pack(">q", length))
        output.extend(original[start + 92 : end])
        start = end
    assert start == len(original)
    path.write_bytes(output)


@pytest.mark.parametrize(
    "profile",
    [
        "xtc-raw",
        "xtc-absolute",
        "xtc-differential",
        "xtc-extended",
        "trr-single",
        "trr-double",
        "trr-mixed",
    ],
)
def test_native_trajectory_is_readable_by_gromacs(tmp_path, profile):
    executable = os.environ.get("MOLSYSMT_TEST_GMX")
    if executable is None:
        pytest.skip("Set MOLSYSMT_TEST_GMX to a GROMACS executable.")
    suffix, variant = profile.split("-")
    n_atoms = 3 if variant == "raw" else 24
    atom = np.arange(n_atoms)
    group, local = atom // 3, atom % 3
    positions = np.stack(
        [group / 2 + local / 32, -group / 4 + local / 64, group / 8 + local / 32],
        axis=1,
    )
    if variant == "absolute":
        positions.fill(0.125)
    xyz = positions[None, :, :] + np.arange(3)[:, None, None] / 16
    velocities = xyz / 4
    box = np.broadcast_to(
        [[6.0, 0.0, 0.0], [0.25, 5.0, 0.0], [-0.5, 0.125, 4.0]], (3, 3, 3)
    ).copy()
    steps = [25, 30, 35]
    time = [0.125, 0.25, 0.375]
    molsys = Structures(
        coordinates=puw.quantity(xyz, "nm"),
        velocities=puw.quantity(velocities, "nm/ps") if suffix == "trr" else None,
        box=puw.quantity(box, "nm"),
        time=puw.quantity(time, "ps"),
        structure_id=steps,
    )
    if suffix == "xtc":
        molsys.set_column("xtc_precision", puw.quantity([1024.0] * 3, "1/nm"))
    else:
        precision = {"single": [4, 4, 4], "double": [8, 8, 8], "mixed": [4, 8, 4]}
        molsys.set_column("trr_precision_bytes", precision[variant])
        molsys.set_column("trr_lambda", [0.125, 0.25, 0.375])

    path = tmp_path / f"written.{suffix}"
    msm.convert(molsys, to_form=path)
    if variant == "extended":
        _as_extended_xtc(path)
    result = _run_gromacs(executable, "check", path)
    counts = {
        name: int(count)
        for name, count in _COUNT.findall(result.stdout + result.stderr)
    }
    assert counts == {
        "Coords": 3,
        "Velocities": 3 if suffix == "trr" else 0,
        "Forces": 0,
        "Box": 3,
    }

    result = _run_gromacs(executable, "dump", path)
    frames = _FRAME.split(result.stdout)[1:]
    assert len(frames) == 3
    for index, frame in enumerate(frames):
        n, step, t = _FRAME_FIELDS.search(frame).groups()
        assert (int(n), int(step), float(t)) == (n_atoms, steps[index], time[index])
        expected = {"x": xyz[index], "box": box[index]}
        if suffix == "trr":
            expected["v"] = velocities[index]
            lambda_value = re.search(r"lambda\s*=\s*([\d.Ee+-]+)", frame)
            assert float(lambda_value.group(1)) == time[index]
        fields = _VECTOR.findall(frame)
        assert {name for name, _, _ in fields} == set(expected)
        for name, expected_array in expected.items():
            vectors = [
                [float(value) for value in row.split(",")]
                for field, _, row in fields
                if field == name
            ]
            # gmx dump prints vectors to six significant digits.
            np.testing.assert_allclose(vectors, expected_array, rtol=5e-6, atol=1e-8)


@pytest.mark.parametrize("select_atoms", [False, True])
def test_gromacs_reopens_selected_trr_records_with_partial_vectors(
    tmp_path, select_atoms
):
    from tests.form.file_trr.test_native_codec import _selection_records

    executable = os.environ.get("MOLSYSMT_TEST_GMX")
    if executable is None:
        pytest.skip("Set MOLSYSMT_TEST_GMX to a GROMACS executable.")
    source = tmp_path / "mixed.trr"
    source.write_bytes(b"".join(_selection_records()))
    output = tmp_path / "selected.trr"
    atoms = [11, 0] if select_atoms else "all"
    msm.convert(source, to_form=output, atom_indices=atoms, structure_indices=[1, 0, 1])
    checked = _run_gromacs(executable, "check", output)
    counts = dict(
        (name, int(count))
        for name, count in _COUNT.findall(checked.stdout + checked.stderr)
    )
    assert counts == {"Coords": 3, "Velocities": 1, "Forces": 1, "Box": 3}
    dumped = _run_gromacs(executable, "dump", output)
    frames = _FRAME.split(dumped.stdout)[1:]
    assert len(frames) == 3
    coords = np.arange(36, dtype=float).reshape(12, 3) / 8
    coords[0, 2] = -0.0
    if select_atoms:
        coords = coords[atoms]
    for frame, source_index in zip(frames, [1, 0, 1], strict=True):
        count, step, time = _FRAME_FIELDS.search(frame).groups()
        assert (int(count), int(step), float(time)) == (
            len(coords),
            [-5, 80][source_index],
            [0.125, 0.25][source_index],
        )
        expected = {
            "x": coords + 1 / 33 if source_index else coords,
            "box": [[6.0, 0.0, 0.0], [0.25, 5.0, 0.0], [-0.5, 0.125, 4.0]],
        }
        if source_index == 0:
            expected["v"] = -coords / 2
            expected["f"] = coords + 2
        seen = _VECTOR.findall(frame)
        assert {name for name, _, _ in seen} == set(expected)
        for name, values in expected.items():
            observed = [
                [float(value) for value in row.split(",")]
                for field, _, row in seen
                if field == name
            ]
            np.testing.assert_allclose(observed, values, rtol=5e-6, atol=1e-8)
