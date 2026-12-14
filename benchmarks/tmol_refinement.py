"""Run the two fixed Cartesian TMol probes with a single CPU thread.

Run as python -m benchmarks.tmol_refinement OUTPUT.json from the checkout.
This benchmark deliberately supports only the two prepared single-chain inputs.
"""

import argparse
import hashlib
import json
import platform
import subprocess
from importlib.metadata import version
from pathlib import Path

import numpy as np

import molsysmt as msm
from benchmarks.loop_recovery import SOURCE_DIGESTS, held_out_rmsd, prepare_case
from molsysmt import pyunitwizard as puw
from molsysmt.build._loop_modeling import _screen_geometry

PRESERVE = {"occupancy": "preserve", "b_factor": "preserve"}
OPTIMIZER = {"max_iter": 200, "atol": None, "rtol": None, "gradtol": 0.01}
SEED = 711


def _digest(data):
    return hashlib.sha256(data).hexdigest()


def _xyz(system):
    return puw.get_value(system.structures.coordinates, to_unit="nm")[0]


def _hydrogenate(system, seed=SEED):
    addition = msm.build.add_missing_hydrogens(
        system, random_seed=seed, return_report=True
    )
    full = msm.build.apply_hydrogen_addition(
        system, addition, attribute_policy=PRESERVE
    )
    np.testing.assert_array_equal(_xyz(full)[: len(_xyz(system))], _xyz(system))
    return full


def _peptide():
    path = Path(msm.systems["Met-enkephalin"]["met_enkephalin.pdb"])
    digest = _digest(path.read_bytes())
    if digest != "51b90cab54d4c375c9559ff5617977bae4270dd240f33c68de76c3aabc6bab21":
        raise ValueError("Unexpected source digest for Met-enkephalin.")
    heavy = msm.convert(path, selection='atom_type!="H"')
    completed = msm.build.add_missing_terminal_cappings(
        heavy, attribute_policy=PRESERVE
    )
    return (
        _hydrogenate(msm.extract(completed, selection='atom_type!="H"')),
        [2],
        None,
        {
            "input_sha256": digest,
            "preparation": "heavy atoms, complete OXT, rebuild H",
        },
    )


class PreparationUnavailable(ValueError):
    """A known limit of the two-engine comparison, kept in the denominator."""


def _loop(code="1vii", length=2, seed=SEED):
    ref, source, gaps, start = prepare_case(code, length)
    if ref.topology.n_chains != 1:
        raise PreparationUnavailable(
            f"Single-chain bridge cannot retain {ref.topology.n_chains} chains."
        )

    generated = msm.build.model_missing_loop(
        source,
        gaps,
        engine="PDBFixer",
        max_attempts=1,
        max_seconds=40,
        random_seed=seed,
        clash_distance="0.18 nm",
        refinement=None,
    )
    if not generated["candidates"]:
        raise PreparationUnavailable(
            "No raw PDBFixer candidate: " + str(generated["report"]["stop_reason"])
        )
    cand = generated["candidates"][0]
    assembled = msm.build.add_missing_residues(
        source,
        gaps,
        cand["residue_coordinates"],
        return_report=True,
        attribute_policy=PRESERVE,
    )
    full = _hydrogenate(assembled["molecular_system"], seed)
    retained = assembled["report"]["atom_map"]["source_to_output_atom_indices"]
    groups = list(range(start, start + length))
    np.testing.assert_array_equal(
        np.sort(retained), np.flatnonzero(~full.topology.atoms.group_index.isin(groups))
    )
    np.testing.assert_array_equal(_xyz(full)[retained], _xyz(source))
    return (
        full,
        groups,
        ref,
        {
            "input_sha256": SOURCE_DIGESTS[code],
            "preparation": "PDBFixer, one attempt, no refinement, add missing H",
            "candidate_index": cand["candidate_index"],
            "n_retained": len(retained),
        },
    )


def _permutation(values, n):
    values = np.asarray(values)
    np.testing.assert_array_equal(np.sort(values), np.arange(n))
    return values


