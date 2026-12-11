import warnings
from itertools import product

import numpy as np
from depdigest import dep_digest

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.argdigest.residue_insertions import DIGEST_OPTIONS
from molsysmt._private.residue_templates import load_residue_template
from molsysmt._private.smonitor import (
    ArgumentError,
    StructuralAttributeDropWarning,
    StructuralInconsistencyError,
)
from molsysmt._recorda import captures_outputs, record_execution, recorded_call

_CALLER = "molsysmt.build.model_terminal_segment"
_BACKBONE = ("N", "CA", "C")


@recorded_call(_CALLER, "molecular_preparation")
@arg_digest(**DIGEST_OPTIONS)
@dep_digest("Bio")
def model_terminal_segment(
    molecular_system,
    missing_residues,
    *,
    detection_report=None,
    anchor_source=None,
    clash_distance="0.18 nm",
    max_attempts=1,
    return_recorda=False,
    skip_digestion=False,
):
    """Generating and assessing a peptide segment attached to one terminal flank.

    Parameters
    ----------
    molecular_system : molecular system
        Input with one coordinate structure, one chemical state and a peptide
        group inventory.
    missing_residues : dict
        One (chain_index, insertion_position) key with the sequence of standard
        three-letter residue names, in the format of add_missing_residues.
    detection_report : dict or None, default=None
        Source correspondence from get_missing_residues(return_report=True).
    anchor_source : dict or None, default=None
        Caller-supplied provenance of the receiver flank, such as its entry,
        chain and whether the coordinates were observed or reconstructed.
    clash_distance : quantity or str, default='0.18 nm'
        Positive heavy-atom distance cutoff for assessing the inserted segment.
    max_attempts : int, default=1
        Positive search budget including the initial fit. Larger values enable
        a deterministic search over side chains of modeled residues involved
        in short contacts. The backbone and receiver stay fixed.
    return_recorda : bool, default=False
        Return the ordinary result and a Recorda operation record as a pair.
    skip_digestion : bool, default=False
        Skip argument digestion for already validated inputs.

    Returns
    -------
    dict or tuple
        An assessed candidate in 'residue_coordinates', ready to pass to
        add_missing_residues, and a 'report'. The report includes a status,
        reasons, engine, flank, fit, peptide geometry, chirality and atom map
        for a staged insertion. The coordinates are available after a
        failed geometry screen for inspection. A failed construction has
        'residue_coordinates' set to None.
        With max_attempts greater than one, 'candidates' lists the initial
        attempt at index zero and all attempted alternatives, each with its
        own 'report' and 'residue_coordinates'. The original result stays at
        the top level. Its report adds 'search' with the attempt count, limit,
        stopping reason and indices passing the geometry screen.
        With return_recorda=True the second member of the pair is the record.

    Raises
    ------
    ArgumentError
        If the request does not identify a supported terminal segment or the
        clash cutoff or attempt budget is invalid.
    StructuralInconsistencyError
        If the receiver lacks the chemical state required for staging.

    Notes
    -----
    Biopython proposes the initial internal-coordinate conformation.
    The fit uses N, CA and C from the immediate flank. The report marks the
    result as modeled with uncalibrated positional uncertainty. The initial
    screen expects trans peptide bonds, adjacent angles from 90 to 150 degrees,
    L-like alpha carbons or glycine, and no short nonbonded contacts between
    heavy atoms or atoms with missing elements. Contacts involving an atom
    with a missing element are flagged for review.
    Coordinates must already be whole. The caller decides whether to insert or
    refine a candidate. The receiver and its preparation history are untouched.

    The optional MolSysMT search uses Top8000 chi centers for generated
    side chains with a movable atom in an initial contact. It visits their
    combinations in segment order, with the last group varying fastest and
    centers in library frequency order. Each attempt starts from the fit.
    Ring closure in proline and backbone contacts require other methods.
    The attempt limit includes failed proposals. Inspect all outcomes before
    choosing a candidate for insertion.

    See Also
    --------
    molsysmt.build.get_missing_residue_coordinates_from_template
        Transferring coordinates from a supplied donor structure.
    molsysmt.build.add_missing_residues
        Inserting explicit coordinates and reporting correspondence.

    Examples
    --------
    >>> import molsysmt as msm
    >>> peptide = msm.build.build_peptide("AlaSerLysPro")
    >>> result = msm.build.model_terminal_segment(peptide, {(0, 0): ["MET"]})
    >>> result["report"]["status"]
    'passes_geometry_screen'

    .. admonition:: User guide

       :ref:`Tutorial_Model_terminal_segment`

    .. versionadded:: Unreleased
    """
    from Bio import __version__ as biopython_version
    from Bio.PDB.PICIO import read_PIC_seq
    from Bio.Seq import Seq
    from Bio.SeqRecord import SeqRecord

    from molsysmt import __version__, convert
    from molsysmt._private.amino_acid_templates import family
    from molsysmt._private.scientific_attribution import credit_executed_software
    from molsysmt.element.group.amino_acid.codes import aa3_to_aa1
    from molsysmt.topology._named_atoms import named_atoms

    from ._peptide_junctions import group_atom
    from ._residue_insertion_plan import reported_sites, resolve_site
    from ._residue_template_transfer import _fit, _single_structure
    from .add_missing_residues import add_missing_residues

    if len(missing_residues) != 1:
        raise ArgumentError("missing_residues", caller=_CALLER)
    if not puw.is_quantity(clash_distance) or not puw.check(
        clash_distance, dimensionality={"[L]": 1}
    ):
        raise ArgumentError("clash_distance", caller=_CALLER)
    cutoff = np.asarray(puw.get_value(clash_distance, to_unit="nm"))
    if cutoff.ndim or not np.isfinite(cutoff) or cutoff <= 0:
        raise ArgumentError("clash_distance", caller=_CALLER)
    source = _single_structure(molecular_system, "molecular_system")
    if source.chemical_states is None or source.chemical_states.n_chemical_states != 1:
        raise StructuralInconsistencyError(
            reason="Terminal modeling requires one chemical state.", caller=_CALLER
        )
    topology = source.topology
    chains = [list(groups) for groups in topology.chain_groups]
    key, names = next(iter(missing_residues.items()))
    chain, position, _ = resolve_site(
        topology,
        chains,
        key,
        names,
        detection_report,
        reported_sites(detection_report, caller=_CALLER),
        caller=_CALLER,
    )
    n_terminal = position == 0
    if not n_terminal and position != len(chains[chain]):
        raise ArgumentError(
            "missing_residues", caller=_CALLER, message="Supply a terminal gap."
        )
    anchor = chains[chain][0 if n_terminal else -1]
    anchor_name = topology.groups["group_name"].iat[anchor]
    if any(
        family(name, None, caller=_CALLER, require_context=False) != "standard"
        or name not in aa3_to_aa1
        for name in (*names, anchor_name)
    ):
        raise ArgumentError(
            "missing_residues",
            caller=_CALLER,
            message="The segment and immediate flank require standard amino-acid names.",
        )
    sequence = [*names, anchor_name] if n_terminal else [anchor_name, *names]
    letters = "".join(aa3_to_aa1[name] for name in sequence)
    report = dict(
        schema="molsysmt.terminal_segment_model@1",
        engine="Biopython",
        software={"molsysmt": __version__, "biopython": biopython_version},
        method="internal_coordinates_rigid_fit",
        donor_sequence=letters,
        coordinate_evidence="modeled",
        positional_uncertainty="uncalibrated",
        source_structure_index=0,
        source_chain_index=chain,
        source_insertion_position=position,
        terminus="N" if n_terminal else "C",
        anchor={"group_index": anchor, "source": anchor_source},
    )
    try:
        receiver_atoms = named_atoms(topology)
        receiver_fit = [
            group_atom(receiver_atoms, anchor, name, _CALLER) for name in _BACKBONE
        ]
        report["anchor"]["atom_indices"] = receiver_fit
        fragment = read_PIC_seq(SeqRecord(Seq(letters), id="MODEL:A"))
        if fragment is None:
            raise ValueError("Biopython returned no internal-coordinate structure.")
        fragment.internal_to_atom_coordinates()
        credit_executed_software(
            "biopython", biopython_version, _CALLER, method="read_PIC_seq"
        )
        donor = convert(fragment, to_form="molsysmt.MolSys")
        donor_atoms = named_atoms(donor.topology)
        donor_anchor = len(names) if n_terminal else 0
        donor_fit = [
            group_atom(donor_atoms, donor_anchor, name, _CALLER) for name in _BACKBONE
        ]
        segment = []
        for index, name in enumerate(names):
            group = index if n_terminal else index + 1
            expected = list(load_residue_template(name)["atoms"])
            if (
                not n_terminal
                and index == len(names) - 1
                and "OXT" in donor_atoms[group]
            ):
                expected.append("OXT")
            segment.append(
                {
                    atom: group_atom(donor_atoms, group, atom, _CALLER)
                    for atom in expected
                }
            )
        points, rmsd = _fit(
            source,
            donor,
            receiver_fit,
            donor_fit,
            [atom for group in segment for atom in group.values()],
        )
        rows = iter(puw.quantity(points, "nm"))
        payload = {key: [{name: next(rows) for name in group} for group in segment]}
        report["fit"] = {
            "atom_pairs": np.column_stack((receiver_fit, donor_fit)),
            "rmsd": puw.quantity(rmsd, "nm"),
        }
        with warnings.catch_warnings(record=True) as captured:
            warnings.simplefilter("always", StructuralAttributeDropWarning)
            staged = add_missing_residues(
                source,
                missing_residues,
                payload,
                detection_report=detection_report,
                return_report=True,
            )
        report["attribute_warnings"] = [
            str(w.message)
            for w in captured
            if isinstance(w.message, StructuralAttributeDropWarning)
        ]
        for warning in captured:
            if not isinstance(warning.message, StructuralAttributeDropWarning):
                warnings.warn_explicit(
                    warning.message, warning.category, warning.filename, warning.lineno
                )
    except (StructuralInconsistencyError, ArgumentError, ValueError) as error:
        report.update(status="candidate_unavailable", reasons=[str(error)])
        payload = staged = None
    else:
        assessment = _assess(staged, clash_distance, staged["report"]["geometry"])
        report = {**report, **assessment}

    result = {"residue_coordinates": payload, "report": report}
    if max_attempts > 1:
        _search(result, staged, key, max_attempts, clash_distance)
    if captures_outputs():
        _record_terminal_segment(result, max_attempts, float(cutoff))
    return result


