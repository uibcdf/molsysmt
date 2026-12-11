"""Mapping, fitting, and measuring an explicitly requested missing segment."""

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.amino_acid_templates import family
from molsysmt._private.residue_templates import load_residue_template
from molsysmt._private.smonitor import (
    ArgumentConflictError,
    ArgumentError,
    StructuralInconsistencyError,
)

from ._peptide_junctions import group_atom, measure_junctions, named_atoms
from ._residue_insertion_plan import reported_sites, resolve_site

CALLER = "molsysmt.build.get_missing_residue_coordinates_from_template"


def _single_structure(system, argument):
    from molsysmt.basic import convert
    from molsysmt.native import MolSys

    native = (
        system
        if isinstance(system, MolSys)
        else convert(system, to_form="molsysmt.MolSys")
    )
    if (
        native.topology is None
        or native.structures is None
        or native.structures.n_structures != 1
        or native.structures._coordinates is None
    ):
        raise ArgumentError(
            argument,
            caller=CALLER,
            message="Supply a topology and exactly one coordinate structure.",
        )
    return native


def _alignment_map(completed, donor_sequence, alignment_index):
    from molsysmt.topology import get_sequence_alignment

    try:
        aligned, aligned_donor = get_sequence_alignment(
            "amino_acids_1:" + completed,
            reference_molecular_system="amino_acids_1:" + donor_sequence,
            alignment_index=alignment_index,
        )
    except IndexError as error:
        raise ArgumentError(
            "alignment_index", caller=CALLER, value=alignment_index, cause=error
        ) from error
    matched = np.full(len(completed), -1, dtype=np.int64)
    query = donor = 0
    for query_letter, donor_letter in zip(aligned, aligned_donor, strict=True):
        if query_letter != "-":
            if donor_letter != "-":
                matched[query] = donor
            query += 1
        donor += donor_letter != "-"
    return matched


def _gap_flanks(observed, positions, insert_at, n_inserted, flank_size):
    """Use contiguous aligned groups on both available sides of the gap."""
    transfer_end = insert_at + n_inserted
    left = []
    for offset in range(1, min(flank_size, insert_at) + 1):
        expected = positions[insert_at] - offset
        if expected < 0 or positions[insert_at - offset] != expected:
            break
        left.append((int(observed[insert_at - offset]), int(expected)))
    right = []
    for offset in range(min(flank_size, len(observed) - insert_at)):
        expected = positions[transfer_end - 1] + 1 + offset
        if positions[transfer_end + offset] != expected:
            break
        right.append((int(observed[insert_at + offset]), int(expected)))
    if (insert_at and not left) or (insert_at < len(observed) and not right):
        raise StructuralInconsistencyError(
            reason="The template segment must be adjacent to each observed junction in the alignment.",
            caller=CALLER,
        )
    return left[::-1] + right


def _coords(structures, indices):
    """Read only selected atoms from a single structure, in canonical length units."""
    coordinates = structures.get_coordinates(indices=indices, structure_indices=[0])
    values = puw.get_value(coordinates, to_unit="nm")[0]
    if not np.isfinite(values).all():
        raise StructuralInconsistencyError(
            reason="Template transfer requires finite coordinates for its selected atoms.",
            caller=CALLER,
        )
    return values


def _fit(receiver, donor, receiver_fit, donor_fit, segment_atoms):
    from molsysmt.native import Structures
    from molsysmt.structure import least_rmsd_fit

    reference = _coords(receiver.structures, receiver_fit)
    moving = _coords(donor.structures, donor_fit + segment_atoms)
    work = Structures(coordinates=puw.quantity(moving[None], "nm"))
    anchors = np.arange(len(receiver_fit), dtype=np.int64)
    least_rmsd_fit(
        work,
        selection_fit=anchors,
        reference_molecular_system=Structures(
            coordinates=puw.quantity(reference[None], "nm")
        ),
        reference_selection_fit=anchors,
        in_place=True,
        use_gpu=False,
        precision="double",
    )
    transformed = puw.get_value(work.get_coordinates(), to_unit="nm")[0]
    deviation = transformed[: len(anchors)] - reference
    rmsd = float(np.sqrt(np.mean(np.sum(deviation * deviation, axis=1))))
    return transformed[len(anchors) :], rmsd


def _junction_geometry(
    receiver, receiver_atoms, observed, insert_at, segment_groups, payload
):
    from molsysmt.native import Structures

    junctions, point_quartets = [], []
    for side, position, offset, observed_names, candidate_names in (
        ("previous", insert_at - 1, 0, ("CA", "C"), ("N", "CA")),
        ("next", insert_at, -1, ("N", "CA"), ("CA", "C")),
    ):
        if 0 <= position < len(observed):
            group = int(observed[position])
            source_pair = _coords(
                receiver.structures,
                [
                    group_atom(receiver_atoms, group, name, CALLER)
                    for name in observed_names
                ],
            )
            candidate_pair = np.stack(
                [
                    puw.get_value(payload[offset][name], to_unit="nm")
                    for name in candidate_names
                ]
            )
            pair = (
                (source_pair, candidate_pair)
                if side == "previous"
                else (candidate_pair, source_pair)
            )
            point_quartets.extend(np.concatenate(pair, axis=0))
            junctions.append(
                {
                    "side": side,
                    "source_group_index": group,
                    "template_group_index": int(segment_groups[offset]),
                }
            )
    coords = Structures(
        coordinates=puw.quantity(np.asarray(point_quartets)[None], "nm")
    )
    quartets = np.arange(len(point_quartets), dtype=np.int64).reshape(-1, 4)
    return junctions, measure_junctions(coords, quartets)


