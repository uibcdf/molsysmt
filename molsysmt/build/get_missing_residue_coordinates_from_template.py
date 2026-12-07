from depdigest import dep_digest
from smonitor import signal

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.argdigest.residue_insertions import DIGEST_OPTIONS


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
    )
