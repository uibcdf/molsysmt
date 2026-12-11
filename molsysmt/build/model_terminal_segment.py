import warnings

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

_CALLER = "molsysmt.build.model_terminal_segment"
_BACKBONE = ("N", "CA", "C")


@arg_digest(**DIGEST_OPTIONS)
@dep_digest("Bio")
def model_terminal_segment(
    molecular_system,
    missing_residues,
    *,
    detection_report=None,
    anchor_source=None,
    clash_distance="0.18 nm",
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
    skip_digestion : bool, default=False
        Skip argument digestion for already validated inputs.

    Returns
    -------
    dict
        An assessed candidate in 'residue_coordinates', ready to pass to
        add_missing_residues, and a 'report'. The report includes a status,
        reasons, engine, flank, fit, peptide geometry, chirality and atom map
        for a staged insertion. The coordinates are available after a
        failed geometry screen for inspection. A failed construction has
        'residue_coordinates' set to None.

    Raises
    ------
    ArgumentError
        If the request does not identify a supported terminal segment or the
        clash cutoff is invalid.
    StructuralInconsistencyError
        If the receiver lacks the chemical state required for staging.

    Notes
    -----
    Biopython proposes one deterministic internal-coordinate conformation.
    The fit uses N, CA and C from the immediate flank. The report marks the
    result as modeled with uncalibrated positional uncertainty. The initial
    screen expects trans peptide bonds, adjacent angles from 90 to 150 degrees,
    L-like alpha carbons or glycine, and no short nonbonded contacts between
    heavy atoms or atoms with missing elements. Contacts involving an atom
    with a missing element are flagged for review.
    Coordinates must already be whole. The caller decides whether to insert or
    refine a candidate. The receiver and its preparation history are untouched.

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
    from molsysmt.structure import get_alpha_carbon_chirality
    from molsysmt.topology._named_atoms import named_atoms

    from ._peptide_junctions import group_atom
    from ._residue_insertion_plan import reported_sites, resolve_site
    from ._residue_template_transfer import _fit, _single_structure
    from .add_missing_residues import add_missing_residues
    from .assess_peptide_junctions import assess_peptide_junctions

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
        return {"residue_coordinates": None, "report": report}

    candidate, insertion = staged["molecular_system"], staged["report"]
    generated = insertion["generated_atom_indices"]
    geometry = insertion["geometry"]
    if float(cutoff) != geometry["clashes"]["clash_distance"]:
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
    report.update(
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
    return {"residue_coordinates": payload, "report": report}
