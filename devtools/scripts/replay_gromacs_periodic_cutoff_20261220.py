"""Compare periodic unshifted cutoff energies and forces in two CPU engines."""

import argparse
import json
import platform
from hashlib import file_digest
from itertools import combinations
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from .replay_gromacs_cpu_reference_20261220 import _BOX, _CUTOFF, _gromacs

_XYZ = np.array(
    [
        [0.25, 0.75, 1.0],
        [3.6875, 0.75, 1.0],
        [1.0, 2.5, 1.0],
        [2.125, 2.5, 1.0],
        [1.0, 0.75, 2.75],
        [1.625, 0.75, 2.75],
    ]
)
_CHARGES = (0.27, -0.32, 0.11, -0.11, -0.17, 0.22)
_SIGMAS = (0.340, 0.325, 0.296, 0.250, 0.315, 0.354)
_EPSILONS = (0.420, 0.710, 0.880, 0.120, 0.565, 0.360)
_LABELS = [(i + 1, f"P{i + 1}", f"P{i + 1}") for i in range(len(_XYZ))]
_K_COULOMB = 138.93545764498225  # kJ mol^-1 nm e^-2
_ENERGY_ATOL = 2e-6
_FORCE_ATOL = 2e-5
_TERM_NAMES = {"coulomb": "Coulomb-(SR)", "lennard_jones": "LJ-(SR)"}


def _topology(with_charge, with_lj):
    atom_types = []
    molecules = []
    names = []
    parameters = zip(_LABELS, _CHARGES, _SIGMAS, _EPSILONS, strict=True)
    for (_, name, _), charge, sigma, epsilon in parameters:
        atom_types.append(
            f"{name} 6 12.011 0.0 A {sigma} {epsilon if with_lj else 0.0}"
        )
        molecules.extend(
            [
                "",
                "[ moleculetype ]",
                f"{name} 1",
                "[ atoms ]",
                f"1 {name} 1 {name} {name} 1 {charge if with_charge else 0.0} 12.011",
            ]
        )
        names.append(f"{name} 1")
    return "\n".join(
        [
            "[ defaults ]",
            "1 2 no 1.0 1.0",
            "",
            "[ atomtypes ]",
            *atom_types,
            *molecules,
            "",
            "[ system ]",
            "Periodic cutoff comparison",
            "",
            "[ molecules ]",
            *names,
            "",
        ]
    )


def _analytical_reference():
    energies = dict.fromkeys(_TERM_NAMES, 0.0)
    forces = {term: np.zeros_like(_XYZ) for term in _TERM_NAMES}
    pairs = []
    for i, j in combinations(range(len(_XYZ)), 2):
        delta = _XYZ[j] - _XYZ[i]
        image = delta - _BOX * np.rint(delta / _BOX)
        distance = float(np.linalg.norm(image))
        if distance >= _CUTOFF:
            continue
        pairs.append([i, j, float(np.linalg.norm(delta)), distance])
        coulomb = _K_COULOMB * _CHARGES[i] * _CHARGES[j] / distance
        sigma = (_SIGMAS[i] + _SIGMAS[j]) / 2
        epsilon = np.sqrt(_EPSILONS[i] * _EPSILONS[j])
        sigma6 = (sigma / distance) ** 6
        energies["coulomb"] += coulomb
        energies["lennard_jones"] += 4 * epsilon * (sigma6**2 - sigma6)
        contributions = {
            "coulomb": -coulomb * image / distance**2,
            "lennard_jones": 24
            * epsilon
            * (sigma6 - 2 * sigma6**2)
            * image
            / distance**2,
        }
        for term, force in contributions.items():
            forces[term][i] += force
            forces[term][j] -= force
    assert pairs == [[0, 1, 3.4375, 0.5625], [4, 5, 0.625, 0.625]], pairs
    return energies, forces, pairs


def _openmm_reference():
    import openmm as mm
    from openmm import unit

    system = mm.System()
    system.setDefaultPeriodicBoxVectors(*(mm.Vec3(*row) for row in _BOX * np.eye(3)))
    electrostatics = mm.CustomNonbondedForce("k*q1*q2/r")
    electrostatics.addGlobalParameter("k", _K_COULOMB)
    electrostatics.addPerParticleParameter("q")
    electrostatics.setNonbondedMethod(electrostatics.CutoffPeriodic)
    electrostatics.setCutoffDistance(_CUTOFF)
    electrostatics.setUseSwitchingFunction(False)
    electrostatics.setUseLongRangeCorrection(False)
    lj = mm.NonbondedForce()
    lj.setNonbondedMethod(lj.CutoffPeriodic)
    lj.setCutoffDistance(_CUTOFF)
    lj.setUseSwitchingFunction(False)
    lj.setUseDispersionCorrection(False)
    for charge, sigma, epsilon in zip(_CHARGES, _SIGMAS, _EPSILONS, strict=True):
        system.addParticle(12.011)
        electrostatics.addParticle([charge])
        lj.addParticle(0.0, sigma, epsilon)
    for group, force in enumerate((electrostatics, lj)):
        force.setForceGroup(group)
        system.addForce(force)
    integrator = mm.VerletIntegrator(0.001)
    context = mm.Context(system, integrator, mm.Platform.getPlatformByName("Reference"))
    context.setPositions(_XYZ)
    energies = {}
    forces = {}
    for group, term in enumerate(_TERM_NAMES):
        state = context.getState(energy=True, forces=True, groups={group})
        energies[term] = state.getPotentialEnergy().value_in_unit(
            unit.kilojoule_per_mole
        )
        forces[term] = state.getForces(asNumpy=True).value_in_unit(
            unit.kilojoule_per_mole / unit.nanometer
        )
    return mm.__version__, energies, forces