def _assess(staged, clash_distance, geometry=None):
    from molsysmt.structure import get_alpha_carbon_chirality

    from .assess_peptide_junctions import assess_peptide_junctions

    candidate, insertion = staged["molecular_system"], staged["report"]
    generated = insertion["generated_atom_indices"]
    cutoff = float(puw.get_value(clash_distance, to_unit="nm"))
    if geometry is None or cutoff != geometry["clashes"]["clash_distance"]:
        geometry = assess_peptide_junctions(
            candidate,
            insertion["introduced_group_pairs"],
            selection=generated,
            clash_distance=clash_distance,
        )
    groups = np.flatnonzero(insertion["output_to_source_group_indices"] == -1)
    chirality = get_alpha_carbon_chirality(candidate, groups, structure_indices=0)
    angle_ok = (geometry["adjacent_angles"] >= np.pi / 2) & (
        geometry["adjacent_angles"] <= 5 * np.pi / 6
    )
    trans = np.pi - np.abs(geometry["omega"]) <= np.pi / 6
    pairs = geometry["clashes"]["clash_atom_pairs"]
    internal = np.isin(pairs, generated).all(axis=1)
    checks = {
        "cn_distance_outside_bounds": geometry["cn_distance_within_bounds"].all(),
        "adjacent_angle_outside_bounds": angle_ok.all(),
        "non_trans_peptide_bond": trans.all(),
        "alpha_carbon_geometry": np.isin(
            chirality["status"], ("l_like", "achiral_glycine")
        ).all(),
        "within_segment_contacts": not internal.any(),
        "fixed_environment_contacts": internal.all(),
        "contacts_with_unknown_elements": not len(
            geometry["clashes"]["unknown_element_contact_atom_indices"]
        ),
    }
    reasons = [name for name, passed in checks.items() if not passed]
    return dict(
        status="requires_review" if reasons else "passes_geometry_screen",
        reasons=reasons,
        geometry=geometry,
        trans=trans,
        chirality=chirality,
        within_segment_contact_atom_pairs=pairs[internal],
        fixed_environment_contact_atom_pairs=pairs[~internal],
        atom_map=insertion["atom_map"],
        removed_atom_indices=insertion["removed_atom_indices"],
    )


