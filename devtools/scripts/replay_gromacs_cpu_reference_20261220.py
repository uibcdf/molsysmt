"""Compare one explicit GROMACS potential with OpenMM Reference on CPU."""

import argparse
import json
import os
import platform
import re
import subprocess
from hashlib import file_digest, sha256
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

_NAMES = ("C1", "N1", "O1", "H1")
_MASSES = (12.011, 14.007, 15.999, 1.008)
_CHARGES = (0.15, 0.25, -0.25, -0.15)
_SIGMAS = (0.340, 0.325, 0.296, 0.250)
_EPSILONS = (0.420, 0.710, 0.880, 0.120)
_BONDS = ((0, 1, 0.145, 135000.0), (1, 2, 0.124, 210000.0), (2, 3, 0.096, 200000.0))
_FUDGE_QQ = 0.8333333333
_FUDGE_LJ = 0.5
_XYZ = np.array(
    [
        [1.250, 1.250, 1.250],
        [1.398, 1.254, 1.249],
        [1.490, 1.337, 1.251],
        [1.545, 1.392, 1.305],
    ]
)
_BOX = 4.0
_CUTOFF = 1.0
_MDP = """integrator = md
nsteps = 0
dt = 0.001
pbc = xyz
cutoff-scheme = Verlet
nstlist = 1
verlet-buffer-tolerance = -1
rlist = 1.2
coulombtype = Cut-off
coulomb-modifier = None
rcoulomb = 1.0
vdwtype = Cut-off
vdw-modifier = None
rvdw = 1.0
DispCorr = no
constraints = none
comm-mode = None
tcoupl = no
pcoupl = no
nstcalcenergy = 1
nstenergy = 1
nstxout = 1
nstfout = 1
"""
_ENERGY_TERMS = ("Bond", "LJ-14", "Coulomb-14", "LJ-(SR)", "Coulomb-(SR)", "Potential")


def _topology():
    lines = ["[ defaults ]", f"1 2 yes {_FUDGE_LJ} {_FUDGE_QQ}", "", "[ atomtypes ]"]
    for name, number, mass, sigma, epsilon in zip(
        _NAMES, (6, 7, 8, 1), _MASSES, _SIGMAS, _EPSILONS, strict=True
    ):
        lines.append(f"{name} {number} {mass} 0.0 A {sigma} {epsilon}")
    lines.extend(["", "[ moleculetype ]", "CHK 3", "", "[ atoms ]"])
    for index, (name, charge, mass) in enumerate(
        zip(_NAMES, _CHARGES, _MASSES, strict=True), 1
    ):
        lines.append(f"{index} {name} 1 CHK {name} 1 {charge} {mass}")
    lines.extend(["", "[ bonds ]"])
    lines.extend(f"{i + 1} {j + 1} 1 {length} {fc}" for i, j, length, fc in _BONDS)
    lines.extend(
        [
            "",
            "[ pairs ]",
            "1 4 1",
            "",
            "[ system ]",
            "CPU comparison",
            "",
            "[ molecules ]",
            "CHK 2",
            "",
        ]
    )
    return "\n".join(lines)


def _write_g96(path, xyz, labels, box_length):
    lines = ["TITLE", "Deterministic CPU comparison", "END", "POSITION"]
    for index, ((group_id, group_name, name), (x, y, z)) in enumerate(
        zip(labels, xyz, strict=True), 1
    ):
        lines.append(
            f"{group_id:5d} {group_name:<5s} {name:5s} {index:6d}"
            f"{x:15.9f}{y:15.9f}{z:15.9f}"
        )
    lines.extend(["END", "BOX", f"{box_length:15.9f}" * 3, "END", ""])
    path.write_text("\n".join(lines))


def _one_row(path, width):
    data = np.loadtxt(path, ndmin=2, comments=("#", "@"))
    assert data.shape == (1, width + 1), (path, data.shape)
    assert np.isfinite(data).all() and data[0, 0] == 0.0
    return data[0, 1:]


