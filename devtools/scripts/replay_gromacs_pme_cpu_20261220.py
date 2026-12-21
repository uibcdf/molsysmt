"""Compare CPU PME in GROMACS and OpenMM against an explicit Ewald sum."""

import argparse
import json
import re
from hashlib import file_digest
from itertools import combinations
from math import erfc, exp, fsum, pi, sqrt
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from .replay_gromacs_cpu_reference_20261220 import _BOX, _CUTOFF, _MDP, _gromacs
from .replay_gromacs_periodic_cutoff_20261220 import (
    _CHARGES,
    _K_COULOMB,
    _LABELS,
    _XYZ,
    _topology,
)

# Keep coordinates exact in G96 and TRR while sampling varied mesh phases.
_POSITIONS = (
    _XYZ
    + np.array(
        [
            [7, -13, 9],
            [11, 3, -5],
            [-3, 17, 5],
            [13, -1, 7],
            [9, 15, -11],
            [3, -7, -9],
        ]
    )
    / 512
)
_ORDER = 5
_EWALD_RTOL = 1e-5
_MESH_SIZES = (32, 64, 128)
_TERMS = ("LJ-(SR)", "Coulomb-(SR)", "Coul.-recip.", "Potential")
_CROSS_TOL = {"energy_kj_mol": 3e-6, "force_component_kj_mol_nm": 2e-5}
_EWALD_TOL = {"energy_kj_mol": 5e-5, "force_component_kj_mol_nm": 5e-4}


def _mdp(mesh_size):
    return _MDP.replace("coulombtype = Cut-off", "coulombtype = PME") + (
        f"pme-order = {_ORDER}\n"
        f"fourier-nx = {mesh_size}\nfourier-ny = {mesh_size}\nfourier-nz = {mesh_size}\n"
        f"ewald-rtol = {_EWALD_RTOL}\newald-geometry = 3d\nepsilon-surface = 0\n"
    )


def _read_pme_settings(result, mesh_size):
    fields = dict(
        re.findall(r"^\s*([\w-]+)\s*=\s*([^\n]+?)\s*$", result["tpr_dump"], re.M)
    )
    expected = {
        "coulombtype": "PME",
        "coulomb-modifier": "None",
        "rcoulomb": _CUTOFF,
        "pme-order": _ORDER,
        "ewald-rtol": _EWALD_RTOL,
        "ewald-geometry": "3d",
        "epsilon-surface": 0,
        "epsilon-r": 1,
    }
    settings = {field: type(value)(fields[field]) for field, value in expected.items()}
    assert settings == expected, settings
    mesh = [int(fields["fourier-n" + axis]) for axis in "xyz"]
    assert mesh == [mesh_size] * 3, mesh
    width = re.search(
        r"Gaussian width \(1/beta\) of ([\d.eE+-]+) nm for Ewald", result["run_log"]
    )
    assert width is not None, result["run_log"]
    return {**settings, "mesh": mesh, "gaussian_width_nm_from_log": width[1]}


def _splitting_coefficient(cutoff, relative_tolerance):
    lower, upper = 0.0, 10.0
    assert erfc(upper) < relative_tolerance < erfc(lower)
    for _ in range(60):
        midpoint = (lower + upper) / 2
        if erfc(midpoint) > relative_tolerance:
            lower = midpoint
        else:
            upper = midpoint
    return (lower + upper) / (2 * cutoff)


