"""Replay the bounded solvated nonbonded comparison for MolSysMT #762."""

import argparse
import json
import math
import platform
import subprocess
import sys
import tempfile
from functools import partial
from pathlib import Path
from statistics import median
from time import perf_counter

import numpy as np

import molsysmt as msm
from molsysmt import pyunitwizard as puw

METHOD = "no cutoff"
TOLERANCE = dict(atol=1e-5, rtol=1e-9)
K = 1.602176634e-19**2 * 6.02214076e23 * 1e6 / (4 * math.pi * 8.8541878128e-12)
ENERGIES = ("coulomb_kj_mol", "lennard_jones_kj_mol", "total_kj_mol")


def _prepare(clearance_nm):
    """Build a fresh mapped AMBER14/TIP4P-Ew model in a finite water cluster."""
    peptide = msm.build.build_peptide("AceAlaNme")
    msm.set(peptide, forcefield="AMBER14")
    source = msm.build.solvate(
        peptide, box_shape="cubic", clearance=f"{clearance_nm} nm", random_seed=17
    )
    bridge = msm.third_party.openmm
    expanded = msm.build.add_missing_virtual_sites(
        source, "TIP4P-EW", forcefield="AMBER14", return_report=True
    )
    prepared = expanded["molecular_system"]
    model = bridge.build_parameterized_system(
        prepared,
        {},
        forcefield="AMBER14",
        water_model="TIP4P-EW",
        rigid_water=True,
        constraints="none",
        non_bonded_method=METHOD,
        remove_cm_motion=False,
        atom_maps=[expanded["report"]["atom_map"]],
    )
    table = bridge.get_particle_parameters(
        prepared, model, reference_molecular_system=source
    )
    return source, model, table


def _reference(model, table):
    """Read the source force and evaluate each cell independently with fsum."""
    import openmm
    from openmm import unit

    system = model["system"]
    context = openmm.Context(
        system,
        openmm.VerletIntegrator(0.001),
        openmm.Platform.getPlatformByName("Reference"),
    )
    context.setPositions(
        puw.get_value(model["coordinates"], to_unit="nm")[0] * unit.nanometer
    )
    context.computeVirtualSites()
    positions = context.getState(getPositions=True).getPositions(asNumpy=True)
    xyz = positions.value_in_unit(unit.nanometer)
    (force,) = [f for f in system.getForces() if isinstance(f, openmm.NonbondedForce)]
    assert force.getNonbondedMethod() == force.NoCutoff
    assert (
        force.getNumParticleParameterOffsets()
        == force.getNumExceptionParameterOffsets()
        == 0
    )

    def terms(q, sigma, epsilon, charge_unit):
        return (
            q.value_in_unit(charge_unit),
            sigma.value_in_unit(unit.nanometer),
            epsilon.value_in_unit(unit.kilojoule_per_mole),
        )

    q, sigma, epsilon = np.array(
        [
            terms(*force.getParticleParameters(i), unit.elementary_charge)
            for i in range(force.getNumParticles())
        ]
    ).T
    exceptions = []
    for index in range(force.getNumExceptions()):
        i, j, *params = force.getExceptionParameters(index)
        exceptions.append((i, j, *terms(*params, unit.elementary_charge**2)))
    reverse = table["particle_to_atom"]
    site_parents = {}
    for index in np.flatnonzero(reverse < 0):
        site = system.getVirtualSite(int(index))
        site_parents[int(index)] = [
            int(reverse[site.getParticle(k)]) for k in range(site.getNumParticles())
        ]
    assert all(min(parents) >= 0 for parents in site_parents.values())

    def particles(atoms):
        members = set(atoms)
        sites = [
            i for i, parents in site_parents.items() if members.issuperset(parents)
        ]
        return np.r_[table["atom_to_particle"][atoms], np.array(sites, dtype=int)]

    def evaluate(left, right):
        a, b = map(particles, (left, right))
        product = q[a, None] * q[b]
        mixed_sigma = (sigma[a, None] + sigma[b]) / 2
        mixed_epsilon = np.sqrt(epsilon[a, None] * epsilon[b])
        row_index, col_index = ({p: i for i, p in enumerate(axis)} for axis in (a, b))
        excluded = modified = 0
        for i, j, charge, length, well in exceptions:
            if i in col_index:
                i, j = j, i
            if i in row_index and j in col_index:
                cell = row_index[i], col_index[j]
                product[cell], mixed_sigma[cell], mixed_epsilon[cell] = (
                    charge,
                    length,
                    well,
                )
                if charge == well == 0:
                    excluded += 1
                else:
                    modified += 1
        distance = np.linalg.norm(xyz[a, None] - xyz[b], axis=2)
        sixth = (mixed_sigma / distance) ** 6
        coulomb = K * product / distance
        lj = 4 * mixed_epsilon * sixth * (sixth - 1)
        return (
            math.fsum(coulomb.flat),
            math.fsum(lj.flat),
            math.fsum((coulomb + lj).flat),
            excluded,
            modified,
            a.size * b.size - excluded,
        )

    return evaluate


