"""Certify source group pairs on the complete optimal alignment graph."""

from depdigest import dep_digest
from smonitor import signal

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import ArgumentError
from molsysmt._recorda import (
    captures_outputs,
    record_execution,
    record_selection,
    recorded_call,
)

from ._optimal_sequence_paths import compatible_profile, optimal_support
from ._sequence import (
    DEFAULT_ALIGNMENT_CELL_BUDGET,
    biopython_reference,
    global_sequence_aligner,
    sequence_with_groups,
)

_CALLER = "molsysmt.topology.get_invariant_sequence_pairs"


def _finish(report):
    statuses = report["pair_status"]
    report["counts"] = {
        key: statuses.count(key)
        for key in ("identical", "substitution", "gap", "ambiguous", "unresolved")
    }
    if captures_outputs():
        record_selection(
            "sequence_axes",
            query_indices=report["query_indices"],
            reference_indices=report["selected_reference_indices"],
        )
        facts = {
            key: report[key]
            for key in (
                "schema",
                "method",
                "status",
                "stop_reason",
                "alignment_score",
                "alignment_cells",
                "max_alignment_cells",
                "optimal_alignment_count",
                "count_status",
                "scoring",
                "software",
                "counts",
            )
        }
        if len(statuses) <= 128:
            facts.update(
                scope="all_query_positions",
                pair_status=statuses,
                reference_indices=report["reference_indices"],
            )
        else:
            facts["scope"] = "counts_only"
        record_execution("invariant_sequence_pairs", **facts)
    return report


def _classify(report, query, reference, partners, counts, gaps):
    report.update(
        status="evaluated",
        stop_reason="optimal_graph_complete",
        reference_candidate_count=counts,
        gap_possible=gaps,
    )
    for i, (j, n, gap) in enumerate(zip(partners, counts, gaps, strict=True)):
        if not n:
            status = "gap"
        elif n > 1 or gap:
            status = "ambiguous"
        else:
            status = "identical" if query[i] == reference[j] else "substitution"
            source = report["selected_reference_indices"][j]
            report["reference_indices"][i] = source
            report[status + "_group_pairs"].append([report["query_indices"][i], source])
        report["pair_status"][i] = status


