"""Explicit, bounded alternatives for complete native side chains."""

from itertools import islice
from math import prod

import numpy as np
import pandas as pd
from smonitor import signal

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.argdigest.steric import DIGEST_OPTIONS
from molsysmt._private.smonitor import ArgumentError
from molsysmt._recorda import (
    captures_outputs,
    record_execution,
    record_selection,
    recorded_call,
)
from molsysmt.structure._steric import StericScreen

from . import _complete_side_chains as sites
from . import _side_chain_rotamers as library

_CALLER = "molsysmt.build.sample_side_chain_rotamers"


def _finish(report, systems, status):
    report["status"] = status
    if captures_outputs():
        record_selection(
            "rotamer_axes",
            group_indices=report["group_indices"],
            mobile_atom_indices=report["mobile_atom_indices"],
        )
        facts = {
            key: report[key]
            for key in (
                "status",
                "method",
                "move_existing",
                "max_attempts",
                "max_candidates",
                "attempts",
                "search_size",
                "budget_exhausted",
                "rejected",
                "stop_reason",
                "rotamer_reference_sha256",
            )
        }
        for key, pose in [
            ("baseline", report["baseline"]),
            *[
                (f"candidate_{i}", c["contacts"])
                for i, c in enumerate(report["candidates"][:8])
            ],
        ]:
            if pose is not None:
                facts[key] = {
                    k: pose[k]
                    for k in (
                        "status",
                        "structure_index",
                        "chemical_state_index",
                        "n_overlaps",
                        "max_overlap_nm",
                        "n_fixed_overlaps",
                        "overlap_threshold_nm",
                        "exclude_bonded_within",
                        "hydrogen_model",
                    )
                }
                facts[key]["witnesses"] = pose["witnesses"][:3]
        facts["n_candidates"] = len(systems)
        facts["changed_atom_indices"] = [
            c["changed_atom_indices"][:64] for c in report["candidates"][:8]
        ]
        facts["changed_counts"] = [
            len(c["changed_atom_indices"]) for c in report["candidates"][:8]
        ]
        facts["rotamers"] = [c["rotamers"][:8] for c in report["candidates"][:8]]
        record_execution("side_chain_rotamers", **facts)
    return {"molecular_systems": systems, "report": report}


def _score(contacts):
    return (
        contacts["n_overlaps"],
        contacts["max_overlap_nm"] if contacts["n_overlaps"] else 0.0,
    )