def _search(result, staged, key, max_attempts, clash_distance):
    """Keep the initial proposal available even when an alternative passes."""
    report = result["report"]
    candidates = [dict(candidate_index=0, **result)]
    result["candidates"] = candidates
    search = {"max_attempts": max_attempts}
    result["report"] = {**report, "search": search}
    if staged is None:
        stop = "candidate_unavailable"
    elif not len(report["geometry"]["clashes"]["clash_atom_pairs"]):
        stop = "no_contacts"
    else:
        stop = _sample_rotamers(staged, key, candidates, search, clash_distance)
    search.update(
        stop_reason=stop,
        n_attempts=len(candidates),
        passing_candidate_indices=[
            item["candidate_index"]
            for item in candidates
            if item["report"]["status"] == "passes_geometry_screen"
        ],
    )


def _sample_rotamers(staged, key, candidates, search, clash_distance):
    """Reassess poses on one staged hierarchy, addressing atoms by group and name."""
    from molsysmt._private.scientific_attribution import attach_scientific_attribution

    from . import _side_chain_rotamers as rotamers

    model, insertion = staged["molecular_system"], staged["report"]
    original = candidates[0]["report"]
    contacts = original["geometry"]["clashes"]["clash_atom_pairs"]
    site = insertion["insertions"][0]
    groups = site["output_group_indices"]
    atoms = model.topology.atoms
    indices = {group: {} for group in groups}
    generated = insertion["generated_atom_indices"]
    for local, index in enumerate(generated):
        indices[atoms["group_index"].iat[index]][atoms["atom_name"].iat[index]] = local
    contacting = set(np.flatnonzero(np.isin(generated, contacts)))
    targets = []
    for group, name in zip(groups, site["names"], strict=True):
        if contacting.isdisjoint(indices[group].values()):
            continue
        target = rotamers.contact_rotamers(
            load_residue_template(name), indices[group], contacting
        )
        if target is not None:
            targets.append((group, name, *target))
    if not targets:
        return "no_rotatable_contact"

    initial = puw.get_value(
        model.structures.get_coordinates(indices=generated), to_unit="nm"
    )[0]
    provenance = dict(
        engine="MolSysMT",
        initial_engine=original["engine"],
        method="top8000_side_chain_rotamers",
        software=original["software"],
    )
    attach_scientific_attribution(provenance, _CALLER, rotamers.references())
    search["rotamer_reference_sha256"] = rotamers._library()[1]
    for combination in product(*(target[-1] for target in targets)):
        if len(candidates) == search["max_attempts"]:
            return "attempt_limit"
        xyz, choices = rotamers.apply_centers(initial, targets, combination)
        if xyz is None:
            report = dict(
                **provenance,
                schema=original["schema"],
                anchor=original["anchor"],
                status="candidate_unavailable",
                reasons=["degenerate_torsion"],
            )
            payload = None
        else:
            model.structures.set_coordinates(
                indices=generated,
                structure_indices=[0],
                value=puw.quantity(xyz[None], "nm"),
            )
            report = {**original, **provenance, **_assess(staged, clash_distance)}
            payload = {
                key: [
                    {
                        atom: puw.quantity(xyz[index], "nm")
                        for atom, index in indices[group].items()
                    }
                    for group in groups
                ]
            }
        report["rotamers"] = choices
        candidates.append(
            dict(
                candidate_index=len(candidates),
                residue_coordinates=payload,
                report=report,
            )
        )
    return "rotamers_exhausted"


