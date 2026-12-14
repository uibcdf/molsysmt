"""Paired local refinements on fixed raw loop proposals and a FIRE stopping control."""

import argparse
import json
import resource
from pathlib import Path
from time import perf_counter

import numpy as np

import molsysmt as msm
from benchmarks import tmol_refinement as pilot
from benchmarks.loop_recovery import SOURCE_DIGESTS

SEEDS = (711, 1729)
LENGTHS = {"1vii": (2, 4, 7, 10), "1atp": (2, 4, 7, 10), "1l2y": (2, 4, 7)}
STRIDE = 10
MAX_STEPS = 1000
TARGET = 10.0


def _force_rms(state, movable):
    from openmm import unit

    f = state.getForces(asNumpy=True).value_in_unit(
        unit.kilojoule_per_mole / unit.nanometer
    )
    return float(np.sqrt(np.mean(f[movable] ** 2)))


def _fire_control():
    """Test the provider flag on twelve components of exactly 20 kJ/mol/nm."""
    import openmm as mm
    from openmm import unit
    from openmmtools.integrators import FIREMinimizationIntegrator

    system = mm.System()
    spring = mm.CustomExternalForce("100*(x*x+y*y+z*z)")
    for i in range(4):
        system.addParticle(12)
        spring.addParticle(i, [])
    system.addForce(spring)
    opt = FIREMinimizationIntegrator(
        tolerance=TARGET * unit.kilojoule_per_mole / unit.nanometer
    )
    ctx = mm.Context(system, opt, mm.Platform.getPlatformByName("Reference"))
    ctx.setPositions(np.full((4, 3), 0.1) * unit.nanometer)
    ctx.setVelocities(np.zeros((4, 3)))
    opt.step(1)
    state = ctx.getState(getForces=True)
    return {
        "ndof": opt.getGlobalVariableByName("ndof"),
        "flag": opt.getGlobalVariableByName("converged"),
        "fmag": opt.getGlobalVariableByName("fmag"),
        "force_rms_kj_mol_nm": _force_rms(state, slice(None)),
        "requested_kj_mol_nm": TARGET,
    }


def _controls(native, model, particles, mobile):
    import openmm as mm
    from openmm import unit
    from openmmtools.integrators import (
        FIREMinimizationIntegrator,
        GradientDescentMinimizationIntegrator,
    )

    moving = np.isin(particles, mobile)
    fixed = np.flatnonzero(~moving)
    start = pilot._xyz(native)[particles]
    for key, constructor in (
        ("fire", FIREMinimizationIntegrator),
        ("gradient_descent", GradientDescentMinimizationIntegrator),
    ):
        working = msm.third_party.openmm.build_system_with_fixed_particles(
            model["system"], fixed
        )
        # Leave the provider tolerance at zero. Evaluate the actual mobile force independently.
        opt = constructor()
        ctx = mm.Context(working, opt, mm.Platform.getPlatformByName("Reference"))
        ctx.setPositions(start * unit.nanometer)
        ctx.setVelocities(np.zeros_like(start))
        reason = "step_budget"
        flag = None
        for step in range(0, MAX_STEPS + 1, STRIDE):
            if step:
                opt.step(STRIDE)
            state = ctx.getState(getPositions=True, getForces=True)
            xyz = state.getPositions(asNumpy=True).value_in_unit(unit.nanometer)
            np.testing.assert_array_equal(xyz[fixed], start[fixed])
            rms = _force_rms(state, moving)
            if not np.isfinite(rms) or not np.isfinite(xyz).all():
                raise ValueError(f"Nonfinite {key} state at step {step}.")
            if key == "fire":
                flag = opt.getGlobalVariableByName("converged")
            if rms <= TARGET:
                reason = "force_tolerance"
                break
            if flag:
                reason = "provider_halt"
                break
        candidate = msm.copy(native)
        candidate.structures.set_coordinates(
            value=pilot.puw.quantity(xyz[np.argsort(particles)][None], "nm")
        )
        yield (
            key,
            candidate,
            {
                "steps_requested": step,
                "stop_reason": reason,
                "provider_flag": flag,
                "integrator_force_rms_kj_mol_nm": rms,
                "converged": rms <= TARGET,
            },
        )


def _summarize(case):
    # Keep large axes in the verified case digest. Each endpoint retains its own coordinate hash.
    axes = ("native_to_pose", "pose_to_native", "variants", "mobile_atom_indices")
    result = {k: v for k, v in case.items() if k not in axes and k != "endpoints"}
    result["case_sha256"] = pilot._digest(
        json.dumps(case, sort_keys=True, allow_nan=False).encode()
    )
    result["endpoints"] = {}
    for method, point in case["endpoints"].items():
        result["endpoints"][method] = {
            k: v
            for k, v in point.items()
            if k
            not in (
                "cn_nm",
                "omega_deg",
                "adjacent_angles_deg",
                "ca_scalar_triple_product_nm3",
                "integrator_force_rms_kj_mol_nm",
            )
        }
    return result


def _case(code, length, seed, sf, device, versions, policy):
    import recorda

    settings = dict(
        policy, source=code, length=length, seed=seed, input_sha256=SOURCE_DIGESTS[code]
    )
    with recorda.call(
        "benchmarks.loop_refinement_panel",
        profile="structural_refinement",
        return_recorda=True,
        parameters=settings,
        implementation=versions,
    ) as operation:
        try:
            prepared = pilot._loop(code, length, seed)
        except pilot.PreparationUnavailable as error:
            summary = {"status": "unavailable", "reason": str(error)}
        else:
            case = pilot._endpoints(
                *prepared, sf, device, seed=seed, extra_controls=_controls
            )
            summary = {"status": "evaluated", **_summarize(case)}
        operation.output("comparison", summary, structured=True)
    _, view = operation.result(summary)
    reopened = recorda.inspect_operation(view.journal_path, view.operation_id)
    if (
        reopened != view
        or reopened.status != "succeeded"
        or reopened.operations[0]["outputs"]["comparison"] != summary
    ):
        raise ValueError("Inconsistent comparison journal.")
    return dict(source=code, length=length, seed=seed, **summary)


def run(output):
    import openmmtools as omt

    sf, device, versions, policy = pilot._setup()
    versions.update(
        openmmtools=omt.__version__,
        openmmtools_revision=omt.__git_revision__,
        panel_sha256=pilot._digest(Path(__file__).read_bytes()),
    )
    policy.pop("seed")
    policy.update(
        seeds=SEEDS,
        input_sha256=SOURCE_DIGESTS,
        integrator_steps=MAX_STEPS,
        check_interval=STRIDE,
        fire_tolerance=0,
        force_rms_target_kj_mol_nm=TARGET,
        proposal="First raw PDBFixer candidate, one attempt, 40 s",
    )
    rows = []
    result = {
        "versions": versions,
        "policy": policy,
        "fire_control": _fire_control(),
        "cases": rows,
    }
    for code, lengths in LENGTHS.items():
        for length in lengths:
            for seed in SEEDS:
                start = perf_counter()
                row = _case(code, length, seed, sf, device, versions, policy)
                row.update(
                    elapsed_seconds=round(perf_counter() - start, 3),
                    peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                )
                rows.append(row)
                print(
                    code,
                    length,
                    seed,
                    row["status"],
                    row["elapsed_seconds"],
                    flush=True,
                )
                output.write_text(json.dumps(result, allow_nan=False, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    run(parser.parse_args().output)
