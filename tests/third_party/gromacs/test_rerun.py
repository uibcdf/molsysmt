"""Check the prepared GROMACS replay boundary and its mapped force axis."""

import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from devtools.scripts.replay_gromacs_cpu_reference_20261220 import (
    _BOX,
    _MDP,
    _NAMES,
    _XYZ,
    _topology,
    _write_g96,
)
from molsysmt.third_party.gromacs._rerun import evaluate_tpr


@pytest.mark.parametrize("mapping", [[0, 0], [0.0, 1.0], [0, 2], []])
def test_rerun_rejects_an_invalid_atom_correspondence(tmp_path, mapping):
    tpr = tmp_path / "model.tpr"
    snapshot = tmp_path / "snapshot.g96"
    tpr.touch()
    snapshot.touch()
    with pytest.raises(ValueError, match="complete integer permutation"):
        evaluate_tpr(sys.executable, tpr, snapshot, mapping, timeout_seconds=10)


def test_rerun_rejects_a_second_structure(tmp_path):
    tpr = tmp_path / "model.tpr"
    snapshot = tmp_path / "snapshot.g96"
    tpr.touch()
    snapshot.write_text("POSITION\nEND\nPOSITIONRED\nEND\n")
    with pytest.raises(ValueError, match="exactly one G96 structure"):
        evaluate_tpr(sys.executable, tpr, snapshot, [0], timeout_seconds=10)


def test_compiled_model_runs_with_other_providers_blocked(tmp_path):
    executable = os.environ.get("MOLSYSMT_TEST_GMX")
    if executable is None:
        pytest.skip("Set MOLSYSMT_TEST_GMX to the GROMACS thread-MPI executable.")
    mdp = tmp_path / "model.mdp"
    tpr = tmp_path / "model.tpr"
    top = tmp_path / "model.top"
    snapshot = tmp_path / "snapshot.g96"
    xyz = np.rint(np.concatenate((_XYZ, _XYZ + [0.52, 0.18, 0.07])) * 512) / 512
    labels = [(group, "CHK", name) for group in (1, 2) for name in _NAMES]
    mdp.write_text(_MDP)
    top.write_text(_topology())
    _write_g96(snapshot, xyz, labels, _BOX)
    subprocess.run(
        [
            str(Path(executable).resolve(strict=True)),
            "grompp",
            "-f",
            mdp.name,
            "-c",
            snapshot.name,
            "-p",
            top.name,
            "-o",
            tpr.name,
        ],
        cwd=tmp_path,
        check=True,
        capture_output=True,
        text=True,
        timeout=15,
    )
    # Import blocking must happen in a clean process because test collection
    # can load other molecular providers for its own fixtures.
    source = """
import json
import sys
from importlib.abc import MetaPathFinder

import numpy as np

blocked = {'parmed', 'openmm', 'mdtraj'}
assert not blocked.intersection(sys.modules)
class BlockOtherProviders(MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.partition('.')[0] in blocked:
            raise ImportError(fullname)

sys.meta_path.insert(0, BlockOtherProviders())
from molsysmt.third_party.gromacs._rerun import evaluate_tpr
identity = evaluate_tpr(*sys.argv[1:], list(range(8)), timeout_seconds=20)
mapping = [7, 1, 4, 6, 3, 5, 2, 0]
mapped = evaluate_tpr(*sys.argv[1:], mapping, timeout_seconds=20)
assert not blocked.intersection(sys.modules)
assert mapped['potential_energy_kj_mol'] == identity['potential_energy_kj_mol']
assert mapped['report']['source_atom_map_sha256'] != identity['report']['source_atom_map_sha256']
assert mapped['report']['tpr_sha256'] == identity['report']['tpr_sha256']
assert mapped['report']['snapshot_sha256'] == identity['report']['snapshot_sha256']
assert mapped['particle_to_source'][mapping].tolist() == list(range(8))
assert abs(identity['forces_kj_mol_nm']).max() > 1.0
np.testing.assert_allclose(mapped['forces_kj_mol_nm'], identity['forces_kj_mol_nm'][:, mapping],
                           atol=1e-10, rtol=0)
print(json.dumps(mapped['coordinates_nm'].tolist()))
"""
    result = subprocess.run(
        [
            sys.executable,
            "-B",
            "-c",
            source,
            str(Path(executable).resolve()),
            str(tpr),
            str(snapshot),
        ],
        check=True,
        capture_output=True,
        text=True,
        timeout=45,
    )
    np.testing.assert_allclose(
        json.loads(result.stdout),
        xyz[None, [7, 1, 4, 6, 3, 5, 2, 0]],
        atol=0.51e-9,
        rtol=0,
    )
