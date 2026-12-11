from depdigest import dep_digest
from smonitor import signal

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.argdigest.residue_insertions import DIGEST_OPTIONS
from molsysmt.topology._sequence import DEFAULT_ALIGNMENT_CELL_BUDGET


@signal(tags=["api", "build", "template"])
@arg_digest(**DIGEST_OPTIONS)
@dep_digest("Bio")
def get_missing_residue_coordinates_from_template(
    molecular_system,
    missing_residues,
    template,
    *,
    template_chain_index=0,
    flank_size=2,
    fit_atom_names=("N", "CA", "C"),
    alignment_index=None,
    detection_report=None,
    template_source=None,
    template_confidence=None,
    skip_digestion=False,
    max_alignments=None,
    max_alignment_cells=DEFAULT_ALIGNMENT_CELL_BUDGET,
):
    """Transferring candidate coordinates for one missing segment from a template.

    Parameters
    ----------
    molecular_system : molecular system
        Receiver in any supported form with a peptide group inventory and
        exactly one coordinate structure.
    missing_residues : dict
        One ``(chain_index, insertion_position)`` key with the ordered standard
        amino-acid names to transfer. Uses the gap dictionary contract of
        ``add_missing_residues``.
    template : molecular system
        Coordinate donor in any supported form with one coordinate structure.
        The aligned segment must contain the requested residue identities
        and their N, CA and C backbone atoms. Missing heavy atoms are listed
        in the report.
    template_chain_index : int, default=0
        Zero-based donor chain index.
    flank_size : int, default=2
        Maximum number of consecutive aligned groups used on each available
        side of the gap. An internal gap needs an adjacent mapped group on
        both sides. A terminal gap uses its one available side.
    fit_atom_names : sequence of str, default=('N', 'CA', 'C')
        Unique atom names paired in each flanking group. The fit needs at
        least three non-collinear pairs.
    alignment_index : int or None, default=None
        Require one optimal sequence alignment by default. For ties, select
        an explicit zero-based alignment index.
    detection_report : dict or None, default=None
        Report from ``get_missing_residues(return_report=True)`` to map a gap
        detected on a selected chain back to the original input.
    template_source : dict or None, default=None
        Caller-declared JSON-compatible provenance. Include the template ID,
        source or revision as known. For a predicted model, include its
        model ID and version if available.
    template_confidence : dict or None, default=None
        Optional ``plddt`` vector on the donor group axis and ``pae`` length
        quantity on its two group axes. The report preserves their values
        for the selected groups, in the supplied axis orientation.
    skip_digestion : bool, default=False
        Skip argument digestion for already validated inputs.
    max_alignments : int or None, default=None
        Opt into regional agreement across optimal alignments with this
        maximum number of alignments to inspect. The region includes the gap
        and up to flank_size query groups on each side. Requires
        alignment_index=None. Without this option a unique global alignment
        is required when alignment_index is None.
    max_alignment_cells : int, default=1000000
        Maximum scoring-grid size for the regional mode.

    Returns
    -------
    dict
        ``residue_coordinates`` contains length quantities keyed for
        ``add_missing_residues``. ``report`` gives the donor indices, ordered
        receiver and donor fit pairs, fit RMSD, coordinate source and
        measured junctions. Its status is ``requires_adjustment`` if a new
        C–N distance falls outside the shared heuristic bounds. With
        distances within bounds, missing template atoms give
        ``incomplete_template``; otherwise the status is
        ``within_cn_distance_bounds``.
        Regional mode adds ``alignment_region`` to the report. A conflicting
        or unevaluated region gives ``residue_coordinates=None`` and status
        ``alignment_conflicting`` or ``alignment_unevaluated``. These cases
        retain the sequence evidence before any fit or junction check.

    Raises
    ------
    ArgumentError
        If the inputs, declared positions, confidence axes or alignment
        selection are invalid.
    StructuralInconsistencyError
        If the alignment or atom inventories cannot supply the requested
        segment and its anchors, or the fit is degenerate.
    LibraryNotFoundError
        If the Biopython alignment provider is unavailable.

    Notes
    -----
    Biopython aligns the sequence obtained by adding the requested names
    at the declared position. The existing MolSysMT least-RMSD fit uses the
    resulting atom pairs and moves only an independent coordinate copy.
    The regional evidence uses positions in that completed query sequence
    and in the donor sequence. The fit and template report retain the
    original molecular group indices.
    The report measures both available junctions against the original receiver.
    C–N bounds characterize one aspect of candidate geometry. Donor
    confidence is reported as original model evidence. Periodic inputs must
    be made whole before calling this operation.

    See Also
    --------
    add_missing_residues
        Insert a candidate with an explicit correspondence report.
    assess_peptide_junctions
        Measure junctions and local nonbonded contacts in an assembled system.
    molsysmt.topology.assess_sequence_alignment_region
        Compare the correspondence of selected positions across optimal alignments.

    Examples
    --------
    >>> import molsysmt as msm
    >>> template = msm.build.build_peptide("AlaGlyValSer")
    >>> molsys = msm.extract(template, selection="group_index!=1")
    >>> result = msm.build.get_missing_residue_coordinates_from_template(
    ...     molsys, {(0, 1): ["GLY"]}, template
    ... )
    >>> result["report"]["geometry"]["cn_distance_within_bounds"].tolist()
    [True, True]

    .. admonition:: User guide

       :ref:`Tutorial_Get_missing_residue_coordinates_from_template`

    .. versionadded:: 0.24.0
    """
    from ._residue_template_transfer import transfer

    return transfer(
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
    )
