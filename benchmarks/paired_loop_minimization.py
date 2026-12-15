"""Compare local optimizers on frozen loop grafts without importing either generator.

Run python -m benchmarks.paired_loop_minimization INPUT_DIRECTORY NEW_OUTPUT_DIRECTORY.
Each *.json in the input directory must be a loop_recovery --include-candidates receipt.
"""

import argparse
import json
import os
import platform
import subprocess
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path

import numpy as np

import molsysmt as msm
from benchmarks import loop_recovery as recovery
from benchmarks import steric_radius_sensitivity as steric
from benchmarks.tmol_refinement import PRESERVE, _geometry, _xyz
from molsysmt import pyunitwizard as puw

METHODS = ("L-BFGS", "FIRE")
TARGET = 10.0
MAX_STEPS = 1000
HYDROGEN_SEED = 711


def _digest(xyz):
    return sha256(np.asarray(xyz, dtype="<f8").tobytes()).hexdigest()


def _load(path):
    receipt = json.loads(path.read_text())
    signature = receipt.pop("receipt_sha256", None)
    if signature != recovery.capture_digest(receipt):
        raise ValueError("Missing or changed capture digest")
    inputs = receipt["inputs"]
    code, length = receipt["source"], receipt["length"]
    ref, source, gaps, start = recovery.prepare_case(code, length)
    if (
        inputs["schema"] != "molsysmt.loop_recovery_inputs@1"
        or receipt["source_sha256"] != recovery.SOURCE_DIGESTS[code]
        or receipt["start"] != start
        or receipt["sequence"] != gaps[0, start]
        or inputs["source_coordinates_nm_sha256"] != _digest(_xyz(source))
    ):
        raise ValueError("Gap or source changed since capture")
    if ref.topology.n_chains != 1:
        raise ValueError("This panel requires a complete single peptide chain")
    candidates = inputs["candidates"]
    for i, (proposal, screen) in enumerate(
        zip(candidates, receipt["candidate_screens"], strict=True)
    ):
        parent = proposal["refinement_of_candidate_index"]
        if (
            proposal["candidate_index"] != i
            or screen["candidate_index"] != i
            or screen["refinement_of_candidate_index"] != parent
            or (
                parent is not None
                and (
                    parent not in range(i)
                    or candidates[parent]["refinement_of_candidate_index"] is not None
                )
            )
            or len(proposal["residues_nm"]) != length
        ):
            raise ValueError("Candidate order, parent or length mismatch")
    return receipt, ref, source, gaps, start


def _record(operations, key, pair):
    result, view = pair
    ref, outputs = steric._receipt(view)
    operations[key] = ref
    return result, outputs


def _prepare(source, gaps, start, proposal, ops):
    rows = [
        {name: puw.quantity(point, "nm") for name, point in row.items()}
        for row in proposal["residues_nm"]
    ]
    graft, _ = _record(
        ops,
        "insert",
        msm.build.add_missing_residues(
            source,
            gaps,
            {(0, start): rows},
            attribute_policy=PRESERVE,
            return_report=True,
            return_recorda=True,
        ),
    )
    assembled = graft["molecular_system"]
    addition, _ = _record(
        ops,
        "hydrogenate",
        msm.build.add_missing_hydrogens(
            assembled,
            random_seed=HYDROGEN_SEED,
            return_report=True,
            return_recorda=True,
        ),
    )
    projection, _ = _record(
        ops,
        "project",
        msm.build.apply_hydrogen_addition(
            assembled,
            addition,
            attribute_policy=PRESERVE,
            return_report=True,
            return_recorda=True,
        ),
    )
    native = projection["molecular_system"]
    after = np.asarray(
        projection["report"]["atom_map"]["source_to_output_atom_indices"]
    )
    if np.any(after < 0) or len(np.unique(after)) != len(after):
        raise ValueError("Incomplete projection")
    np.testing.assert_array_equal(_xyz(native)[after], _xyz(assembled))
    before = np.asarray(graft["report"]["atom_map"]["source_to_output_atom_indices"])
    if np.any(before < 0):
        raise ValueError("Insertion removed observed atoms")
    retained = after[before]
    groups = list(map(int, native.topology.chain_groups[0][start : start + len(rows)]))
    mobile = np.flatnonzero(native.topology.atoms.group_index.isin(groups))
    # These two bundled peptides already contain all observed hydrogens.
    np.testing.assert_array_equal(
        np.sort(retained), np.setdiff1d(np.arange(native.topology.n_atoms), mobile)
    )
    np.testing.assert_array_equal(_xyz(native)[retained], _xyz(source))
    return native, groups, mobile, retained