def _confidence_subset(confidence, indices, n_groups):
    argument = "template_confidence"
    result = {"template_group_indices": indices, "plddt": None, "pae": None}
    if confidence is None:
        return result
    try:
        if confidence.get("plddt") is not None:
            scores = np.asarray(confidence["plddt"], dtype=float)
            if scores.shape != (n_groups,):
                raise ValueError("pLDDT must have one score per template group.")
            scores = scores[indices]
            if not np.isfinite(scores).all() or np.any((scores < 0) | (scores > 100)):
                raise ValueError(
                    "Selected pLDDT values must be finite and between 0 and 100."
                )
            result["plddt"] = scores
        if confidence.get("pae") is not None:
            pae = confidence["pae"]
            if not puw.check(
                pae, dimensionality={"[L]": 1}, shape=(n_groups, n_groups)
            ):
                raise ValueError(
                    "PAE must be a length quantity on two template group axes."
                )
            values = np.asarray(puw.get_value(pae))[np.ix_(indices, indices)]
            values = puw.get_value(
                puw.quantity(values, puw.get_unit(pae)), to_unit="nm"
            )
            if not np.isfinite(values).all() or np.any(values < 0):
                raise ValueError("Selected PAE values must be finite and nonnegative.")
            result["pae"] = {"values": values, "unit": "nm"}
    except (TypeError, ValueError) as error:
        raise ArgumentError(argument, caller=CALLER, cause=error) from error
    return result


