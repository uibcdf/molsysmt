"""Measure the resident output and projected coordinate blocks on two small H5MSM files."""

import argparse
import hashlib
import json
import os
import platform
import resource
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
CHUNK = 8
BUDGET = 4 * 1024**2
N_GROUPS = 16


def make_input(path, n_structures):
    import numpy as np

    import molsysmt as msm
    from molsysmt.native import Structures

    xyz = np.array([[0.0, 1.0, 0.0], [0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [1.0, 1.0, 1.0]])
    atoms = np.concatenate([xyz + [2 * i, 0, 0] for i in range(N_GROUPS)])
    trajectory = np.repeat(atoms[None], n_structures, axis=0)
    msm.convert(
        Structures(coordinates=msm.pyunitwizard.quantity(trajectory, "nm")),
        to_form=path,
    )


def measure(path, width):
    import numpy as np

    import molsysmt as msm
    from molsysmt import _rust
    from molsysmt import pyunitwizard as puw

    indices = np.arange(N_GROUPS * 4).reshape(-1, 4)[:, :width]
    if width == 3:
        operation = msm.structure.get_angles
        arguments = {"triplets": indices}
        expected = np.pi / 2
    else:
        operation = msm.structure.get_dihedral_angles
        arguments = {"dihedral_quartets": indices}
        expected = np.pi / 4
    with msm.configure.context(
        heavy_mode="force", chunk_size=CHUNK, max_ram_usage=BUDGET
    ):
        control = operation(path, use_gpu=False, structure_indices=[0], **arguments)
        np.testing.assert_allclose(puw.get_value(control, to_unit="radians"), expected)
        before = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        seconds = []
        for _ in range(3):
            start = perf_counter()
            answer = operation(path, use_gpu=False, **arguments)
            seconds.append(perf_counter() - start)
            result = puw.get_value(answer, to_unit="radians")
            np.testing.assert_allclose(result, expected, atol=1e-12, rtol=0)
            n_structures, n_bytes = len(result), result.nbytes
            del result, answer
    return dict(
        width=width,
        structures=n_structures,
        seconds=seconds,
        output_bytes=n_bytes,
        projected_coordinate_bytes_per_block=CHUNK * indices.size * 3 * 8,
        peak_rss_before_kib=before,
        peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        extension_sha256=hashlib.sha256(Path(_rust.__file__).read_bytes()).hexdigest(),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path)
    parser.add_argument("--width", type=int, choices=(3, 4))
    args = parser.parse_args()
    if args.input:
        print(json.dumps(measure(args.input, args.width)))
        return
    threads = {
        name: "1"
        for name in (
            "OPENBLAS_NUM_THREADS",
            "OMP_NUM_THREADS",
            "MKL_NUM_THREADS",
            "RAYON_NUM_THREADS",
        )
    }
    cases = []
    with TemporaryDirectory() as temporary:
        for count in (64, 512):
            path = Path(temporary) / f"angles-{count}.h5msm"
            make_input(path, count)
            for width in (3, 4):
                data = subprocess.check_output(
                    [
                        sys.executable,
                        __file__,
                        "--input",
                        str(path),
                        "--width",
                        str(width),
                    ],
                    text=True,
                    env={**os.environ, **threads},
                )
                cases.append(json.loads(data))
    print(
        json.dumps(
            dict(
                python=platform.python_version(),
                system=platform.system(),
                machine=platform.machine(),
                chunk_size=CHUNK,
                budget_bytes=BUDGET,
                groups=N_GROUPS,
                cases=cases,
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