def _sterics(native, mobile, inv, ops):
    xyz = _xyz(native)
    hbonds = steric._hbonds(native, xyz)
    result = {}
    for policy, options in (
        ("graph3", dict(exclude_bonded_within=3)),
        (
            "model",
            dict(
                excluded_pairs=inv["excluded_pairs"],
                exception_pairs=inv["exception_pairs"],
            ),
        ),
    ):
        result[policy] = {}
        for definition in steric.DEFINITIONS:
            key = f"{policy}_{definition}"
            report, _ = _record(
                ops,
                key,
                msm.structure.get_steric_overlaps(
                    native,
                    selection=mobile,
                    selection_2="all",
                    pbc=False,
                    include_hydrogens=False,
                    radius_definition=definition,
                    overlap_threshold="0.4 angstrom",
                    max_witnesses=4096,
                    return_recorda=True,
                    **options,
                ),
            )
            if (
                report["status"] != "evaluated"
                or report["witnesses_truncated"]
                or not report["n_pairs_evaluated"]
            ):
                raise ValueError("Incomplete heavy-atom comparison")
            hits = []
            for witness in report["witnesses"]:
                atoms = witness["atom_indices"]
                hits.append(
                    dict(
                        atom_indices=atoms,
                        overlap_nm=witness["overlap_nm"],
                        modified=witness["exception"],
                        hbonds=hbonds.get(tuple(sorted(atoms)), []),
                    )
                )
            result[policy][definition] = dict(
                n_pairs_evaluated=report["n_pairs_evaluated"],
                n_excluded=report["n_pairs_excluded"],
                n_hits=len(hits),
                n_modified=sum(h["modified"] for h in hits),
                n_hbond=sum(bool(h["hbonds"]) for h in hits),
                hits=hits,
            )
    moving = set(mobile)
    local_bonds = [
        observation
        for pair, observations in hbonds.items()
        if moving.intersection(pair)
        for observation in observations
    ]
    return result, local_bonds


def _physics(context, positions, moving):
    from openmm import unit

    context.setPositions(positions * unit.nanometer)
    state = context.getState(getForces=True, getEnergy=True)
    energy = float(state.getPotentialEnergy().value_in_unit(unit.kilojoule_per_mole))
    force = state.getForces(asNumpy=True).value_in_unit(
        unit.kilojoule_per_mole / unit.nanometer
    )
    rms = float(np.sqrt(np.mean(force[moving] ** 2)))
    if not np.isfinite([energy, rms]).all():
        raise ValueError("Nonfinite independent OpenMM measurement")
    return energy, rms