def _record_terminal_segment(result, max_attempts, cutoff):
    """Keep bounded evidence of proposals, including unsuccessful screens."""
    report = result["report"]
    anchor = report["anchor"]
    source = anchor["source"] or {}
    candidates = result.get("candidates", [result])
    summaries = []
    for index, item in enumerate(candidates[:16]):
        assessment = item["report"]
        rotamers = assessment.get("rotamers", [])
        summary = {
            "candidate_index": index,
            "engine": assessment["engine"],
            "method": assessment["method"],
            "status": assessment["status"],
            "reasons": [reason[:256] for reason in assessment["reasons"]],
            "n_rotamers": len(rotamers),
            "rotamers": rotamers[:16],
        }
        if "geometry" in assessment:
            summary.update(
                n_junctions=len(assessment["trans"]),
                n_non_trans=int(np.count_nonzero(~assessment["trans"])),
                n_l_like=int(
                    np.count_nonzero(assessment["chirality"]["status"] == "l_like")
                ),
                n_fixed_contacts=len(
                    assessment["fixed_environment_contact_atom_pairs"]
                ),
                n_internal_contacts=len(
                    assessment["within_segment_contact_atom_pairs"]
                ),
            )
        summaries.append(summary)
    record_execution(
        "terminal_segment",
        schema=report["schema"],
        software=report["software"],
        source_chain_index=report["source_chain_index"],
        source_insertion_position=report["source_insertion_position"],
        terminus=report["terminus"],
        coordinate_evidence=report["coordinate_evidence"],
        anchor_group_index=int(anchor["group_index"]),
        anchor_atom_indices=[int(i) for i in anchor.get("atom_indices", ())],
        anchor_source={
            key: value
            for key, value in source.items()
            if key
            in {"origin", "status", "source", "structure_ref", "chain_id", "group_id"}
            and isinstance(value, (str, int))
            and len(str(value)) <= 256
        },
        fit_rmsd_nm=float(puw.get_value(report["fit"]["rmsd"], to_unit="nm"))
        if "fit" in report
        else None,
        clash_distance_nm=cutoff,
        max_attempts=max_attempts,
        rotamer_reference_sha256=report.get("search", {}).get(
            "rotamer_reference_sha256"
        ),
        n_attempts=len(candidates),
        stop_reason=report.get("search", {}).get("stop_reason", "single_fit"),
        candidates=summaries,
    )
