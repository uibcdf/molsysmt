"""Resolve a gap, evaluate candidates, and retain the complete attempt ledger."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.amino_acid_templates import family
from molsysmt._private.residue_templates import load_residue_template
from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError

from ._peptide_junctions import group_atom, named_atoms
from ._residue_insertion_plan import plan_insertions, reported_sites, resolve_site

CALLER = "molsysmt.build.model_missing_loop"
_DUPLICATE_TOLERANCE_NM = 1e-4
_MAX_PROVIDER_SEED = 2**31 - 1
_ADJACENT_ANGLE_BOUNDS = np.deg2rad([90.0, 150.0])
_OMEGA_MAX_DEVIATION = np.deg2rad(30.0)
_PLANARITY_REFERENCE = "https://doi.org/10.1002/pro.3330"
_PROMOD3_REFERENCES = (
    {
        "id": "doi:10.1371/journal.pcbi.1008667",
        "type": "article",
        "title": "ProMod3—A versatile homology modelling toolbox",
        "authors": [
            "Studer, G.",
            "Tauriello, G.",
            "Bienert, S.",
            "Biasini, M.",
            "Johner, N.",
            "Schwede, T.",
        ],
        "year": 2021,
        "doi": "10.1371/journal.pcbi.1008667",
        "url": "https://doi.org/10.1371/journal.pcbi.1008667",
        "roles": ["reference_implementation"],
    },
    {
        "id": "doi:10.1110/ps.0242703",
        "type": "article",
        "title": "Cyclic coordinate descent: A robotics algorithm for protein loop closure",
        "authors": ["Canutescu, A. A.", "Dunbrack, R. L. Jr."],
        "year": 2003,
        "doi": "10.1110/ps.0242703",
        "url": "https://doi.org/10.1110/ps.0242703",
        "roles": ["scientific_method"],
    },
)


_PATCHR_REFERENCES = (
    {
        "id": "doi:10.1101/2025.06.14.659707",
        "type": "article",
        "title": "Boltz-2: Towards Accurate and Efficient Binding Affinity Prediction",
        "doi": "10.1101/2025.06.14.659707",
        "url": "https://doi.org/10.1101/2025.06.14.659707",
        "roles": ["scientific_method"],
    },
)


def _gap(molecular_system, missing_residues, detection_report):
    from molsysmt.basic import convert
    from molsysmt.native import MolSys

    if len(missing_residues) != 1:
        raise ArgumentError(
            "missing_residues", caller=CALLER, message="Supply one internal gap."
        )
    source = (
        molecular_system
        if isinstance(molecular_system, MolSys)
        else convert(molecular_system, to_form="molsysmt.MolSys")
    )
    if (
        source.topology is None
        or source.structures is None
        or source.structures.n_structures != 1
        or source.structures._coordinates is None
        or source.chemical_states is None
        or source.chemical_states.n_chemical_states != 1
    ):
        raise StructuralInconsistencyError(
            reason="Loop modeling requires a topology, one coordinate structure and one chemical state.",
            caller=CALLER,
        )
    key, names = next(iter(missing_residues.items()))
    chains = [list(members) for members in source.topology.chain_groups]
    chain, position, _ = resolve_site(
        source.topology,
        chains,
        key,
        names,
        detection_report,
        reported_sites(detection_report, caller=CALLER),
        caller=CALLER,
    )
    if not 0 < position < len(chains[chain]):
        raise ArgumentError(
            "missing_residues",
            caller=CALLER,
            message="Loop modeling requires an observed group on both sides of the gap.",
        )
    if any(
        family(name, None, caller=CALLER, require_context=False) != "standard"
        for name in names
    ):
        raise ArgumentError(
            "missing_residues",
            caller=CALLER,
            message="Supply standard amino-acid names.",
        )
    flanks = chains[chain][position - 1 : position + 1]
    atoms = named_atoms(source.topology)
    for group in flanks:
        if str(source.topology.groups["group_type"].iat[group]) != "amino acid":
            raise StructuralInconsistencyError(
                reason="Both flanks must be observed amino acids.", caller=CALLER
            )
        for name in ("N", "CA", "C"):
            group_atom(atoms, group, name, CALLER)
    coords = source.structures.get_coordinates()
    xyz = puw.get_value(coords, to_unit="nm")[0]
    if not np.isfinite(xyz).all():
        raise StructuralInconsistencyError(
            reason="Loop modeling requires finite environment coordinates.",
            caller=CALLER,
        )
    return source, xyz, key, names, chain, position, [int(group) for group in flanks]


def _graft(source, gaps, report, payload):
    from ._residue_insertion import insert

    plans = plan_insertions(source.topology, gaps, payload, report)
    return insert(source, plans, "intersection")


def _assess(source, gaps, report, payload, cutoff):
    from .assess_peptide_junctions import assess_peptide_junctions

    assembled, correspondence = _graft(source, gaps, report, payload)
    geometry = assess_peptide_junctions(
        assembled,
        correspondence["introduced_group_pairs"],
        selection=correspondence["generated_atom_indices"],
        clash_distance=cutoff,
    )
    return {
        **_screen_geometry(
            assembled, geometry, correspondence["generated_atom_indices"]
        ),
        "atom_map": correspondence["atom_map"],
        "source_to_output_group_indices": correspondence[
            "source_to_output_group_indices"
        ],
    }


def _screen_geometry(system, geometry, generated):
    """Applying the same acceptance profile to native and external candidates."""
    from molsysmt.structure import get_alpha_carbon_chirality

    clashes = geometry["clashes"]["clash_atom_pairs"]
    environment = np.count_nonzero(~np.isin(clashes, generated).all(axis=1))
    angles = geometry["adjacent_angles"]
    omega = np.abs(geometry["omega"])
    lower, upper = _ADJACENT_ANGLE_BOUNDS
    angle_ok = (lower <= angles) & (angles <= upper)
    omega_ok = np.minimum(omega, np.abs(np.pi - omega)) <= _OMEGA_MAX_DEVIATION
    generated_groups = np.unique(system.topology.atoms.group_index.iloc[generated])
    chirality = get_alpha_carbon_chirality(
        system, generated_groups, structure_indices=0
    )
    non_l_centers = generated_groups[
        ~np.isin(chirality["status"][0], ("l_like", "achiral_glycine"))
    ]
    passes = bool(
        geometry["cn_distance_within_bounds"].all()
        and angle_ok.all()
        and omega_ok.all()
        and len(clashes) == 0
        and len(non_l_centers) == 0
    )
    return {
        "passes_geometry_screen": passes,
        "adjacent_angle_within_bounds": angle_ok,
        "omega_planar": omega_ok,
        "non_l_alpha_carbon_group_indices": non_l_centers,
        "environment_clashes": int(environment),
        "within_loop_clashes": int(len(clashes) - environment),
        "geometry": geometry,
    }


def _rescue(source, gaps, detection, candidates, cutoff, directory, deadline):
    from ._loop_refinement import (
        CA_VOLUME_STIFFNESS,
        STEREOCHEMISTRY_MODE,
        STEREOCHEMISTRY_OMEGA_STIFFNESS,
        run_refinement,
    )

    report = {
        "method": "OpenMM",
        "profile": STEREOCHEMISTRY_MODE,
        "omega_stiffness_kj_per_mol": STEREOCHEMISTRY_OMEGA_STIFFNESS,
        "normalized_ca_volume_stiffness_kj_per_mol": CA_VOLUME_STIFFNESS,
        "status": "no_eligible_candidate",
        "attempts": [],
    }
    if any(
        candidate["assessment"]["passes_geometry_screen"] for candidate in candidates
    ):
        report["status"] = "raw_candidate_accepted"
        return report, None
    if monotonic() >= deadline:
        report["status"] = "time_budget"
        return report, None

    key = next(iter(gaps))
    for candidate in candidates:
        if monotonic() >= deadline:
            report["status"] = "time_budget"
            break
        assessment = candidate["assessment"]
        if len(assessment["non_l_alpha_carbon_group_indices"]):
            continue
        index = candidate["candidate_index"]
        entry = {"source_candidate_index": index}
        report["attempts"].append(entry)
        report["status"] = "no_accepted_candidate"
        assembled, correspondence = _graft(
            source, gaps, detection, candidate["residue_coordinates"]
        )
        try:
            result = run_refinement(
                assembled,
                correspondence,
                assessment["geometry"],
                directory / f"refine-{index}",
                deadline,
            )
        except (
            OSError,
            ValueError,
            StructuralInconsistencyError,
            ArgumentError,
        ) as error:
            result = {"status": "not_prepared", "message": str(error)}
        entry.update(
            {name: value for name, value in result.items() if name != "coordinates_nm"}
        )
        if result["status"] == "time_budget" or monotonic() >= deadline:
            entry["status"] = report["status"] = "time_budget"
            break
        if result["status"] != "refined":
            continue

        atoms = assembled.topology.atoms.iloc[correspondence["generated_atom_indices"]]
        residues = {}
        for group, name, point in zip(
            atoms.group_index, atoms.atom_name, result["coordinates_nm"], strict=True
        ):
            residues.setdefault(group, {})[name] = puw.quantity(point, "nm")
        payload = {key: list(residues.values())}
        refined = _assess(source, gaps, detection, payload, cutoff)
        if monotonic() >= deadline:
            entry["status"] = report["status"] = "time_budget"
            break
        if refined["passes_geometry_screen"]:
            entry["status"] = report["status"] = "accepted"
            entry["candidate_index"] = len(candidates)
            return report, {
                "candidate_index": len(candidates),
                "attempt_index": candidate["attempt_index"],
                "refinement_of_candidate_index": index,
                "residue_coordinates": payload,
                "assessment": refined,
            }
        entry["status"] = "rejected_geometry"
    return report, None


def model(
    source,
    gaps,
    detection,
    max_attempts,
    max_seconds,
    random_seed,
    clash_distance,
    engine,
    refinement=None,
):
    from molsysmt import __version__
    from molsysmt._private.scientific_attribution import credit_executed_software
    from molsysmt.native import MolSys, Structures

    if not puw.is_quantity(clash_distance) or not puw.check(
        clash_distance, dimensionality={"[L]": 1}
    ):
        raise ArgumentError("clash_distance", caller=CALLER)
    cutoff = np.asarray(puw.get_value(clash_distance, to_unit="nm"))
    if cutoff.ndim or not np.isfinite(cutoff) or cutoff <= 0:
        raise ArgumentError("clash_distance", caller=CALLER)
    source, xyz, key, names, chain, position, flanks = _gap(source, gaps, detection)
    # One independent coordinate and chemistry view for every validation preview.
    validation = MolSys._from_partial_domains(
        topology=source.topology.copy(),
        chemical_states=source.chemical_states.copy(),
        structures=Structures(coordinates=puw.quantity(xyz[None], "nm")),
    )
    expected = [load_residue_template(name)["atoms"] for name in names]
    candidates, attempts, distinct_positions = [], [], []
    software = {"molsysmt": __version__}
    progress = {"software": software, "stop_reason": "attempt_limit"}
    started = monotonic()
    deadline = started + max_seconds
    with TemporaryDirectory(prefix="molsysmt-loop-") as scratch:
        directory = Path(scratch)
        if engine == "PDBFixer":
            from . import _pdbfixer_loop

            start_seed = (
                int(np.random.default_rng().integers(1, _MAX_PROVIDER_SEED + 1))
                if random_seed is None
                else max(1, random_seed)
            )
            _pdbfixer_loop.stage(directory, source, xyz, chain, position, names)
            proposals = _pdbfixer_loop.attempts(
                directory,
                start_seed,
                _MAX_PROVIDER_SEED,
                max_attempts,
                deadline,
                progress,
            )
            method = "addMissingAtoms"
        else:
            if engine == "ProMod3":
                from . import _promod3_loop as route

                options = {}
                method = "FillFromDatabase + ApplyCCD + ReconstructSidechains"
            else:
                from . import _patchr_loop as route

                seed = (
                    int(np.random.default_rng().integers(0, 2**32))
                    if random_seed is None
                    else random_seed
                )
                options = {
                    "source": source,
                    "gaps": gaps,
                    "detection": detection,
                    "seed": seed,
                }
                method = "Boltz-2 inpainting + observed-flank rigid fit"

            plan = route.stage(directory, source, chain, position, names)
            (directory / "plan.json").write_text(
                json.dumps(plan, allow_nan=False), encoding="utf-8"
            )
            progress["provider_input"] = plan
            progress["provider_route"] = "current_environment_subprocess"
            proposals = route.attempts(
                directory,
                max_attempts,
                deadline,
                progress,
                **options,
            )

        for number, result in enumerate(proposals):
            entry = {
                "attempt_index": number,
                **{
                    name: value
                    for name, value in result.items()
                    if name not in {"residues", "coordinate_unit"}
                },
            }
            attempts.append(entry)
            if result["status"] in {"time_budget", "provider_terminated"}:
                progress["stop_reason"] = result["status"]
                break
            if refinement is not None and monotonic() >= deadline:
                entry["status"] = progress["stop_reason"] = "time_budget"
                break
            if result["status"] != "modelled":
                continue
            residues = result.get("residues", ())
            if len(residues) != len(expected) or any(
                not set(atoms) <= group.keys()
                for atoms, group in zip(expected, residues)
            ):
                entry["status"] = "incomplete_candidate"
                continue
            points = [
                {atom: group[atom] for atom in atoms}
                for atoms, group in zip(expected, residues, strict=True)
            ]
            try:
                positions = np.asarray(
                    [point for row in points for point in row.values()], dtype=float
                )
            except (TypeError, ValueError):
                entry["status"] = "invalid_coordinates"
                continue
            if (
                positions.ndim != 2
                or positions.shape[1] != 3
                or not np.isfinite(positions).all()
            ):
                entry["status"] = "invalid_coordinates"
                continue
            unit = result.get("coordinate_unit", "nm")
            if unit != "nm":
                positions = puw.get_value(puw.quantity(positions, unit), to_unit="nm")
            duplicate = next(
                (
                    index
                    for index, other in enumerate(distinct_positions)
                    if np.max(np.linalg.norm(positions - other, axis=1))
                    <= _DUPLICATE_TOLERANCE_NM
                ),
                None,
            )
            if duplicate is not None:
                entry.update(status="duplicate", candidate_index=duplicate)
                continue
            vectors_nm = iter(positions)
            payload = {
                key: [
                    {name: puw.quantity(next(vectors_nm), "nm") for name in row}
                    for row in points
                ]
            }
            assessment = _assess(validation, gaps, detection, payload, clash_distance)
            if refinement is not None and monotonic() >= deadline:
                entry["status"] = progress["stop_reason"] = "time_budget"
                break
            index = len(candidates)
            entry["candidate_index"] = index
            distinct_positions.append(positions)
            candidates.append(
                {
                    "candidate_index": index,
                    "attempt_index": number,
                    "residue_coordinates": payload,
                    "assessment": assessment,
                }
            )
        if refinement is not None:
            rescue_report, refined = _rescue(
                validation,
                gaps,
                detection,
                candidates,
                clash_distance,
                directory,
                deadline,
            )
            progress["refinement"] = rescue_report
            if rescue_report["status"] == "time_budget":
                progress["stop_reason"] = "time_budget"
            if refined is not None:
                candidates.append(refined)
            for entry in rescue_report["attempts"]:
                software.update(entry.get("software", {}))
    accepted = [
        item["candidate_index"]
        for item in candidates
        if item["assessment"]["passes_geometry_screen"]
    ]
    for entry in attempts:
        software.update(entry.get("software", {}))
    for provider in ("pdbfixer", "openmm"):
        if software.get(provider) is not None:
            method_used = (
                "PDBFixer.addMissingAtoms"
                if engine == "PDBFixer"
                else "OpenMM fixed-environment peptide refinement"
            )
            credit_executed_software(
                provider, software[provider], CALLER, method=method_used
            )
    report = {
        **progress,
        "schema": "molsysmt.loop_modeling@1",
        "engine": engine,
        "method": method,
        "platform": "CUDA" if engine == "PATCHR" else "CPU",
        "status": "accepted_candidates" if accepted else "no_accepted_candidate",
        "max_attempts": max_attempts,
        "max_seconds": max_seconds,
        "elapsed_seconds": monotonic() - started,
        "random_seed": random_seed,
        "attempts": attempts,
        "accepted_candidate_indices": accepted,
        "source_chain_index": chain,
        "source_insertion_position": position,
        "source_flank_group_indices": flanks,
        "source_structure_index": 0,
        "missing_residue_names": list(names),
        "clash_cutoff": {"value": float(cutoff), "unit": "nm"},
        "geometry_screen": {
            "adjacent_angle_bounds": {
                "values": _ADJACENT_ANGLE_BOUNDS.copy(),
                "unit": "rad",
            },
            "omega_max_deviation_from_planarity": {
                "value": _OMEGA_MAX_DEVIATION,
                "unit": "rad",
            },
            "omega_reference": _PLANARITY_REFERENCE,
        },
        "duplicate_tolerance": {"value": _DUPLICATE_TOLERANCE_NM, "unit": "nm"},
    }
    if "patchr" in software or "promod3" in software:
        from molsysmt._private.scientific_attribution import (
            attach_scientific_attribution,
        )

        references = _PATCHR_REFERENCES if engine == "PATCHR" else _PROMOD3_REFERENCES
        attach_scientific_attribution(report, CALLER, references=references)
    return {"candidates": candidates, "report": report}
