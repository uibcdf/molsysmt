"""Check XTC interchange and compare warm standalone reader throughput."""

import argparse
import json
import os
import platform
import struct
import subprocess
import sys
from hashlib import file_digest
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter

import numpy as np

_BACKENDS = ("molly", "xdrfile", "mdtraj")
_ATOL_NM = 2e-6


def _index(path):
    """Scan frame boundaries in the two XTC layouts, with size checks."""
    offsets = []
    size = path.stat().st_size
    n_atoms = None
    with path.open("rb") as stream:
        while (offset := stream.tell()) < size:
            header = stream.read(56)
            if len(header) != 56:
                raise ValueError("Truncated XTC header")
            magic, count = struct.unpack_from(">ii", header)
            (x_count,) = struct.unpack_from(">i", header, 52)
            if magic not in (1995, 2023) or count <= 0 or count != x_count:
                raise ValueError("Invalid XTC frame header")
            if n_atoms not in (None, count):
                raise ValueError("XTC atom count changed")
            n_atoms = count
            offsets.append(offset)
            if count <= 9:
                length = 12 * count
            else:
                stream.seek(32, os.SEEK_CUR)
                field = struct.Struct(">q" if magic == 2023 else ">i")
                raw = stream.read(field.size)
                if len(raw) != field.size:
                    raise ValueError("Truncated XTC compressed-length field")
                (length,) = field.unpack(raw)
                if length <= 0:
                    raise ValueError("Invalid XTC compressed length")
                length = (length + 3) & ~3
            if stream.tell() + length > size:
                raise ValueError("Truncated XTC payload")
            stream.seek(length, os.SEEK_CUR)
    if not offsets:
        raise ValueError("Empty XTC input")
    return n_atoms, offsets