def _pilot(source, model, table, *, overlap=False):
    reference = _reference(model, table)
    groups = msm.get(source, element="group", atom_index=True)
    left_groups, right_groups = np.array_split(np.arange(len(groups)), 2)
    # Split ACE from Ala and NME to exercise ordinary pairs and both exception kinds.
    left_groups, right_groups = np.r_[0, left_groups[3:]], np.r_[1, 2, right_groups]

    def partitions(axis, count, pattern):
        blocks = np.array_split(axis, count)
        if pattern == "sliding":
            blocks = [
                np.concatenate([blocks[(i + j) % count] for j in range(count // 2)])
                for i in range(count)
            ]
        elif pattern == "single_shared_group":
            blocks[0] = np.r_[blocks[0], blocks[1][0]]
        return [
            [int(atom) for index in part for atom in groups[index]] for part in blocks
        ]

    cases = []
    patterns = (
        ((8, "single_shared_group"), (4, "sliding"), (8, "sliding"), (12, "sliding"))
        if overlap
        else ((1, "disjoint"), (4, "disjoint"), (8, "disjoint"))
    )
    for count, pattern in patterns:
        left, right = (
            partitions(axis, count, pattern) for axis in (left_groups, right_groups)
        )
        *values, excluded, modified, evaluated = np.array(
            [[reference(a, b) for b in right] for a in left]
        ).transpose((2, 0, 1))
        assert excluded.sum() > 0 and modified.sum() > 0
        cases.append(
            dict(
                partitions=count,
                pattern=pattern,
                left=left,
                right=right,
                reference=dict(
                    zip(ENERGIES, [v.tolist() for v in values], strict=True)
                ),
                n_excluded=excluded.astype(int).tolist(),
                n_modified=modified.astype(int).tolist(),
                n_evaluated=evaluated.astype(int).tolist(),
            )
        )
    return cases


def _peak_rss_mib():
    for line in Path("/proc/self/status").read_text().splitlines():
        if line.startswith("VmHWM:"):
            return int(line.split()[1]) / 1024
    raise RuntimeError("Linux process peak RSS is unavailable.")


def _measure(route, run):
    source = msm.h5msm.read(run / "source.h5msm")
    cases = json.loads((run / "cases.json").read_text())
    mm = msm.molecular_mechanics
    options = dict(parameter_set_index=0, non_bonded_method=METHOD)
    initial_peak = _peak_rss_mib()
    results = []
    for case in cases:
        args = (source, case["left"], case["right"])

        if route == "direct":
            measure = partial(mm.get_non_bonded_partition_energies, *args, **options)
            report = measure(return_cell_coverage=True)
            assert report["status"] == "evaluated"
            assert report["particle_model"]["binding_status"] == "matched"
            for field in ("n_excluded", "n_modified", "n_evaluated"):
                np.testing.assert_array_equal(
                    report["cell_coverage"][field], case[field]
                )
            np.testing.assert_array_equal(
                report["cell_coverage"]["n_outside_cutoff"], 0
            )
            values = report["energies"]
            n_pairs = report["coverage"]["n_pairs"]
        else:
            measure = partial(
                mm.get_non_bonded_potential_energy,
                *args,
                engine="MolSysMT" if route == "native_energy" else "OpenMM",
                platform="CPU" if route == "native_energy" else "Reference",
                **options,
            )
            values = {"total_kj_mol": puw.get_value(measure(), to_unit="kJ/mol")}
            n_pairs = None
        errors = {}
        for term, observed in values.items():
            expected = np.asarray(case["reference"][term])
            np.testing.assert_allclose(observed, expected, **TOLERANCE)
            errors[term] = float(np.max(np.abs(observed - expected)))
        measure()  # Identical warm-up for the exact timed call.
        times = []
        for _ in range(3):
            start = perf_counter()
            measure()
            times.append(perf_counter() - start)
        results.append(
            dict(
                partitions=case["partitions"],
                pattern=case["pattern"],
                requested_pair_occurrences=int(
                    np.sum(case["n_evaluated"]) + np.sum(case["n_excluded"])
                ),
                n_pairs=n_pairs,
                max_error_kj_mol=errors["total_kj_mol"],
                max_error_by_term_kj_mol=errors,
                seconds=times,
                median_seconds=median(times),
            )
        )
    print(
        json.dumps(
            dict(
                route=route,
                rss_after_read_mib=initial_peak,
                peak_rss_mib=_peak_rss_mib(),
                cases=results,
            )
        ),
        flush=True,
    )


def _replay(clearance_nm, routes, *, overlap=False):
    source, model, table = _prepare(clearance_nm)
    cases = _pilot(source, model, table, overlap=overlap)
    print(
        json.dumps(
            dict(
                clearance_nm=clearance_nm,
                solvation_seed=17,
                n_atoms=msm.get(source, n_atoms=True),
                n_particles=len(table["mass"]),
                n_groups=msm.get(source, n_groups=True),
                n_waters=msm.get(source, n_waters=True),
            )
        ),
        flush=True,
    )
    with tempfile.TemporaryDirectory(prefix="molsysmt-partition-replay-") as directory:
        run = Path(directory)
        msm.set(source, particle_parameters=table)
        saved_index = source.save_mechanical_parameters()
        assert saved_index == 0
        msm.set(source, particle_parameters=None)
        msm.convert(source, to_form=run / "source.h5msm")
        (run / "cases.json").write_text(json.dumps(cases))
        for route in routes:
            subprocess.run(
                [
                    sys.executable,
                    "-B",
                    "-m",
                    __spec__.name,
                    "--worker",
                    route,
                    str(run),
                ],
                check=True,
                timeout=60,
            )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--sweep", action="store_true", help="Compare three finite water cluster sizes."
    )
    mode.add_argument("--worker", nargs=2, metavar=("ROUTE", "RUN"))
    mode.add_argument(
        "--overlap",
        action="store_true",
        help="Time overlapping selections on the native route.",
    )
    parser.add_argument(
        "--with-native-energy",
        action="store_true",
        help="Also time the experimental MolSysMT energy query.",
    )
    args = parser.parse_args()
    if args.worker is not None:
        route, run = args.worker
        if route not in {"direct", "reference", "native_energy"}:
            parser.error("The worker route must be direct, reference or native_energy.")
        _measure(route, Path(run))
        return

    import openmm

    root = Path.cwd()
    if Path(msm.__file__).resolve().parent != root / "molsysmt":
        raise SystemExit("Run this module from the root of the imported checkout.")
    print(
        json.dumps(
            dict(
                revision=subprocess.check_output(
                    ["git", "rev-parse", "HEAD"], text=True
                ).strip(),
                platform=platform.platform(),
                python=platform.python_version(),
                numpy=np.__version__,
                openmm=openmm.__version__,
            )
        ),
        flush=True,
    )
    if args.overlap:
        _replay(1.0, ("native_energy",), overlap=True)
        return

    routes = ("direct", "reference")
    if args.with_native_energy:
        routes += ("native_energy",)
    for clearance_nm in (0.65, 1.0, 1.30) if args.sweep else (1.0,):
        _replay(clearance_nm, routes)


if __name__ == "__main__":
    main()