def _explicit_ewald(alpha, max_mode):
    charges = np.array(_CHARGES)
    direct = 0.0
    direct_forces = np.zeros_like(_POSITIONS)
    for i, j in combinations(range(len(charges)), 2):
        delta = _POSITIONS[j] - _POSITIONS[i]
        delta -= _BOX * np.rint(delta / _BOX)
        distance = float(np.linalg.norm(delta))
        if distance >= _CUTOFF:
            continue
        scaled_distance = alpha * distance
        product = _K_COULOMB * charges[i] * charges[j]
        screening = erfc(scaled_distance)
        direct += product * screening / distance
        gradient = screening + 2 * scaled_distance * exp(-(scaled_distance**2)) / sqrt(
            pi
        )
        pair_force = -product * gradient * delta / distance**3
        direct_forces[i] += pair_force
        direct_forces[j] -= pair_force
    # Match the real-space cutoff and evaluate the reciprocal sum without a mesh.
    axes = np.arange(-max_mode, max_mode + 1)
    modes = np.stack(np.meshgrid(axes, axes, axes, indexing="ij"), axis=-1).reshape(
        -1, 3
    )
    wavevector = modes[np.any(modes != 0, axis=1)] / _BOX
    squared = np.sum(wavevector**2, axis=1)
    prefactor = _K_COULOMB / (2 * pi * _BOX**3)
    weights = prefactor * np.exp(-(pi**2) * squared / alpha**2) / squared
    phase = np.exp(2j * pi * (_POSITIONS @ wavevector.T))
    density = charges @ phase
    reciprocal = float(weights @ np.abs(density) ** 2)
    reciprocal_forces = (
        4
        * pi
        * charges[:, None]
        * (((phase * density.conj()).imag * weights) @ wavevector)
    )
    self_energy = -_K_COULOMB * alpha / sqrt(pi) * float(charges @ charges)
    return {
        "direct_kj_mol": direct,
        "reciprocal_kj_mol": reciprocal,
        "self_kj_mol": self_energy,
        "total_kj_mol": direct + reciprocal + self_energy,
        "total_forces_kj_mol_nm": direct_forces + reciprocal_forces,
    }


def _openmm_pme(alpha, mesh):
    import openmm as mm
    from openmm import unit

    system = mm.System()
    system.setDefaultPeriodicBoxVectors(*(mm.Vec3(*row) for row in _BOX * np.eye(3)))
    force = mm.NonbondedForce()
    force.setNonbondedMethod(force.PME)
    force.setCutoffDistance(_CUTOFF)
    force.setPMEParameters(alpha, *mesh)
    force.setUseDispersionCorrection(False)
    force.setReciprocalSpaceForceGroup(1)
    for charge in _CHARGES:
        system.addParticle(12.011)
        force.addParticle(charge, 1.0, 0.0)
    system.addForce(force)
    integrator = mm.VerletIntegrator(0.001)
    context = mm.Context(system, integrator, mm.Platform.getPlatformByName("Reference"))
    context.setPositions(_POSITIONS)
    actual_alpha, *actual_mesh = force.getPMEParametersInContext(context)
    assert actual_mesh == mesh and actual_alpha == alpha, (actual_alpha, actual_mesh)
    energies = {}
    for group, term in ((0, "direct"), (1, "reciprocal_and_self")):
        state = context.getState(energy=True, groups={group})
        energies[f"{term}_kj_mol"] = state.getPotentialEnergy().value_in_unit(
            unit.kilojoule_per_mole
        )
    total = context.getState(energy=True, forces=True)
    return {
        "version": mm.__version__,
        "alpha_inverse_nm": actual_alpha,
        "mesh": actual_mesh,
        **energies,
        "total_kj_mol": total.getPotentialEnergy().value_in_unit(
            unit.kilojoule_per_mole
        ),
        "total_forces_kj_mol_nm": total.getForces(asNumpy=True).value_in_unit(
            unit.kilojoule_per_mole / unit.nanometer
        ),
    }


def _difference(measured, reference):
    return {
        "energy_kj_mol": abs(measured["total_kj_mol"] - reference["total_kj_mol"]),
        "force_component_kj_mol_nm": float(
            np.abs(
                measured["total_forces_kj_mol_nm"] - reference["total_forces_kj_mol_nm"]
            ).max()
        ),
    }