def _sha256(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def _mdtraj_sample(path, indices):
    from mdtraj.formats import XTCTrajectoryFile

    with XTCTrajectoryFile(str(path)) as trajectory:
        values = []
        for index in indices:
            trajectory.seek(index)
            row = trajectory.read(n_frames=1)
            if row[0].shape[0] != 1:
                raise ValueError("Expected an XTC structure")
            values.append(row)
    return tuple(np.concatenate(column) for column in zip(*values, strict=True))


def _mdtraj_timing(path, mode, selection):
    from mdtraj.formats import XTCTrajectoryFile

    checksum = 0.0
    with XTCTrajectoryFile(str(path)) as trajectory:
        if mode == "seq":
            count = int(selection)
            start = perf_counter()
            for offset in range(0, count, 16):
                length = min(count - offset, 16)
                xyz, _, _, _ = trajectory.read(n_frames=length)
                assert len(xyz) == length
                checksum += float(np.sum(xyz[:, 0, 0], dtype=np.float64))
        else:
            indices = [int(value) for value in selection.split(",")]
            count = len(indices)
            _ = len(trajectory)
            start = perf_counter()
            for index in indices:
                trajectory.seek(index)
                xyz, _, _, _ = trajectory.read(n_frames=1)
                assert len(xyz) == 1
                checksum += float(xyz[0, 0, 0])
        seconds = perf_counter() - start
    print(count, seconds, checksum)


def _dump(probe, backend, path, count, offsets):
    outcome = subprocess.run(
        [
            str(probe),
            backend,
            str(path),
            str(count),
            "dump",
            ",".join(map(str, offsets)),
        ],
        capture_output=True,
        timeout=20,
    )
    if outcome.returncode:
        return None, outcome.stderr.decode("utf-8", errors="replace").strip()
    dtype = np.dtype(
        [
            ("step", "<i4"),
            ("time", "<f4"),
            ("precision", "<f4"),
            ("box", "<f4", (3, 3)),
            ("xyz", "<f4", (count, 3)),
        ]
    )
    values = np.frombuffer(outcome.stdout, dtype=dtype)
    assert values.shape == (len(offsets),)
    return values, None


def _check_decoded(values, expected):
    xyz, times, steps, boxes = expected
    np.testing.assert_array_equal(values["box"], boxes)
    np.testing.assert_array_equal(values["time"], times)
    np.testing.assert_array_equal(values["step"], steps)
    np.testing.assert_allclose(values["xyz"], xyz, rtol=0, atol=_ATOL_NM)
    return {
        "max_coordinate_difference_nm": float(np.abs(values["xyz"] - xyz).max()),
        "box_time_and_step_exact": True,
        "frame_precision_inverse_nm": values["precision"].tolist()
        if xyz.shape[1] > 9 and np.isfinite(values["precision"]).all()
        else None,
    }


def _fixtures(root, original, offsets):
    from mdtraj.formats import XTCTrajectoryFile

    triclinic = root / "triclinic.xtc"
    xyz = np.arange(3 * 31 * 3, dtype=np.float32).reshape(3, 31, 3) / 113
    boxes = np.array(
        [[[4, 0, 0], [0.25, 4.5, 0], [-0.125, 0.375, 5.0]] for _ in range(3)],
        dtype=np.float32,
    )
    with XTCTrajectoryFile(str(triclinic), mode="w") as trajectory:
        trajectory.write(
            xyz,
            time=np.array([0.125, 1.25, 2.5], dtype=np.float32),
            step=np.array([2, 11, 31], dtype=np.int32),
            box=boxes,
        )
    small = root / "small.xtc"
    with XTCTrajectoryFile(str(small), mode="w") as trajectory:
        trajectory.write(xyz[:, :3].copy(), box=boxes)
    first = original.read_bytes()[: offsets[1]]
    assert struct.unpack_from(">i", first)[0] == 1995
    assert len(first) == 92 + ((struct.unpack_from(">i", first, 88)[0] + 3) & ~3)
    extended = root / "extended.xtc"
    extended.write_bytes(
        struct.pack(">i", 2023)
        + first[4:88]
        + struct.pack(">q", struct.unpack_from(">i", first, 88)[0])
        + first[92:]
    )
    truncated = root / "truncated.xtc"
    truncated.write_bytes(first[:-16])
    return triclinic, small, extended, truncated


def _accuracy(probe, original, root, count, offsets):
    triclinic, small, extended, truncated = _fixtures(root, original, offsets)
    selection = [len(offsets) - 1, 0, 5, 5, 1]
    inputs = {
        "classic_repeated_selection": (
            original,
            count,
            [offsets[i] for i in selection],
            _mdtraj_sample(original, selection),
        ),
        "triclinic_repeated_selection": (
            triclinic,
            31,
            [_index(triclinic)[1][i] for i in (2, 0, 2, 1)],
            _mdtraj_sample(triclinic, [2, 0, 2, 1]),
        ),
        "uncompressed_three_atoms": (
            small,
            3,
            [_index(small)[1][i] for i in (1, 0, 1)],
            _mdtraj_sample(small, [1, 0, 1]),
        ),
        "extended_magic_2023": (extended, count, [0], _mdtraj_sample(original, [0])),
        "truncated_payload": (truncated, count, [0], None),
    }
    output = {}
    for key, (path, n_atoms, byte_offsets, expected) in inputs.items():
        rows = {}
        for backend in ("molly", "xdrfile"):
            result, error = _dump(probe, backend, path, n_atoms, byte_offsets)
            if result is None:
                rows[backend] = {"status": "rejected", "reason": error}
            elif expected is None:
                rows[backend] = {"status": "accepted_truncated_payload"}
            else:
                rows[backend] = {
                    "status": "decoded",
                    **_check_decoded(result, expected),
                }
        if key == "extended_magic_2023" or expected is None:
            try:
                observed = _mdtraj_sample(path, [0])
            except (OSError, ValueError, RuntimeError) as error:
                rows["mdtraj"] = {"status": "rejected", "reason": type(error).__name__}
            else:
                if expected is None:
                    rows["mdtraj"] = {"status": "accepted_truncated_payload"}
                else:
                    for observed_value, expected_value in zip(
                        observed, expected, strict=True
                    ):
                        np.testing.assert_allclose(
                            observed_value, expected_value, rtol=0, atol=_ATOL_NM
                        )
                    rows["mdtraj"] = {"status": "decoded"}
        else:
            assert all(
                rows[backend]["status"] == "decoded" for backend in ("molly", "xdrfile")
            ), rows
        output[key] = {"sha256": _sha256(path), "backends": rows}
    assert output["extended_magic_2023"]["backends"]["molly"]["status"] == "decoded"
    assert all(
        result["status"] == "rejected"
        for result in output["truncated_payload"]["backends"].values()
    )
    return output


def _roundtrip(probe, original, first_frame_size, root, n_atoms):
    with original.open("rb") as stream:
        first = stream.read(first_frame_size)
    (input_magic, input_atoms) = struct.unpack_from(">ii", first)
    assert input_magic == 1995 and input_atoms == n_atoms > 9
    source = root / "precision-2500.xtc"
    # Rescale a shipped compressed structure by changing its XTC grid scale.
    source.write_bytes(first[:56] + struct.pack(">f", 2500.0) + first[60:])
    xyz, times, steps, boxes = _mdtraj_sample(source, [0])
    results = {}
    for backend in ("molly", "xdrfile"):
        output = root / f"{backend}-rewritten.xtc"
        subprocess.run(
            [str(probe), backend, str(source), str(n_atoms), "rewrite", str(output)],
            capture_output=True,
            check=True,
            timeout=20,
        )
        n_written, offsets = _index(output)
        assert n_written == n_atoms and offsets == [0]
        written_xyz, written_times, written_steps, written_boxes = _mdtraj_sample(
            output, [0]
        )
        np.testing.assert_array_equal(written_times, times)
        np.testing.assert_array_equal(written_steps, steps)
        np.testing.assert_array_equal(written_boxes, boxes)
        with output.open("rb") as stream:
            stream.seek(56)
            (precision,) = struct.unpack(">f", stream.read(4))
        error = float(np.abs(written_xyz - xyz).max())
        assert error <= 0.5 / precision + _ATOL_NM, (backend, precision, error)
        results[backend] = {
            "precision_inverse_nm": precision,
            "box_time_and_step_exact": True,
            "max_coordinate_difference_nm": error,
            "sha256": _sha256(output),
        }
    assert results["molly"]["precision_inverse_nm"] == 2500.0
    assert results["molly"]["max_coordinate_difference_nm"] == 0.0
    return {
        "input_precision_inverse_nm": 2500.0,
        "input_sha256": _sha256(source),
        "backends": results,
    }


def _timing(probe, original, root, count, base_offsets, copies, repetitions):
    repeated = root / "repeated.xtc"
    block = original.read_bytes()
    with repeated.open("wb") as stream:
        for _ in range(copies):
            stream.write(block)
    total = copies * len(base_offsets)
    indices = [total - 1, 0, 1, total - 1] + np.random.default_rng(617).integers(
        total, size=124
    ).tolist()
    offsets = [
        (i // len(base_offsets)) * len(block) + base_offsets[i % len(base_offsets)]
        for i in indices
    ]
    samples = {}
    for mode in ("seq", "seek"):
        trial = {}
        n_requested = total if mode == "seq" else len(indices)
        checksums = []
        for backend in _BACKENDS:
            selection = (
                str(total)
                if mode == "seq"
                else ",".join(map(str, indices if backend == "mdtraj" else offsets))
            )
            command = (
                [
                    sys.executable,
                    "-B",
                    "-m",
                    "devtools.scripts.replay_xtc_codecs_20261220",
                    "--mdtraj-timing",
                    str(repeated),
                    mode,
                    selection,
                ]
                if backend == "mdtraj"
                else [str(probe), backend, str(repeated), str(count), mode, selection]
            )
            elapsed = []
            resident = []
            stamp = root / "time.txt"
            for iteration in range(repetitions + 1):
                result = subprocess.run(
                    ["/usr/bin/time", "-f", "%M", "-o", str(stamp), *command],
                    text=True,
                    capture_output=True,
                    check=True,
                    timeout=45,
                )
                n_returned, seconds, checksum = result.stdout.split()
                assert int(n_returned) == n_requested
                checksums.append(float(checksum))
                if iteration:
                    elapsed.append(float(seconds))
                    resident.append(int(stamp.read_text().strip()))
            trial[backend] = {
                "seconds": elapsed,
                "median_structures_per_second": n_requested / median(elapsed),
                "max_process_rss_kib": max(resident),
            }
        assert max(checksums) - min(checksums) <= n_requested * _ATOL_NM, checksums
        samples[mode] = {"structures_per_trial": n_requested, "backends": trial}
    return {
        "base_file_copies": copies,
        "structures_in_file": total,
        "bytes": repeated.stat().st_size,
        "sha256": _sha256(repeated),
        "trials": samples,
        "seek_indices": indices,
        "warmup_runs_per_backend": 1,
        "measured_repetitions": repetitions,
    }


def main():
    if sys.argv[1:2] == ["--mdtraj-timing"]:
        _mdtraj_timing(*sys.argv[2:])
        return
    import mdtraj

    import molsysmt as msm
    from molsysmt import pyunitwizard as puw

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--probe", required=True, type=Path)
    parser.add_argument("--copies", type=int, default=24)
    parser.add_argument("--repetitions", type=int, default=3)
    args = parser.parse_args()
    if args.copies < 1 or args.repetitions < 1:
        parser.error("copies and repetitions must be positive")
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    source = Path(msm.systems["rhodopsin"]["md_1u19.xtc"])
    probe = args.probe.resolve(strict=True)
    count, offsets = _index(source)
    selection = [2, 0, 2]
    reference_xyz, reference_time, _, reference_box = _mdtraj_sample(source, selection)
    actual = msm.get(
        str(source),
        coordinates=True,
        time=True,
        box=True,
        structure_indices=selection,
        output_type="dictionary",
    )
    np.testing.assert_array_equal(
        puw.get_value(actual["coordinates"], to_unit="nm"), reference_xyz
    )
    np.testing.assert_array_equal(
        puw.get_value(actual["box"], to_unit="nm"), reference_box
    )
    np.testing.assert_array_equal(
        puw.get_value(actual["time"], to_unit="ps"), reference_time
    )
    with TemporaryDirectory(prefix="molsysmt-xtc-replay-") as temp:
        root = Path(temp)
        result = {
            "platform": f"{platform.system()} {platform.machine()}",
            "python": platform.python_version(),
            "mdtraj": mdtraj.__version__,
            "source_atoms": count,
            "source_structures": len(offsets),
            "source_sha256": _sha256(source),
            "probe_sha256": _sha256(probe),
            "public_io_control": {
                "structure_indices": selection,
                "coordinates_box_and_time_exact": True,
            },
            "fidelity": _accuracy(probe, source, root, count, offsets),
            "write_roundtrip": _roundtrip(probe, source, offsets[1], root, count),
            "performance": _timing(
                probe, source, root, count, offsets, args.copies, args.repetitions
            ),
        }
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