def _evaluate(native, groups, mobile, ref, steps=MAX_STEPS):
    import openmm as mm

    operations = {}
    initial = _xyz(native).copy()
    model, _ = _record(
        operations,
        "build",
        msm.third_party.openmm.build_parameterized_system(
            native, {}, constraints=None, return_recorda=True
        ),
    )
    check, _ = _record(
        operations,
        "verify",
        msm.third_party.openmm.verify_parameterized_system(
            native, model, return_recorda=True
        ),
    )
    inv, _ = _record(
        operations,
        "inventory",
        msm.molecular_mechanics.get_non_bonded_pair_parameters(
            model, return_recorda=True
        ),
    )
    if check["status"] != "verified" or inv["status"] != "evaluated":
        raise ValueError("Incomplete prepared model")
    identity = check["observed"]
    for key in ("system_sha256", "atom_map_sha256"):
        if inv[key] != identity[key]:
            raise ValueError("Different parameter inventory")
    particles = np.asarray(model["report"]["atom_map"]["output_to_source_atom_indices"])
    np.testing.assert_array_equal(np.sort(particles), np.arange(len(initial)))
    moving = np.isin(particles, mobile)
    fixed = particles[~moving]
    start_hash = _digest(initial[particles])
    context = mm.Context(
        model["system"],
        mm.VerletIntegrator(0.001),
        mm.Platform.getPlatformByName("Reference"),
    )
    snapshots = {}
    results = {}
    for method in ("initial", *METHODS):
        ops = {}
        details = {}
        output = native
        if method != "initial":
            result, outputs = _record(
                ops,
                "minimize",
                msm.molecular_mechanics.potential_energy_minimization(
                    native,
                    method=method,
                    platform="Reference",
                    mobile_selection=mobile,
                    max_iterations=steps,
                    force_tolerance=f"{TARGET} kJ/(mol*nm)",
                    prepared_model=model,
                    return_report=True,
                    return_recorda=True,
                ),
            )
            output, info = result["molecular_system"], result["report"]
            facts = outputs["local_model"]
            if (
                facts["initial_positions_nm_sha256"] != start_hash
                or facts["final_positions_nm_sha256"]
                != _digest(_xyz(output)[particles])
                or facts["system_sha256"] != identity["system_sha256"]
            ):
                raise ValueError(
                    "Optimizer did not use the stated starting pose or model"
                )
            np.testing.assert_array_equal(info["mobile_atom_indices"], mobile)
            details = {
                k: info[k]
                for k in ("stop_reason", "iterations", "accepted_steps", "settings")
                if k in info
            }
        xyz = _xyz(output)
        np.testing.assert_array_equal(_xyz(native), initial)
        np.testing.assert_array_equal(xyz[fixed], initial[fixed])
        snapshots[method] = xyz.copy()
        energy, rms = _physics(context, xyz[particles], moving)
        if method != "initial":
            np.testing.assert_allclose(
                [energy, rms],
                [
                    puw.get_value(info["final_energy"], to_unit="kJ/mol"),
                    puw.get_value(info["force_rms"], to_unit="kJ/(mol*nm)"),
                ],
                rtol=1e-9,
                atol=1e-8,
            )
            if bool(info["converged"]) != (rms <= TARGET):
                raise ValueError("Optimizer stopping and measured forces disagree")
        geometry = _geometry(output, groups, mobile, ref)
        sterics, hbonds = _sterics(output, mobile, inv, ops)
        if geometry["n_vdw_overlaps"] != sterics["graph3"]["vdw"]["n_hits"]:
            raise ValueError("Inconsistent geometric screen")
        results[method] = dict(
            geometry=geometry,
            sterics=sterics,
            mobile_hbonds=hbonds,
            operations=ops,
            optimizer=details,
            energy_kj_mol=energy,
            mobile_rms_kj_mol_nm=rms,
            within_force_tolerance=rms <= TARGET,
            recovered=geometry["passes_geometry_screen"]
            and geometry["held_out_backbone_rmsd_nm"] <= 0.2,
            coordinates_nm_sha256=_digest(xyz),
        )
    return dict(
        model_identity=identity,
        particle_to_atom=particles,
        initial_particle_positions_sha256=start_hash,
        operations=operations,
        endpoints=results,
    ), snapshots


def _write(path, value):
    path.write_text(
        json.dumps(value, default=recovery.json_value, indent=2, allow_nan=False) + "\n"
    )


