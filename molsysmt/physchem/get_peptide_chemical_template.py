"""Constructing explicitly declared peptide templates without generating geometry."""

from smonitor import signal

from molsysmt._private.argdigest import arg_digest
from molsysmt._recorda import captures_outputs, record_execution, recorded_call

_CALLER = "molsysmt.physchem.get_peptide_chemical_template"


@signal(tags=["api", "physchem", "preparation"])
@recorded_call(_CALLER, "physchem")
@arg_digest()
def get_peptide_chemical_template(
    residue_names,
    n_terminal_state,
    c_terminal_state,
    skip_digestion=False,
    *,
    disulfide_group_pairs=None,
    hydrogen_policy="stored_counts",
    stereocenters=None,
    return_recorda=False,
):
    """Constructing a coordinate-free peptide template with declared terminal chemistry.

    Parameters
    ----------
    residue_names : list, tuple or numpy.ndarray
        Ordered amino-acid states, excluding any terminal caps.
        Names are exact and case-sensitive. HIS requires HID, HIE or HIP; ASP/ASH,
        GLU/GLH, LYS/LYN and CYS/CYM/CYX distinguish declared protonation or links.
        No aliases, pH rules or states are inferred from coordinates.
    n_terminal_state : {'ammonium', 'amine', 'ACE'}
        Charged or neutral free amine, or a separate N-acetyl group. ACE closes
        the backbone nitrogen port without adding a free-amine hydrogen.
    c_terminal_state : {'carboxylate', 'carboxylic_acid', 'NME', 'NHE'}
        Free carboxyl group with OXT, or a separate N-methylamide (NME) or
        primary amide (NHE) linked through nitrogen in place of OXT.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    disulfide_group_pairs : list, tuple, numpy.ndarray or None, default=None
        Keyword-only integer array of shape (n_disulfides, 2), containing template
        group indices. With ACE the first residue has group index 1. Every CYX
        must occur in exactly one pair. None declares no disulfides.
    hydrogen_policy : {'stored_counts', 'explicit_caps', 'explicit_atoms'}, default='stored_counts'
        Store H counts on heavy atoms, index just the cap hydrogens, or index
        all hydrogens. The second option requires a cap. No coordinates are built.
    stereocenters : list, tuple or None, default=None
        Optional (group_index, atom_name, label) declarations on the template
        axis, including any ACE group. Supply absolute CIP labels 'R' or 'S'
        for CA except Gly, or CB in Ile and Thr. Unlisted sites stay unassigned.
        None preserves the historical graph and provenance. An empty list
        requests the site inventory without declaring a configuration.
    return_recorda : bool, default=False
        Return the result and an independent Recorda operation view.

    Returns
    -------
    dict or tuple
        Coordinate-free native MolSys under template, its detached
        template_provenance, and a molsysmt.peptide_template@1 report. The selected
        fragments, terminal states, declared links, source snapshot/digests,
        curation and original executed software are retained. An independent copy
        of the report, including template_provenance, is attached to the template's
        chemical-state history. Formal charge uses elementary charge units.
        For caps or indexed H, the report includes residue_group_indices,
        cap_bond_pairs in carbonyl C to N order and hydrogen_policy. The
        terminal_caps entries in template_provenance map upstream atom names
        to template atom indices. None denotes H represented by a count.
        With return_recorda=True, returns (result, operation_view).

    Raises
    ------
    ArgumentError
        If states are unsupported, indices invalid, or disulfide ports unpaired.
    StructuralInconsistencyError
        If the bundled fragment schema or declared formal-charge unit is invalid.

    Notes
    -----
    Experimental template factory for one linear peptide, optionally with declared
    disulfides. This is not an operation on an existing molecular system. Apply
    its result to any supported source form with apply_chemical_template and an
    caller-declared atom map. A context map can limit transfer to cap atoms
    and their incident bonds. The generic transfer policy is stored_counts
    when any counts are allowed, including explicit_caps. Missing heavy atoms,
    cyclic or modified backbones and arbitrary links require separate handling.

    Bundled fragments are curated from a pinned Meeko data snapshot. Meeko and
    RDKit are not runtime dependencies. No conformer, atom matching, protonation
    prediction or force-field parameters are generated. Only explicit absolute
    labels enter the template. Peptide cis/trans, geometric compatibility
    and interpretation as L or D remain unassessed. Existing conflicting source chemistry
    is never overwritten by template application. H5MSM and ChemicalStatesDict
    preserve the template's construction report, original producer version and
    provenance. Its indices remain in the original synthetic template domain
    after extraction or edits; history does not certify current chemistry.
    Application uses the caller's template_provenance, including its producer
    version, but does not import the reference template's history into the source.
    Archive selected reference records explicitly with append_preparation_history
    if the destination should retain their original operation domains.

    Successful construction contributes portable MolSysMT software and source-data
    attribution to an optional Ackredit scope; it does not credit Meeko/RDKit as
    executed runtime engines. Attribution absence/failure preserves the result.

    See Also
    --------
    assess_chemical_template : Check chemistry and the explicit atom map.
    apply_chemical_template : Transfer compatible chemistry while preserving pose.
    molsysmt.build.add_missing_hydrogens : Generate H geometry in a separate step.

    Examples
    --------
    >>> import molsysmt as msm
    >>> result = msm.physchem.get_peptide_chemical_template(
    ...     ['GLY', 'GLY'], n_terminal_state='ammonium',
    ...     c_terminal_state='carboxylate')
    >>> result['template'].get_n_atoms()
    9
    >>> result['report']['n_stored_hydrogens']
    8
    >>> result['template'].chemical_states.get_preparation_history()[0]['report']['status']
    'constructed'
    >>> capped = msm.physchem.get_peptide_chemical_template(
    ...     ['ALA'], 'ACE', 'NME', hydrogen_policy='explicit_caps')
    >>> capped['report']['n_indexed_hydrogens'], capped['report']['n_stored_hydrogens']
    (7, 5)
    >>> capped['report']['cap_bond_pairs'].shape
    (2, 2)

    .. admonition:: Tutorial
       :class: dropdown

       See the chemical-template tutorial in the User Guide.

    .. versionadded:: 1.0.0
    """
    from molsysmt._private.peptide_chemical_template import assemble

    if skip_digestion:
        # Unknown states must never fall through to a different chemical graph.
        from molsysmt._private.argdigest.argument.c_terminal_state import (
            digest_c_terminal_state,
        )
        from molsysmt._private.argdigest.argument.hydrogen_policy import (
            digest_hydrogen_policy,
        )
        from molsysmt._private.argdigest.argument.n_terminal_state import (
            digest_n_terminal_state,
        )

        digest_n_terminal_state(n_terminal_state, caller=_CALLER)
        digest_c_terminal_state(c_terminal_state, caller=_CALLER)
        digest_hydrogen_policy(hydrogen_policy, caller=_CALLER)
        from molsysmt._private.argdigest.argument.stereocenters import (
            digest_stereocenters,
        )

        stereocenters = digest_stereocenters(stereocenters, caller=_CALLER)
    result = assemble(
        residue_names,
        n_terminal_state,
        c_terminal_state,
        disulfide_group_pairs,
        _CALLER,
        hydrogen_policy=hydrogen_policy,
        stereocenters=stereocenters,
    )
    if captures_outputs():
        report = result["report"]
        provenance = result["template_provenance"]
        record_execution(
            "peptide_template",
            method=report["method"],
            status=report["status"],
            rule_version=report["rule_version"],
            n_terminal_state=n_terminal_state,
            c_terminal_state=c_terminal_state,
            hydrogen_policy=hydrogen_policy,
            n_atoms=report["n_atoms"],
            n_groups=report["n_groups"],
            n_indexed_hydrogens=report["n_indexed_hydrogens"],
            n_stored_hydrogens=report["n_stored_hydrogens"],
            n_declared_centers=report.get("n_declared_centers"),
            n_unassigned_centers=report.get("n_unassigned_centers"),
            stereochemistry=provenance["stereochemistry"],
            n_disulfides=len(report["disulfide_bond_pairs"]),
            cap_bond_pairs=report["cap_bond_pairs"].tolist()
            if "cap_bond_pairs" in report
            else [],
            graph_definition_sha256=provenance["checksum"],
            source_sha256=provenance["source"]["sha256"],
            fragment_sha256=provenance["fragment_sha256"],
            terminal_fragment_sha256=provenance.get("terminal_fragment_sha256"),
            unassessed_checks=report["unassessed_checks"],
        )
    return result