def transfer(
    molecular_system,
    missing_residues,
    template,
    template_chain_index,
    flank_size,
    fit_atom_names,
    alignment_index,
    detection_report,
    template_source,
    template_confidence,
    max_alignments,
    max_alignment_cells,
):
    from molsysmt import __version__
    from molsysmt.basic import get_form
    from molsysmt.element.group.amino_acid.codes import aa3_to_aa1
    from molsysmt.topology import assess_sequence_alignment_region
    from molsysmt.topology._sequence import sequence_with_groups

    if len(missing_residues) != 1:
        raise ArgumentError(
            "missing_residues",
            caller=CALLER,
            message="Select one gap for each template fit.",
        )
    if alignment_index is not None and (
        isinstance(alignment_index, bool) or alignment_index < 0
    ):
        raise ArgumentError("alignment_index", caller=CALLER, value=alignment_index)
    if alignment_index is not None and max_alignments is not None:
        raise ArgumentConflictError(
            "alignment_index",
            "max_alignments",
            caller=CALLER,
            reason="Choose an explicit alignment or assess agreement across optimal alignments.",
        )
    receiver = _single_structure(molecular_system, "molecular_system")
    donor = _single_structure(template, "template")
    key, names = next(iter(missing_residues.items()))
    chains = [list(members) for members in receiver.topology.chain_groups]
    chain, position, _ = resolve_site(
        receiver.topology,
        chains,
        key,
        names,
        detection_report,
        reported_sites(detection_report, caller=CALLER),
        caller=CALLER,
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
    if template_chain_index >= donor.topology.n_chains:
        raise ArgumentError(
            "template_chain_index", caller=CALLER, value=template_chain_index
        )
    members = chains[chain]
    sequence, observed = sequence_with_groups(
        receiver.topology, members, "MolSysMT", caller=CALLER
    )
    donor_sequence, donor_groups = sequence_with_groups(
        donor.topology,
        donor.topology.chain_groups[template_chain_index],
        "MolSysMT",
        caller=CALLER,
    )
    observed_set = set(observed)
    endpoints = members[max(0, position - 1) : position + 1]
    if any(group not in observed_set for group in endpoints):
        raise StructuralInconsistencyError(
            reason="The gap must be bounded by observed amino acids on each available side.",
            caller=CALLER,
        )
    insert_at = sum(group in observed_set for group in members[:position])
    complete_sequence = (
        sequence[:insert_at]
        + "".join(aa3_to_aa1[name] for name in names)
        + sequence[insert_at:]
    )
    alignment_region = None
    if max_alignments is None:
        matched = _alignment_map(complete_sequence, donor_sequence, alignment_index)
    else:
        region = np.arange(
            max(0, insert_at - flank_size),
            min(len(complete_sequence), insert_at + len(names) + flank_size),
        )
        alignment_region = assess_sequence_alignment_region(
            "amino_acids_1:" + complete_sequence,
            region,
            "amino_acids_1:" + donor_sequence,
            max_alignments=max_alignments,
            max_alignment_cells=max_alignment_cells,
        )
        if alignment_region["status"] != "agreed":
            return {
                "residue_coordinates": None,
                "report": dict(
                    schema="molsysmt.residue_template_transfer@1",
                    method="sequence_alignment_rigid_fit",
                    status="alignment_" + alignment_region["status"],
                    source_chain_index=chain,
                    source_insertion_position=position,
                    alignment_region=alignment_region,
                    geometry=None,
                ),
            }
        matched = np.full(len(complete_sequence), -1, dtype=np.int64)
        matched[region] = [
            -1 if index is None else index
            for index in alignment_region["reference_indices"]
        ]
    segment = matched[insert_at : insert_at + len(names)]
    if np.any(segment < 0) or np.any(np.diff(segment) != 1):
        raise StructuralInconsistencyError(
            reason="The alignment does not contain one contiguous template segment for the gap.",
            caller=CALLER,
        )
    transferred_groups = [int(donor_groups[index]) for index in segment]
    if donor.topology.groups["group_name"].iloc[transferred_groups].tolist() != list(
        names
    ):
        raise StructuralInconsistencyError(
            reason="The template segment must supply each requested amino-acid identity.",
            caller=CALLER,
        )
    paired_groups = [
        (group, int(donor_groups[index]))
        for group, index in _gap_flanks(
            observed, matched, insert_at, len(names), flank_size
        )
    ]
    receiver_atoms = named_atoms(receiver.topology)
    donor_atoms = named_atoms(donor.topology)
    receiver_fit = [
        group_atom(receiver_atoms, group, name, CALLER)
        for group, _ in paired_groups
        for name in fit_atom_names
    ]
    donor_fit = [
        group_atom(donor_atoms, group, name, CALLER)
        for _, group in paired_groups
        for name in fit_atom_names
    ]
    segment_atoms, missing_atoms = {}, {}
    for index, (group, name) in enumerate(zip(transferred_groups, names, strict=True)):
        expected = list(load_residue_template(name)["atoms"])
        if (
            position == len(members)
            and index + 1 == len(names)
            and "OXT" in donor_atoms[group]
        ):
            expected.append("OXT")
        absent = [atom for atom in expected if atom not in donor_atoms[group]]
        if set(absent) & {"N", "CA", "C"}:
            raise StructuralInconsistencyError(
                reason=f"Template group {group} lacks backbone atoms needed to assess the segment.",
                caller=CALLER,
            )
        if absent:
            missing_atoms[group] = absent
        segment_atoms[group] = {
            atom: group_atom(donor_atoms, group, atom, CALLER)
            for atom in expected
            if atom in donor_atoms[group]
        }
    used_groups = np.unique(transferred_groups + [group for _, group in paired_groups])
    confidence = _confidence_subset(
        template_confidence, used_groups, donor.topology.n_groups
    )
    transferred = [atom for atoms in segment_atoms.values() for atom in atoms.values()]
    points, rmsd = _fit(receiver, donor, receiver_fit, donor_fit, transferred)
    point_rows = iter(puw.quantity(points, "nm"))
    payload = [
        {name: next(point_rows) for name in atoms} for atoms in segment_atoms.values()
    ]
    junctions, geometry = _junction_geometry(
        receiver, receiver_atoms, observed, insert_at, transferred_groups, payload
    )
    status = "within_cn_distance_bounds"
    if not geometry["cn_distance_within_bounds"].all():
        status = "requires_adjustment"
    elif missing_atoms:
        status = "incomplete_template"
    form = get_form(template)
    named_form = isinstance(form, str) and (
        form.startswith("file:") or form.endswith("_id")
    )
    source_id = template if named_form and isinstance(template, str) else None
    from Bio import __version__ as biopython_version

    selected_alignment = None
    if alignment_region is None:
        selected_alignment = 0 if alignment_index is None else int(alignment_index)
    return {
        "residue_coordinates": {key: payload},
        "report": {
            "schema": "molsysmt.residue_template_transfer@1",
            "method": "sequence_alignment_rigid_fit",
            "status": status,
            "source_chain_index": chain,
            "source_insertion_position": position,
            "source_structure_index": 0,
            "template": {
                "form": form,
                "source_id": source_id,
                "chain_index": template_chain_index,
                "structure_index": 0,
                "group_indices": transferred_groups,
                "atom_indices": list(segment_atoms.values()),
                "source": template_source,
                "missing_heavy_atoms": [
                    {"group_index": group, "atom_names": atoms}
                    for group, atoms in missing_atoms.items()
                ],
                "confidence": confidence,
            },
            "alignment_index": selected_alignment,
            "unique_alignment_required": alignment_index is None
            and alignment_region is None,
            "flank_size": flank_size,
            "fit_atom_names": list(fit_atom_names),
            "fit_group_pairs": np.asarray(paired_groups, dtype=np.int64),
            "fit_atom_pairs": np.column_stack((receiver_fit, donor_fit)),
            "fit_rmsd": {"value": rmsd, "unit": "nm"},
            "junctions": junctions,
            "geometry": geometry,
            "software": {"molsysmt": __version__, "biopython": biopython_version},
            **(
                {"alignment_region": alignment_region}
                if alignment_region is not None
                else {}
            ),
        },
    }