def _compare_mesh(executable, work, mesh_size, ewald):
    result = _gromacs(
        executable,
        work,
        _POSITIONS,
        mdp=_mdp(mesh_size),
        topology=_topology(True, False),
        labels=_LABELS,
        energy_terms=_TERMS,
        pme_cpu=True,
    )
    assert result["precision"] == "double", result["precision"]
    settings = _read_pme_settings(result, mesh_size)
    alpha = _splitting_coefficient(settings["rcoulomb"], settings["ewald-rtol"])
    width = settings["gaussian_width_nm_from_log"]
    # GROMACS logs the width with six significant figures.
    assert format(1 / alpha, ".6g") == width, (1 / alpha, width)
    assert result["energies"]["LJ-(SR)"] == 0.0
    measured = {
        "settings": {**settings, "alpha_inverse_nm": alpha},
        "reported_energies_kj_mol": result["energies"],
        "total_kj_mol": result["energies"]["Potential"],
        "total_forces_kj_mol_nm": result["forces"],
    }
    reference = _openmm_pme(alpha, settings["mesh"])
    sr = measured["reported_energies_kj_mol"]["Coulomb-(SR)"]
    recip = measured["reported_energies_kj_mol"]["Coul.-recip."]
    measured["direct_kj_mol"] = sr - ewald["self_kj_mol"]
    measured["reciprocal_and_self_kj_mol"] = recip + ewald["self_kj_mol"]
    np.testing.assert_allclose(
        measured["direct_kj_mol"], reference["direct_kj_mol"], atol=2e-6, rtol=0
    )
    np.testing.assert_allclose(
        measured["reciprocal_and_self_kj_mol"],
        reference["reciprocal_and_self_kj_mol"],
        atol=_CROSS_TOL["energy_kj_mol"],
        rtol=0,
    )
    errors = {
        "gromacs_vs_openmm": _difference(measured, reference),
        "gromacs_vs_ewald": _difference(measured, ewald),
        "openmm_vs_ewald": _difference(reference, ewald),
    }
    for key, limit in _CROSS_TOL.items():
        assert errors["gromacs_vs_openmm"][key] <= limit, (mesh_size, key, errors)
    return {
        "gromacs": measured,
        "openmm": reference,
        "errors": errors,
        "input_sha256": {
            name: _digest(work / name)
            for name in ("control.mdp", "control.top", "control.g96")
        },
    }, result


def _digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--gmx", required=True, type=Path, help="Path to double-precision gmx"
    )
    args = parser.parse_args()
    executable = args.gmx.resolve(strict=True)
    assert abs(fsum(_CHARGES)) < 1e-14
    alpha = _splitting_coefficient(_CUTOFF, _EWALD_RTOL)
    modes = (24, 28)
    ewald = _explicit_ewald(alpha, modes[1])
    convergence = _difference(_explicit_ewald(alpha, modes[0]), ewald)
    assert max(convergence.values()) < 1e-10, convergence
    rows = {}
    with TemporaryDirectory(prefix="molsysmt-gmx-pme-replay-") as tmp:
        for mesh_size in _MESH_SIZES:
            work = Path(tmp) / str(mesh_size)
            work.mkdir()
            rows[mesh_size], gromacs = _compare_mesh(executable, work, mesh_size, ewald)
    for comparison in ("gromacs_vs_ewald", "openmm_vs_ewald"):
        for key, limit in _EWALD_TOL.items():
            errors = [rows[size]["errors"][comparison][key] for size in _MESH_SIZES]
            assert errors[-1] <= limit, (comparison, key, errors)
            assert all(fine < coarse for coarse, fine in zip(errors, errors[1:])), (
                comparison,
                key,
                errors,
            )
    output = {
        "gromacs": {
            key: gromacs[key] for key in ("version", "precision", "simd", "commands")
        },
        "openmm_platform": "Reference",
        "cpu_threads": 1,
        "box_length_nm": _BOX,
        "positions_nm": _POSITIONS.tolist(),
        "charges_e": _CHARGES,
        "direct_cutoff_nm": _CUTOFF,
        "neighbor_list_nm": 1.2,
        "exact_trr_position_and_box_readback": True,
        "mesh_comparisons": rows,
        "explicit_ewald": ewald,
        "explicit_ewald_max_modes": modes,
        "explicit_ewald_convergence": convergence,
        "cross_engine_tolerances": _CROSS_TOL,
        "fine_mesh_vs_explicit_ewald_tolerances": _EWALD_TOL,
    }
    print(
        json.dumps(
            output, indent=2, allow_nan=False, default=lambda value: value.tolist()
        )
    )


if __name__ == "__main__":
    main()