def _gromacs(
    executable,
    work,
    xyz,
    *,
    mdp=_MDP,
    topology=None,
    labels=None,
    box_length=_BOX,
    energy_terms=_ENERGY_TERMS,
    pme_cpu=False,
):
    from mdtraj.formats import TRRTrajectoryFile

    env = dict(
        os.environ, OMP_NUM_THREADS="1", GMX_MAXBACKUP="-1", CUDA_VISIBLE_DEVICES=""
    )
    commands = []

    def run(*parts, stdin=None):
        commands.append(parts)
        outcome = subprocess.run(
            [str(executable), *parts],
            cwd=work,
            env=env,
            input=stdin,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=25,
        )
        if outcome.returncode:
            raise RuntimeError(f"GROMACS {parts[0]} failed\n{outcome.stdout}")
        return outcome.stdout

    fields = {
        "GROMACS version": "version",
        "Precision": "precision",
        "MPI library": "mpi",
        "GPU support": "build_gpu_support",
        "SIMD instructions": "simd",
    }
    build = {}
    for line in run("--version").splitlines():
        field, _, entry = line.partition(":")
        if field in fields:
            build[fields[field]] = entry.strip()
    assert build["precision"] in ("mixed", "double") and build["mpi"] == "thread_mpi", (
        build
    )
    if labels is None:
        labels = [(group_id, "CHK", name) for group_id in (1, 2) for name in _NAMES]
    (work / "control.mdp").write_text(mdp)
    (work / "control.top").write_text(_topology() if topology is None else topology)
    _write_g96(work / "control.g96", xyz, labels, box_length)
    run(
        "grompp",
        "-f",
        "control.mdp",
        "-c",
        "control.g96",
        "-p",
        "control.top",
        "-o",
        "control.tpr",
    )
    run(
        "mdrun",
        "-s",
        "control.tpr",
        "-rerun",
        "control.g96",
        "-deffnm",
        "run",
        "-ntmpi",
        "1",
        "-ntomp",
        "1",
        "-nb",
        "cpu",
        "-bonded",
        "cpu",
        "-update",
        "cpu",
        *(("-pme", "cpu", "-notunepme") if pme_cpu else ()),
    )
    run_log = (work / "run.log").read_text()
    assert "Using 1 MPI thread" in run_log and "Using 1 OpenMP thread" in run_log
    run(
        "traj",
        "-s",
        "control.tpr",
        "-f",
        "run.trr",
        "-of",
        "forces.xvg",
        "-fp",
        "-xvg",
        "none",
        "-nopbc",
        stdin="0\n",
    )
    run(
        "energy",
        "-f",
        "run.edr",
        "-o",
        "energy.xvg",
        "-xvg",
        "xmgrace",
        stdin="\n".join((*energy_terms, "0", "")),
    )
    energy = work / "energy.xvg"
    terms = [
        label.replace(" ", "-")
        for _, label in re.findall(
            r'^@\s+s(\d+)\s+legend\s+"([^"]+)"', energy.read_text(), re.M
        )
    ]
    assert set(terms) == set(energy_terms), terms
    energies = dict(zip(terms, _one_row(energy, len(energy_terms)), strict=True))
    np.testing.assert_allclose(
        sum(value for term, value in energies.items() if term != "Potential"),
        energies["Potential"],
        atol=5e-6,
        rtol=0,
    )
    with TRRTrajectoryFile(str(work / "run.trr")) as trajectory:
        positions, _, _, box, _ = trajectory.read()
    np.testing.assert_array_equal(positions, xyz[None])
    np.testing.assert_array_equal(box, (box_length * np.eye(3))[None])
    result = dict(
        **build,
        commands=commands,
        xyz=positions[0],
        forces=_one_row(work / "forces.xvg", xyz.size).reshape(xyz.shape),
        energies=energies,
    )
    if pme_cpu:
        result["tpr_dump"] = run("dump", "-s", "control.tpr")
        result["run_log"] = run_log
    return result