def _compare(gromacs_energy, gromacs_forces, reference_energy, reference_forces):
    np.testing.assert_allclose(
        gromacs_energy, reference_energy, atol=_ENERGY_ATOL, rtol=0
    )
    np.testing.assert_allclose(
        gromacs_forces, reference_forces, atol=_FORCE_ATOL, rtol=0
    )
    np.testing.assert_array_equal(gromacs_forces[[2, 3]], np.zeros((2, 3)))
    return {
        "gromacs_energy_kj_mol": gromacs_energy,
        "reference_energy_kj_mol": reference_energy,
        "abs_energy_error_kj_mol": abs(gromacs_energy - reference_energy),
        "max_abs_force_component_error_kj_mol_nm": float(
            np.max(np.abs(gromacs_forces - reference_forces))
        ),
        "gromacs_forces_kj_mol_nm": gromacs_forces.tolist(),
        "reference_forces_kj_mol_nm": reference_forces.tolist(),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--gmx", required=True, type=Path, help="Path to double-precision gmx"
    )
    args = parser.parse_args()
    executable = args.gmx.resolve(strict=True)
    analytic_energies, analytic_forces, pairs = _analytical_reference()
    openmm_version, reference_energies, reference_forces = _openmm_reference()
    energy_terms = (*_TERM_NAMES.values(), "Potential")
    comparisons = {}
    variants = {}
    with TemporaryDirectory(prefix="molsysmt-gmx-cutoff-replay-") as tmp:
        for variant, charge, lj in (
            ("both", True, True),
            ("coulomb", True, False),
            ("lennard_jones", False, True),
        ):
            work = Path(tmp) / variant
            work.mkdir()
            result = _gromacs(
                executable,
                work,
                _XYZ,
                topology=_topology(charge, lj),
                labels=_LABELS,
                energy_terms=energy_terms,
            )
            assert result["precision"] == "double", result["precision"]
            result["input_sha256"] = {}
            for filename in ("control.mdp", "control.top", "control.g96"):
                with (work / filename).open("rb") as stream:
                    result["input_sha256"][filename] = file_digest(
                        stream, "sha256"
                    ).hexdigest()
            variants[variant] = result
    for variant, term_name in _TERM_NAMES.items():
        np.testing.assert_allclose(
            analytic_energies[variant], reference_energies[variant], atol=1e-12, rtol=0
        )
        np.testing.assert_allclose(
            analytic_forces[variant], reference_forces[variant], atol=1e-12, rtol=0
        )
        single = variants[variant]
        for term in energy_terms:
            if term not in (term_name, "Potential"):
                assert single["energies"][term] == 0.0
        np.testing.assert_allclose(
            single["energies"][term_name],
            variants["both"]["energies"][term_name],
            atol=_ENERGY_ATOL,
            rtol=0,
        )
        comparisons[variant] = _compare(
            single["energies"][term_name],
            single["forces"],
            reference_energies[variant],
            reference_forces[variant],
        )
    both = variants["both"]
    comparisons["total"] = _compare(
        both["energies"]["Potential"],
        both["forces"],
        sum(reference_energies.values()),
        sum(reference_forces.values()),
    )
    output = {
        "platform": f"{platform.system()} {platform.machine()}",
        "python": platform.python_version(),
        "openmm_version": openmm_version,
        "openmm_platform": "Reference",
        "gromacs": {
            key: both[key]
            for key in ("version", "precision", "mpi", "simd", "build_gpu_support")
        },
        "gromacs_commands": both["commands"],
        "cpu_threads": 1,
        "box_length_nm": _BOX,
        "cutoff_nm": _CUTOFF,
        "xyz_nm": _XYZ.tolist(),
        "input_sha256_by_variant": {
            name: row["input_sha256"] for name, row in variants.items()
        },
        "pair_columns": [
            "atom_index_1",
            "atom_index_2",
            "direct_distance_nm",
            "minimum_image_distance_nm",
        ],
        "pairs_within_cutoff": pairs,
        "outside_cutoff_zero_force_pair": [2, 3, 1.125],
        "tolerances": {
            "energy_kj_mol": _ENERGY_ATOL,
            "force_component_kj_mol_nm": _FORCE_ATOL,
        },
        "comparisons": comparisons,
        "exact_trr_position_and_box_readback": True,
        "openmm_matches_pairwise_analytical_oracle_within_1e-12": True,
    }
    print(json.dumps(output, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