def _bond_set(pairs):
    return {tuple(sorted(map(int, pair))) for pair in pairs}


def _array(system):
    from biotite.structure import AtomArray, BondList

    atoms = system.topology.atoms
    groups = atoms.group_index.to_numpy(dtype=int)
    order = np.argsort(groups, kind="stable")
    if atoms.chain_index.nunique() != 1 or len(system.structures.coordinates) != 1:
        raise ValueError("Expected a single chain and structure.")
    a = AtomArray(len(atoms))
    a.coord = _xyz(system)[order] * 10
    a.atom_name = atoms.atom_name.to_numpy(dtype=str)[order]
    a.res_id = groups[order] + 1
    a.chain_id = np.full(len(a), "A")
    a.res_name = system.topology.groups.group_name.to_numpy(dtype=str)[groups[order]]
    a.element = atoms.atom_type.to_numpy(dtype=str)[order]
    pairs = np.asarray(msm.get(system, bonded_atom_pairs=True))
    a.bonds = BondList(len(a), np.argsort(order)[pairs])
    aliases = []
    # OpenMM can name the first of the three ammonium hydrogens H.
    first = a.res_id == 1
    if np.any(first & (a.atom_name == "H")):
        (nitrogen,) = np.flatnonzero(first & (a.atom_name == "N"))
        neighbors = a.bonds.get_bonds(nitrogen)[0]
        hs = neighbors[a.element[neighbors] == "H"]
        if not first[hs].all() or sorted(a.atom_name[hs]) != ["H", "H2", "H3"]:
            raise ValueError("Unverified N-terminal hydrogen alias.")
        (h,) = hs[a.atom_name[hs] == "H"]
        aliases.append({"atom_index": int(order[h]), "source": "H", "provider": "H1"})
        a.atom_name[h] = "H1"
    return a, order, aliases


def _verify_export(expected, actual):
    def keys(a):
        return list(zip(a.res_id, a.res_name, a.atom_name, a.element, strict=True))

    lookup = {key: i for i, key in enumerate(keys(expected))}
    if len(lookup) != len(expected):
        raise ValueError("Duplicate atom identity.")
    back = _permutation([lookup[k] for k in keys(actual)], len(expected))
    if _bond_set(back[actual.bonds.as_array()[:, :2]]) != _bond_set(
        expected.bonds.as_array()[:, :2]
    ):
        raise ValueError("Covalent connectivity changed.")
    np.testing.assert_array_equal(actual.coord, expected.coord[back])


def _pose(system, device, seed=SEED):
    import tmol

    a, order, aliases = _array(system)
    expected = a.copy()
    p, details = tmol.pose_stack_from_atom_array(
        a,
        device=device,
        optimize_hydrogens=False,
        strict_atom_types=True,
        return_atom_mapping=True,
        packer_seed=seed,
    )
    if details["block_has_missing_atoms"].any() or p.coords.shape != (1, len(a), 3):
        raise ValueError("Unexpected atom completion or pose size.")
    blocks = p.packed_block_types
    variants = [blocks.active_block_types[i].name for i in p.block_type_ind[0]]
    names = system.topology.groups.group_name.tolist()
    names[0] += ":nterm"
    names[-1] += ":cterm"
    np.testing.assert_array_equal(variants, names)
    _verify_export(expected, tmol.atom_array_from_pose_stack(p))

    # Compose canonical indices with TMol's map. Coordinates only verify the result.
    co = tmol.CanonicalOrdering.from_chemdb(blocks.chem_db)
    native = {
        (g - 1, co.restypes_atom_index_mapping[r][n]): i
        for g, r, n, i in zip(
            expected.res_id, expected.res_name, expected.atom_name, order, strict=True
        )
    }
    can = details["can_atom_mapping"].tolist()
    ps = details["ps_atom_mapping"].tolist()
    slots = _permutation([slot for _, slot in ps], len(a))
    if len(can) != len(a) or any(row[0] != 0 for row in can + ps):
        raise ValueError("Expected a complete map for pose 0.")
    back = np.empty(len(a), dtype=int)
    back[slots] = [native[g, c] for _, g, c in can]
    _permutation(back, len(a))
    np.testing.assert_array_equal(
        p.coords[0].detach().numpy(), expected.coord[np.argsort(order)[back]]
    )
    return (
        p,
        back,
        {
            "aliases": aliases,
            "variants": variants,
            "n_bonds": expected.bonds.get_bond_count(),
        },
    )