def _case(path, folder, steps=MAX_STEPS):
    receipt, ref, source, gaps, start = _load(path)
    record = {
        k: receipt[k]
        for k in (
            "source",
            "source_sha256",
            "length",
            "start",
            "sequence",
            "engine",
            "seed",
            "software",
            "attempts",
            "stop_reason",
            "refinement",
            "accepted_indices",
        )
    }
    record.update(
        input_file=path.name,
        input_sha256=sha256(path.read_bytes()).hexdigest(),
        status="no_candidate",
        proposals=[],
    )
    folder.mkdir(mode=0o700)
    for proposal, screen in zip(
        receipt["inputs"]["candidates"], receipt["candidate_screens"], strict=True
    ):
        i = proposal["candidate_index"]
        ops = {}
        native, groups, mobile, retained = _prepare(source, gaps, start, proposal, ops)
        result, snapshots = _evaluate(native, groups, mobile, ref, steps)
        initial = result["endpoints"]["initial"]["geometry"]
        np.testing.assert_allclose(
            initial["cn_nm"], screen["cn_distance_nm"], rtol=0, atol=1e-10
        )
        if initial["passes_geometry_screen"] != screen["passes_geometry_screen"]:
            raise ValueError(
                "Prepared candidate disagrees with the provider geometry screen"
            )
        if receipt["selected_candidate"] == i:
            np.testing.assert_allclose(
                initial["held_out_backbone_rmsd_nm"],
                receipt["selected_backbone_rmsd_nm"],
                rtol=0,
                atol=1e-10,
            )
        coords = folder / f"candidate-{i}.npz"
        np.savez_compressed(coords, **snapshots)
        with np.load(coords, allow_pickle=False) as saved:
            for method, xyz in snapshots.items():
                np.testing.assert_array_equal(saved[method], xyz)
        result.update(
            candidate_index=i,
            refinement_of_candidate_index=proposal["refinement_of_candidate_index"],
            provider_screen=screen,
            preparation=ops,
            source_to_prepared_atom_indices=retained,
            mobile_group_indices=groups,
            mobile_atom_indices=mobile,
            coordinates_file=coords.name,
            coordinates_file_sha256=sha256(coords.read_bytes()).hexdigest(),
        )
        _write(folder / f"candidate-{i}.json", result)
        record["proposals"].append(
            dict(
                candidate_index=i,
                refinement_of_candidate_index=proposal["refinement_of_candidate_index"],
                initially_admissible=screen["passes_geometry_screen"],
                n_fixed=len(retained),
                n_mobile=len(mobile),
                model_identity=result["model_identity"],
                endpoints={
                    method: _summary(endpoint)
                    for method, endpoint in result["endpoints"].items()
                },
            )
        )
    if record["proposals"]:
        record["status"] = "evaluated"
    _write(folder / "case.json", record)
    return record


def _summary(point):
    geometry = point["geometry"]
    return {
        **{
            k: point[k]
            for k in (
                "coordinates_nm_sha256",
                "mobile_rms_kj_mol_nm",
                "energy_kj_mol",
                "within_force_tolerance",
                "recovered",
            )
        },
        **{
            k: geometry[k]
            for k in (
                "held_out_backbone_rmsd_nm",
                "passes_geometry_screen",
                "n_clashes",
                "ca_status",
            )
        },
        "stop_reason": point["optimizer"].get("stop_reason"),
        "n_mobile_hbonds": len(point["mobile_hbonds"]),
        "sterics": {
            policy: {
                name: {k: v for k, v in row.items() if k != "hits"}
                for name, row in pair.items()
            }
            for policy, pair in point["sterics"].items()
        },
    }


def run(inputs, folder):
    paths = sorted(inputs.glob("*.json"))
    if not paths:
        raise ValueError("Expected at least one capture")
    folder.mkdir(mode=0o700, parents=True, exist_ok=False)
    previous = os.environ.get("RECORDA_JOURNAL_DIR")
    os.environ["RECORDA_JOURNAL_DIR"] = str(folder.resolve() / "recorda")
    try:
        report = dict(
            schema="molsysmt.paired_loop_minimization@1",
            checkout=subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=Path(__file__).parent, text=True
            ).strip(),
            benchmark_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
            python=platform.python_version(),
            packages={k: version(k) for k in ("numpy", "OpenMM", "recorda")},
            method_budget=MAX_STEPS,
            force_tolerance_kj_mol_nm=TARGET,
            hydrogen_seed=HYDROGEN_SEED,
            platform="Reference",
            cases=[],
        )
        for path in paths:
            print(path.name, flush=True)
            report["cases"].append(_case(path, folder / path.stem))
        _write(folder / "summary.json", report)
        return report
    finally:
        if previous is None:
            del os.environ["RECORDA_JOURNAL_DIR"]
        else:
            os.environ["RECORDA_JOURNAL_DIR"] = previous


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    run(args.inputs, args.output)