@signal(tags=["api", "build"])
@recorded_call(_CALLER, "molecular_preparation")
@arg_digest(**DIGEST_OPTIONS)
def sample_side_chain_rotamers(
    molecular_system,
    group_indices,
    *,
    move_existing=False,
    max_attempts=32,
    max_candidates=3,
    overlap_threshold="0.04 nm",
    include_hydrogens=False,
    max_witnesses=20,
    skip_digestion=False,
    return_recorda=False,
):
    """Proposing rotamers for complete side chains in a fixed Cartesian environment.

    Parameters
    ----------
    molecular_system : molecular system
        Native MolSys with one whole structure and one assigned chemical state.
    group_indices : int, list, tuple or numpy.ndarray
        Distinct source indices of complete amino acids to sample jointly.
    move_existing : bool, default=False
        Enable proposals in independent copies. The default assesses only the input.
    max_attempts : int, default=32
        Positive bound on combinations examined in addition to the baseline.
    max_candidates : int, default=3
        Positive bound on retained alternatives, ranked by overlap count and peak.
    overlap_threshold : quantity or str, default='0.04 nm'
        Inclusive signed overlap used for both the baseline and trial poses.
    include_hydrogens : bool, default=False
        Score supplied hydrogen atoms. Attached hydrogens always follow rotations.
    max_witnesses : int, default=20
        Maximum number of examples per contact list and pose.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    return_recorda : bool, default=False
        Return the operation's Recorda view alongside the result.

    Returns
    -------
    dict or tuple
        Independent proposals in molecular_systems, with corresponding evidence
        in report['candidates'] and the original screen in report['baseline'].
        When requested the Recorda view accompanies this dictionary.

    Raises
    ------
    ArgumentError
        For invalid source axes, limits or a non-native input.

    Notes
    -----
    The geometric ranking compares all selected groups against the full system,
    excluding paths of up to three stored bonds. No periodic reconstruction,
    energy calculation, relaxation or acceptance is performed.

    See Also
    --------
    molsysmt.structure.get_steric_overlaps
    molsysmt.build.model_terminal_segment

    Examples
    --------
    >>> import molsysmt as msm
    >>> system = msm.build.build_peptide("AceSerNme")
    >>> result = msm.build.sample_side_chain_rotamers(system, [1])
    >>> result["report"]["status"], result["molecular_systems"]
    ('baseline_only', [])

    .. admonition:: User guide

       See :ref:`Tutorial_Sample_side_chain_rotamers` for motion and search limits.

    .. versionadded:: Unreleased
    """
    from molsysmt import __version__
    from molsysmt.chemical_states import get_bondgraph
    from molsysmt.native import MolSys

    system = molecular_system
    if not isinstance(system, MolSys):
        raise ArgumentError("molecular_system", caller=_CALLER)
    if max(group_indices) >= len(system.topology.groups):
        raise ArgumentError("group_indices", caller=_CALLER)
    report = dict(
        software={"molsysmt": __version__},
        schema="molsysmt.side_chain_rotamers/1",
        group_indices=group_indices,
        method="top8000_fixed_backbone",
        ranking=["n_overlaps", "peak_among_hits_nm", "attempt"],
        move_existing=move_existing,
        max_attempts=max_attempts,
        max_candidates=max_candidates,
        search_size=0,
        attempts=0,
        budget_exhausted=False,
        stop_reason=None,
        baseline=None,
        candidates=[],
        mobile_atom_indices=[],
        rejected={},
        rotamer_reference_sha256=None,
        atom_map=list(range(len(system.topology.atoms))),
        group_map=list(range(len(system.topology.groups))),
        chain_map=list(range(len(system.topology.chains))),
    )
    if (
        system.structures is None
        or system.chemical_states is None
        or system.structures.n_structures != 1
        or system.chemical_states.n_chemical_states != 1
        or pd.isna(system._get_structure_chemical_state_indices([0])[0])
    ):
        report["stop_reason"] = "requires_one_structure_and_state"
        return _finish(report, [], "unsupported")
    if system.structures.coordinates is None:
        report["stop_reason"] = "missing_coordinates"
        return _finish(report, [], "unevaluated")
    graph = get_bondgraph(system, chemical_state="structure", structure_indices=[0])
    xyz = np.asarray(
        puw.get_value(system.structures.coordinates, to_unit="nm")[0], dtype=float
    )
    targets = []
    mobile = set()
    unavailable = {}
    for group in group_indices:
        site, reason = sites.target(system, graph, group, xyz)
        if reason:
            unavailable[str(group)] = reason
        else:
            targets.append(site)
            mobile.update(site[2][site[3][0][1]].tolist())
    report["mobile_atom_indices"] = sorted(mobile)
    atoms = system.topology.atoms
    selected = atoms.index[atoms.group_index.isin(group_indices)].to_numpy(dtype=int)
    screen = StericScreen(
        system,
        selected,
        "all",
        structure_index=0,
        radius_definition="vdw",
        overlap_threshold=overlap_threshold,
        exclude_bonded_within=3,
        excluded_pairs=[],
        exception_pairs=[],
        include_hydrogens=include_hydrogens,
        mobile_selection=sorted(mobile),
        pbc=False,
        max_witnesses=max_witnesses,
        syntax="MolSysMT",
    )
    baseline = report["baseline"] = screen.evaluate(xyz)
    report["fixed_collision"] = bool(baseline["n_fixed_overlaps"])
    report["unavailable_groups"] = unavailable
    if unavailable:
        report["stop_reason"] = next(iter(unavailable.values()))
        return _finish(report, [], "unsupported")
    if baseline["status"] != "evaluated" or not np.isfinite(xyz).all():
        report["stop_reason"] = "incomplete_geometry_or_radii"
        return _finish(report, [], "unevaluated")
    if not move_existing:
        report["stop_reason"] = "motion_not_requested"
        return _finish(report, [], "baseline_only")

    from molsysmt._private.scientific_attribution import attach_scientific_attribution

    attach_scientific_attribution(report, _CALLER, library.references())
    report["rotamer_reference_sha256"] = library._library()[1]
    report["search_size"] = prod(len(t[-1]) + 1 for t in targets) - 1
    retained = []
    for active, rows in islice(sites.combinations(targets), max_attempts):
        report["attempts"] += 1
        pose, choices = library.apply_centers(xyz, active, rows)
        reason = sites.check_pose(xyz, pose, active, graph, mobile)
        if reason:
            report["rejected"][reason] = report["rejected"].get(reason, 0) + 1
            continue
        contacts = screen.evaluate(pose)
        score = _score(contacts)
        if len(retained) >= max_candidates and score >= retained[-1][0]:
            continue
        changed = np.flatnonzero(np.any(pose != xyz, axis=1))
        candidate = dict(
            attempt=report["attempts"],
            rotamers=choices,
            changed_atom_indices=changed.tolist(),
            contacts=contacts,
            improved=score < _score(baseline),
            max_overlap_increased=(
                contacts["max_overlap_nm"] is not None
                and contacts["max_overlap_nm"] > baseline["max_overlap_nm"] + 1e-12
            ),
            chirality_preserved=True,
            bond_lengths_preserved=True,
        )
        retained.append((score, candidate, pose[changed]))
        retained.sort(key=lambda item: item[0])
        del retained[max_candidates:]
    report["budget_exhausted"] = report["attempts"] < report["search_size"]
    report["stop_reason"] = (
        "budget_exhausted" if report["budget_exhausted"] else "search_complete"
    )
    systems = []
    for _, evidence, coordinates in retained:
        copy = system.copy()
        copy.structures.set_coordinates(
            indices=evidence["changed_atom_indices"],
            value=puw.quantity(coordinates[None], "nm"),
        )
        systems.append(copy)
        report["candidates"].append(evidence)
    if report["fixed_collision"]:
        status = "fixed_collision"
    elif retained and retained[0][1]["improved"]:
        status = "improved"
    elif report["budget_exhausted"]:
        status = "budget_exhausted"
    else:
        status = "no_improvement"
    return _finish(report, systems, status)