def _project(system, initial, final, back, mobile):
    _permutation(back, len(_xyz(system)))
    mask = np.isin(back, mobile)
    np.testing.assert_array_equal(
        initial, (_xyz(system)[back] * 10).astype(initial.dtype)
    )
    if not np.isfinite(final).all():
        raise ValueError("Nonfinite TMol endpoint.")
    np.testing.assert_array_equal(final[~mask], initial[~mask])
    coords = _xyz(system).copy()
    coords[back[mask]] = final[mask].astype(np.float64) / 10
    candidate = msm.copy(system)
    candidate.structures.set_coordinates(value=puw.quantity(coords[None], "nm"))
    return candidate


def _geometry(system, groups, mobile, ref):
    pairs = [[g, g + 1] for g in range(groups[0] - 1, groups[-1] + 1)]
    geometry = msm.build.assess_peptide_junctions(
        system, pairs, selection=mobile, clash_distance="0.18 nm"
    )
    screen = _screen_geometry(system, geometry, mobile)
    overlaps = msm.structure.get_steric_overlaps(
        system,
        selection=mobile,
        selection_2="all",
        include_hydrogens=False,
        exclude_bonded_within=3,
        overlap_threshold="0.04 nm",
        max_witnesses=0,
    )
    if overlaps["status"] != "evaluated" or not overlaps["n_pairs_evaluated"]:
        raise ValueError("Incomplete steric coverage.")
    chirality = msm.structure.get_alpha_carbon_chirality(system, groups)
    products = puw.get_value(chirality["scalar_triple_product"], to_unit="nm**3")[0]
    return {
        "passes_geometry_screen": screen["passes_geometry_screen"],
        "cn_nm": geometry["cn_distance"].ravel().tolist(),
        "omega_deg": np.rad2deg(geometry["omega"]).ravel().tolist(),
        "adjacent_angles_deg": np.rad2deg(geometry["adjacent_angles"]).tolist(),
        "ca_status": chirality["status"][0].tolist(),
        "ca_scalar_triple_product_nm3": [
            float(x) if np.isfinite(x) else None for x in products
        ],
        "n_clashes": len(geometry["clashes"]["clash_atom_pairs"]),
        "n_vdw_overlaps": overlaps["n_overlaps"],
        "n_pairs_evaluated": overlaps["n_pairs_evaluated"],
        "held_out_backbone_rmsd_nm": None
        if ref is None
        else held_out_rmsd(ref, system, groups[0], len(groups)),
    }