def _openmm_reference(xyz):
    import openmm
    from openmm import unit

    system = openmm.System()
    harmonic = openmm.HarmonicBondForce()
    nonbonded = openmm.NonbondedForce()
    harmonic.setForceGroup(1)
    nonbonded.setNonbondedMethod(openmm.NonbondedForce.NoCutoff)
    for offset in (0, 4):
        for mass, charge, sigma, epsilon in zip(
            _MASSES, _CHARGES, _SIGMAS, _EPSILONS, strict=True
        ):
            system.addParticle(mass)
            nonbonded.addParticle(charge, sigma, epsilon)
        for i, j, length, fc in _BONDS:
            harmonic.addBond(i + offset, j + offset, length, fc)
        for i in range(4):
            for j in range(i + 1, 4):
                if (i, j) == (0, 3):
                    nonbonded.addException(
                        i + offset,
                        j + offset,
                        _CHARGES[i] * _CHARGES[j] * _FUDGE_QQ,
                        (_SIGMAS[i] + _SIGMAS[j]) * 0.5,
                        (_EPSILONS[i] * _EPSILONS[j]) ** 0.5 * _FUDGE_LJ,
                    )
                else:
                    nonbonded.addException(i + offset, j + offset, 0.0, 1.0, 0.0)
    system.addForce(harmonic)
    system.addForce(nonbonded)
    integrator = openmm.VerletIntegrator(0.001)
    context = openmm.Context(
        system, integrator, openmm.Platform.getPlatformByName("Reference")
    )
    context.setPositions(unit.Quantity(xyz, unit.nanometer))
    state = context.getState(getEnergy=True, getForces=True)
    bond = context.getState(getEnergy=True, groups={1}).getPotentialEnergy()
    return dict(
        version=openmm.__version__,
        potential_kj_mol=state.getPotentialEnergy().value_in_unit(
            unit.kilojoule_per_mole
        ),
        bond_kj_mol=bond.value_in_unit(unit.kilojoule_per_mole),
        forces=state.getForces(asNumpy=True).value_in_unit(
            unit.kilojoule_per_mole / unit.nanometer
        ),
    )


def main():
    if not __debug__:
        raise SystemExit("Run the control with assertions enabled.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--gmx", type=Path, required=True, help="Path to the GROMACS executable."
    )
    args = parser.parse_args()
    gmx = args.gmx.resolve(strict=True)
    xyz = np.vstack((_XYZ, _XYZ + np.array([0.10, 0.55, 0.37])))
    # Multiples of 1/512 nm are exact both in binary32 and in G96's nine decimals.
    xyz = np.rint(xyz * 512.0) / 512.0
    # With both copies away from the boundaries and all distances below the
    # cutoff, the unshifted GROMACS terms agree with a finite OpenMM model.
    assert (xyz > _CUTOFF).all() and (xyz < _BOX - _CUTOFF).all()
    assert np.linalg.norm(xyz[:, None, :] - xyz[None, :, :], axis=-1).max() < _CUTOFF
    with TemporaryDirectory(prefix="molsysmt-gromacs-reference-") as temp:
        work = Path(temp)
        actual = _gromacs(gmx, work, xyz)
        reference = _openmm_reference(xyz)
        input_sha256 = {
            name: sha256((work / name).read_bytes()).hexdigest()
            for name in ("control.mdp", "control.top", "control.g96")
        }
    measured = actual.pop("forces")
    expected = reference.pop("forces")
    measured_xyz = actual.pop("xyz")
    energy_error = abs(actual["energies"]["Potential"] - reference["potential_kj_mol"])
    bond_error = abs(actual["energies"]["Bond"] - reference["bond_kj_mol"])
    force_error = float(np.abs(measured - expected).max())
    tolerance = {"energy_kj_mol": 2e-4, "force_kj_mol_nm": 2e-3}
    assert max(energy_error, bond_error) <= tolerance["energy_kj_mol"], (
        energy_error,
        bond_error,
    )
    assert force_error <= tolerance["force_kj_mol_nm"], force_error
    with gmx.open("rb") as file:
        executable_sha256 = file_digest(file, "sha256").hexdigest()
    print(
        json.dumps(
            dict(
                platform=f"{platform.system()} {platform.machine()}",
                python=platform.python_version(),
                cpu_threads=1,
                gromacs_executable_sha256=executable_sha256,
                gromacs=actual,
                openmm_reference=reference,
                input_sha256=input_sha256,
                n_atoms=len(xyz),
                comparison_tolerance=tolerance,
                position_error_nm=float(np.abs(measured_xyz - xyz).max()),
                energy_error_kj_mol=energy_error,
                bond_error_kj_mol=bond_error,
                max_cartesian_force_error_kj_mol_nm=force_error,
                gromacs_forces_kj_mol_nm=measured.tolist(),
                reference_forces_kj_mol_nm=expected.tolist(),
            ),
            indent=2,
            allow_nan=False,
        )
    )


if __name__ == "__main__":
    main()