@signal(tags=["api", "topology"])
@recorded_call(_CALLER, "sequence_alignment")
@arg_digest()
@dep_digest("Bio")
def get_invariant_sequence_pairs(
    molecular_system,
    reference_molecular_system,
    *,
    selection="all",
    reference_selection="all",
    syntax="MolSysMT",
    max_alignment_cells=DEFAULT_ALIGNMENT_CELL_BUDGET,
    skip_digestion=False,
    return_recorda=False,
):
    """Finding group pairs shared by every optimal global sequence alignment.

    Parameters
    ----------
    molecular_system : molecular system
        Query system or ungapped amino-acid sequence.
    reference_molecular_system : molecular system
        Reference system or ungapped amino-acid sequence.
    selection : str or array-like, default='all'
        Query groups defining the complete sequence to align.
    reference_selection : str or array-like, default='all'
        Independent reference groups defining the other sequence.
    syntax : str, default='MolSysMT'
        Selection syntax.
    max_alignment_cells : int, default=1000000
        Maximum number of grid cells including the initial row and column.
        Larger grids return unresolved positions before scoring.
    skip_digestion : bool, default=False
        Skip argument digestion for already validated inputs.
    return_recorda : bool, default=False
        Return the ordinary result together with the Recorda operation.

    Returns
    -------
    dict or tuple
        JSON-compatible report with status 'evaluated', 'unevaluated' (cell
        budget) or 'unsupported' (profile or score mismatch). Only 'evaluated'
        certifies the ordered [query, reference] source group indices in
        ``identical_group_pairs`` and ``substitution_group_pairs``. For each
        ``query_indices`` entry, ``pair_status`` is 'identical', 'substitution',
        'gap' (always a gap), 'ambiguous' or 'unresolved'. The last three have
        None in ``reference_indices``. The report includes the selected reference
        axis, candidate counts, gap support, method, scoring and cell budget.
        With Recorda requested, return the report and its operation view.

    Raises
    ------
    ArgumentError
        If either sequence is empty, gapped or repeats a source position,
        or the budget is invalid.

    Notes
    -----
    Uses the same global scoring as `get_sequence_alignment`. Reverse traversal
    from every best terminal state retains all possible partners and gaps
    without enumerating alignments. Work and memory scale with the grid size.
    The optimal count can overflow independently of the proof. An invariant
    letter match alone does not establish structural equivalence.

    See Also
    --------
    assess_sequence_alignment_region
        Check agreement of a whole region and obtain conflict witnesses.
    get_sequence_alignment
        Retrieve one alignment.

    Examples
    --------
    >>> report = get_invariant_sequence_pairs("ACDEAAK", "ACDEAAAK")
    >>> report["identical_group_pairs"]
    [[0, 0], [1, 1], [2, 2], [3, 3], [6, 7]]
    >>> report["pair_status"][4:6]
    ['ambiguous', 'ambiguous']

    .. admonition:: User guide

       :ref:`Tutorial_Get_invariant_sequence_pairs`

    .. versionadded:: Unreleased
    """
    query, query_groups = sequence_with_groups(
        molecular_system, selection, syntax, caller=_CALLER
    )
    reference, reference_groups = sequence_with_groups(
        reference_molecular_system, reference_selection, syntax, caller=_CALLER
    )
    for argument, groups in (
        ("selection", query_groups),
        ("reference_selection", reference_groups),
    ):
        if len(set(groups)) != len(groups):
            raise ArgumentError(
                argument,
                caller=_CALLER,
                message="Each sequence axis must contain unique source positions.",
            )

    cells = (len(query) + 1) * (len(reference) + 1)
    report = dict(
        schema="molsysmt.invariant_sequence_pairs@1",
        method="global_affine_optimal_path_support@1",
        status="unevaluated",
        stop_reason="alignment_cell_budget",
        query_indices=list(map(int, query_groups)),
        selected_reference_indices=list(map(int, reference_groups)),
        reference_indices=[None] * len(query),
        pair_status=["unresolved"] * len(query),
        identical_group_pairs=[],
        substitution_group_pairs=[],
        reference_candidate_count=[None] * len(query),
        gap_possible=[None] * len(query),
        alignment_cells=cells,
        max_alignment_cells=int(max_alignment_cells),
        examined_alignments=0,
        optimal_alignment_count=None,
        count_status="unavailable",
        alignment_score=None,
        software={},
        scoring=None,
    )
    if cells > max_alignment_cells:
        return _finish(report)

    from Bio import __version__ as biopython_version

    from molsysmt import _ackredit

    aligner = global_sequence_aligner()
    report["software"] = {"biopython": biopython_version}
    if not compatible_profile(aligner, len(query), len(reference)):
        report.update(status="unsupported", stop_reason="unsupported_scoring_profile")
        return _finish(report)
    report["scoring"] = dict(
        mode=aligner.mode,
        match=aligner.match_score,
        mismatch=aligner.mismatch_score,
        internal_open=-0.5,
        internal_extend=-0.1,
        end_gap=0.0,
        epsilon=aligner.epsilon,
    )
    alignments = aligner.align(reference, query)
    report["alignment_score"] = float(alignments.score)
    try:
        report.update(optimal_alignment_count=len(alignments), count_status="available")
    except OverflowError:
        report["count_status"] = "overflow"
    del alignments

    with _ackredit.scope(_CALLER) as provider:
        _ackredit.credit(
            provider, [biopython_reference(biopython_version)], _CALLER, contextual=True
        )

    score, partners, counts, gaps = optimal_support(query, reference)
    if abs(score - report["alignment_score"]) < aligner.epsilon:
        _classify(report, query, reference, partners, counts, gaps)
    else:
        report.update(status="unsupported", stop_reason="provider_score_mismatch")
    return _finish(report)