def _endpoints(
    system,
    groups,
    ref,
    metadata,
    score_function,
    device,
    *,
    seed=SEED,
    extra_controls=None,
):
    import openmm as mm
    import tmol
    import torch
    from openmm import unit

    original = _xyz(system).copy()
    if not np.isfinite(original).all():
        raise ValueError("Nonfinite prepared coordinates.")
    mobile = np.flatnonzero(system.topology.atoms.group_index.isin(groups))
    fixed = np.setdiff1d(np.arange(len(original)), mobile)
    pose, back, mapping = _pose(system, device, seed)
    if pose.coords.dtype != torch.float32 or pose.coords.device != device:
        raise ValueError("Unexpected TMol precision or device.")
    mask = torch.tensor(np.isin(back, mobile)[None, :])
    initial = pose.coords.detach().clone()
    answer = tmol.run_cart_min(
        pose, score_function, coord_mask=mask, optimizer_kwargs=OPTIMIZER.copy()
    )
    np.testing.assert_array_equal(initial.numpy(), pose.coords.detach().numpy())
    candidate = _project(
        system, initial[0].numpy(), answer.coords[0].detach().numpy(), back, mobile
    )

    # Independent control from the same start and single-point checks on the same model.
    model = msm.third_party.openmm.build_parameterized_system(
        system, {}, constraints=None
    )
    particles = _permutation(
        model["report"]["atom_map"]["output_to_source_atom_indices"], len(original)
    )

    def minimize(start, budget):
        positions = puw.quantity(_xyz(start)[particles][None], "nm")
        return msm.molecular_mechanics.potential_energy_minimization(
            start,
            prepared_model={**model, "coordinates": positions},
            mobile_selection=mobile,
            platform="Reference",
            max_iterations=budget,
            force_tolerance="10 kJ/(mol*nm)",
            return_report=True,
        )

    ctx = mm.Context(
        model["system"],
        mm.VerletIntegrator(0.001),
        mm.Platform.getPlatformByName("Reference"),
    )
    score = score_function.render_whole_pose_scoring_module(pose)

    def measure(native):
        xyz = _xyz(native)
        np.testing.assert_array_equal(xyz[fixed], original[fixed])
        ctx.setPositions(xyz[particles] * unit.nanometer)
        state = ctx.getState(getEnergy=True, getForces=True)
        forces = state.getForces(asNumpy=True).value_in_unit(
            unit.kilojoule_per_mole / unit.nanometer
        )
        mobile_forces = forces[np.isin(particles, mobile)]
        x = torch.tensor(xyz[back][None] * 10, dtype=initial.dtype, requires_grad=True)
        total = score(x).sum()
        (grad,) = torch.autograd.grad(total, x)
        grad_max = float(grad[mask].abs().max())
        return {
            "coordinates_nm_sha256": _digest(xyz.astype("<f8").tobytes()),
            "mobile_rms_displacement_nm": float(
                np.sqrt(np.mean(np.sum((xyz[mobile] - original[mobile]) ** 2, axis=1)))
            ),
            "beta2016": float(total.detach()),
            "mobile_max_abs_gradient_per_angstrom": grad_max,
            "gradient_within_tolerance": grad_max <= OPTIMIZER["gradtol"],
            "potential_kj_mol": state.getPotentialEnergy().value_in_unit(
                unit.kilojoule_per_mole
            ),
            "mobile_force_rms_kj_mol_nm": float(np.sqrt(np.mean(mobile_forces**2))),
            **_geometry(native, groups, mobile, ref),
        }

    endpoints = {"initial": measure(system), "tmol": measure(candidate)}
    for name, start, budget in [
        ("openmm_200", system, 200),
        ("openmm_1000", system, 1000),
        ("tmol_then_openmm_1000", candidate, 1000),
    ]:
        output = minimize(start, budget)
        point = measure(output["molecular_system"])
        report = output["report"]
        np.testing.assert_allclose(
            point["potential_kj_mol"],
            puw.get_value(report["final_energy"], to_unit="kJ/mol"),
            atol=1e-6,
            rtol=0,
        )
        np.testing.assert_allclose(
            point["mobile_force_rms_kj_mol_nm"],
            puw.get_value(report["force_rms"], to_unit="kJ/(mol*nm)"),
            atol=1e-6,
            rtol=0,
        )
        endpoints[name] = dict(
            point,
            openmm_stop_reason=report["stop_reason"],
            openmm_converged=bool(report["converged"]),
        )
    if extra_controls is not None:
        for key, probe, diagnostics in extra_controls(system, model, particles, mobile):
            point = measure(probe)
            np.testing.assert_allclose(
                point["mobile_force_rms_kj_mol_nm"],
                diagnostics["integrator_force_rms_kj_mol_nm"],
                rtol=1e-8,
                atol=1e-6,
            )
            endpoints[key] = dict(point, **diagnostics)
    np.testing.assert_array_equal(_xyz(system), original)
    return {
        **metadata,
        **mapping,
        "n_atoms": len(back),
        "n_fixed": len(fixed),
        "fixed_coordinates_exact": True,
        "mobile_atom_indices": mobile.tolist(),
        "mobile_group_indices": groups,
        "native_to_pose": np.argsort(back).tolist(),
        "pose_to_native": back.tolist(),
        "tmol_score_decreased": endpoints["tmol"]["beta2016"]
        < endpoints["initial"]["beta2016"],
        "tmol_stop_reason": None,
        "endpoints": endpoints,
    }


def _setup():
    import tmol
    import torch

    device = torch.device("cpu")
    if torch.get_num_threads() != 1:
        raise RuntimeError("Run with OMP_NUM_THREADS=1 and MKL_NUM_THREADS=1.")
    sf = tmol.beta2016_score_function(device=device)
    weights = {
        k.name: float(sf.get_weight(k))
        for k in tmol.ScoreType
        if k.name != "n_score_types" and float(sf.get_weight(k))
    }
    versions = {
        name: version(name)
        for name in (
            "tmol",
            "torch",
            "biotraj",
            "biotite",
            "atomworks",
            "openmm",
            "pdbfixer",
            "recorda",
            "numpy",
        )
    }
    from molsysmt import _rust

    root = Path(__file__).resolve().parents[1]
    if Path(msm.__file__).resolve().parent != root / "molsysmt":
        raise ValueError("Run with MolSysMT imported from this checkout.")
    subprocess.run(
        ["git", "diff", "--quiet", "HEAD", "--", "molsysmt"], check=True, cwd=root
    )
    versions.update(
        python=platform.python_version(),
        molsysmt_metadata=msm.__version__,
        molsysmt_git_tree=subprocess.check_output(
            ["git", "rev-parse", "HEAD:molsysmt"], cwd=root, text=True
        ).strip(),
        native_sha256=_digest(Path(_rust.__file__).read_bytes()),
        benchmark_sha256=_digest(Path(__file__).read_bytes()),
        loop_recovery_sha256=_digest(
            (root / "benchmarks/loop_recovery.py").read_bytes()
        ),
    )
    policy = {
        "method": "tmol.run_cart_min",
        "optimizer": OPTIMIZER,
        "seed": SEED,
        "pH": 7.4,
        "device": "cpu",
        "precision": "float32",
        "score_function": "beta2016",
        "weights": weights,
        "optimize_hydrogens": False,
        "physical_control": "OpenMM Reference, AMBER14, no cutoff, no constraints, 10 kJ/(mol nm)",
        "overlaps": "vdw heavy atoms, 0.04 nm, exclude bond paths up to 3",
        "junction_clash_distance_nm": 0.18,
    }
    return sf, device, versions, policy


def run():
    import recorda

    sf, device, versions, policy = _setup()
    results = {}
    for name, prepare in [("met_enkephalin", _peptide), ("1vii", _loop)]:
        with recorda.call(
            "benchmarks.tmol_refinement",
            profile="structural_refinement",
            return_recorda=True,
            parameters={"case": name, **policy},
            implementation=versions,
        ) as operation:
            case = _endpoints(*prepare(), sf, device)
            summary = {
                k: v
                for k, v in case.items()
                if k not in ("native_to_pose", "pose_to_native", "variants")
            }
            summary["case_sha256"] = _digest(
                json.dumps(case, sort_keys=True, allow_nan=False).encode()
            )
            operation.output("refinement", summary, structured=True)
        _, view = operation.result(case)
        reopened = recorda.inspect_operation(view.journal_path, view.operation_id)
        if (
            reopened != view
            or reopened.status != "succeeded"
            or reopened.operations[0]["outputs"]["refinement"] != summary
        ):
            raise ValueError("Inconsistent Recorda receipt.")
        results[name] = dict(case, recorda_verified_sha256=summary["case_sha256"])
    return {"versions": versions, "policy": policy, "cases": results}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.write_text(json.dumps(run(), indent=2, allow_nan=False) + "\n")
