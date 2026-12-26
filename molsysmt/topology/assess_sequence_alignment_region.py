"""Assess correspondence on a region of optimal sequence alignments."""

import numpy as np
from depdigest import dep_digest
from smonitor import signal

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import ArgumentError
from molsysmt._private.variables import is_all
from molsysmt._recorda import (
    captures_outputs,
    record_execution,
    record_selection,
    recorded_call,
)

from ._alignment_scoring import DEFAULT, resolve_scoring
from ._sequence import (
    DEFAULT_ALIGNMENT_BUDGET,
    DEFAULT_ALIGNMENT_CELL_BUDGET,
    global_sequence_aligner,
    sequence_with_groups,
)

_CALLER = "molsysmt.topology.assess_sequence_alignment_region"


def _finish(report, query_groups, reference_groups):
    if captures_outputs():
        record_selection(
            "sequence_axes",
            query_indices=query_groups,
            reference_indices=reference_groups,
            requested_indices=report["query_indices"],
        )
        facts = {
            key: report[key]
            for key in (
                "schema",
                "status",
                "stop_reason",
                "examined_alignments",
                "optimal_alignment_count",
                "alignment_score",
                "alignment_cells",
                "max_alignment_cells",
                "max_alignments",
                "software",
                "scoring",
            )
            if key in report
        }
        facts["witness_count"] = len(report["witnesses"])
        facts["witnesses_omitted"] = (
            bool(report["witnesses"]) and len(report["query_indices"]) > 128
        )
        if not facts["witnesses_omitted"]:
            facts["witnesses"] = report["witnesses"]
        record_execution("sequence_alignment_region", **facts)
    return report


def _region_projection(alignment, region, query, reference, reference_groups):
    """Project requested query positions through the provider's aligned columns."""
    reference_columns, query_columns = alignment.indices
    donor_positions = reference_columns[np.flatnonzero(query_columns >= 0)[region]]
    indices, relationships = [], []
    for query_index, reference_index in zip(region, donor_positions, strict=True):
        indices.append(
            None if reference_index < 0 else int(reference_groups[reference_index])
        )
        if reference_index < 0:
            relationships.append("gap")
        elif query[query_index] == reference[reference_index]:
            relationships.append("identical")
        else:
            relationships.append("substitution")
    return tuple(indices), tuple(relationships)


@signal(tags=["api", "topology"])
@recorded_call(_CALLER, "sequence_alignment")
@arg_digest()
@dep_digest("Bio")
def assess_sequence_alignment_region(
    molecular_system,
    query_indices,
    reference_molecular_system,
    *,
    selection="all",
    reference_selection="all",
    syntax="MolSysMT",
    max_alignments=DEFAULT_ALIGNMENT_BUDGET,
    max_alignment_cells=DEFAULT_ALIGNMENT_CELL_BUDGET,
    scoring_profile="default",
    end_gap_policy=None,
    skip_digestion=False,
    return_recorda=False,
):
    """Assessing whether optimal alignments agree on a region of the query.

    Parameters
    ----------
    molecular_system : molecular system
        Query system or ungapped amino-acid sequence.
    query_indices : int, array-like of int or 'all'
        Zero-based source group indices for a molecular system or original
        positions for a sequence input. The order and repetitions are kept.
        'all' requests all positions included in the aligned query.
    reference_molecular_system : molecular system
        Reference system or ungapped amino-acid sequence.
    selection : str or array-like, default='all'
        Query selection used to construct the aligned sequence.
    reference_selection : str or array-like, default='all'
        Independent selection used to construct the reference sequence.
    syntax : str, default='MolSysMT'
        Selection syntax.
    max_alignments : int, default=1024
        Maximum number of optimal alignments to inspect. A conflicting
        pair can establish disagreement before this limit.
    max_alignment_cells : int, default=1000000
        Maximum size of the scoring grid, including its boundary rows and
        columns. A larger grid is reported as unevaluated before alignment.
    scoring_profile : {'default', 'BLOSUM62'}, default='default'
        Global alignment with match 1, mismatch 0 and gaps opening at -0.5
        and extending at -0.1, or BLOSUM62 with gaps opening at -10 and
        extending at -0.5. Each extension starts at the second gap letter.
    end_gap_policy : {'free', 'penalized'} or None, default=None
        Apply zero or internal gap scores at both ends of both sequences.
        None selects free ends for 'default' and penalized ends for 'BLOSUM62'.
    skip_digestion : bool, default=False
        Skip argument digestion for already validated inputs.
    return_recorda : bool, default=False
        Return the regional report together with the Recorda operation.

    Returns
    -------
    dict or tuple
        Status 'agreed', 'conflicting' or 'unevaluated', with the stop reason,
        budgets, examined alignment count and optimal count when representable.
        An agreement includes ``reference_indices`` in the requested order and
        ``pair_status`` for each position. None in the reference indices marks
        a gap. Pair statuses are 'identical', 'substitution' and 'gap'.
        Conflict retains two distinct witness maps with their optimal alignment
        indices. A search limited by the budget can retain its first witness
        without certifying it as the regional map.
        Non-default scoring includes the resolved profile in ``scoring``.
        With Recorda requested, return the report and its operation view.

    Raises
    ------
    ArgumentError
        If a requested position has no letter in the selected query or a
        sequence selection does not provide an unambiguous source axis.

    Notes
    -----
    Uses the scoring and Biopython provider of `get_sequence_alignment`.
    Agreement certifies the map across the full set of optimal alignments.
    A gap or a substitution may be part of that agreed map. Letters and
    correspondence do not establish a peptide junction or geometric fit.

    See Also
    --------
    get_sequence_alignment
        Obtain one optimal alignment or require global uniqueness.

    Examples
    --------
    >>> from molsysmt.topology import assess_sequence_alignment_region
    >>> report = assess_sequence_alignment_region("ACDEAAA", [1, 2], "MACDEAAT")
    >>> report["status"], report["reference_indices"]
    ('agreed', (2, 3))

    .. admonition:: User guide

       :ref:`Tutorial_Assess_sequence_alignment_region`

    .. versionadded:: Unreleased
    """
    query, query_groups = sequence_with_groups(
        molecular_system, selection, syntax, caller=_CALLER
    )
    reference, reference_groups = sequence_with_groups(
        reference_molecular_system, reference_selection, syntax, caller=_CALLER
    )
    positions = {int(group): index for index, group in enumerate(query_groups)}
    if len(positions) != len(query_groups) or len(set(reference_groups)) != len(
        reference_groups
    ):
        raise ArgumentError(
            "selection",
            caller=_CALLER,
            message="Each sequence axis must contain unique source positions.",
        )
    requested = tuple(positions) if is_all(query_indices) else query_indices
    if (
        requested is None
        or not len(requested)
        or any(index not in positions for index in requested)
    ):
        raise ArgumentError(
            "query_indices",
            caller=_CALLER,
            message="Request at least one position represented in the selected query.",
        )
    requested = tuple(map(int, requested))
    region = np.array([positions[index] for index in requested], dtype=np.int64)
    n_cells = (len(query) + 1) * (len(reference) + 1)
    report = dict(
        schema="molsysmt.sequence_alignment_region@1",
        status="unevaluated",
        stop_reason="alignment_cell_budget",
        query_indices=requested,
        reference_indices=None,
        pair_status=None,
        witnesses=[],
        examined_alignments=0,
        optimal_alignment_count=None,
        alignment_score=None,
        alignment_cells=n_cells,
        max_alignment_cells=max_alignment_cells,
        max_alignments=max_alignments,
        software={},
    )
    from Bio import __version__ as biopython_version

    profile = resolve_scoring(
        scoring_profile, end_gap_policy, query, reference, caller=_CALLER
    )
    if n_cells > max_alignment_cells:
        if profile != DEFAULT:
            report.update(
                scoring=profile.describe(), software={"biopython": biopython_version}
            )
        return _finish(report, query_groups, reference_groups)

    from molsysmt import _ackredit

    from ._sequence import biopython_reference

    aligner = global_sequence_aligner(profile)
    if profile != DEFAULT:
        report["scoring"] = profile.describe(aligner)
    alignments = aligner.align(reference, query)
    try:
        count = len(alignments)
    except OverflowError:
        count = None
    report.update(
        optimal_alignment_count=count,
        alignment_score=float(alignments.score),
        stop_reason="alignment_budget",
        software={"biopython": biopython_version},
    )
    witnesses = report["witnesses"]
    for index, alignment in zip(range(max_alignments), alignments):
        indices, statuses = _region_projection(
            alignment, region, query, reference, reference_groups
        )
        report["examined_alignments"] = index + 1
        if not witnesses or indices != witnesses[0]["reference_indices"]:
            witnesses.append(
                dict(
                    alignment_index=index,
                    reference_indices=indices,
                    pair_status=statuses,
                )
            )
            if len(witnesses) == 2:
                report.update(status="conflicting", stop_reason="distinct_region_maps")
                break
    if (
        report["status"] == "unevaluated"
        and witnesses
        and report["examined_alignments"] == count
    ):
        report.update(
            status="agreed",
            stop_reason="all_optima_examined",
            reference_indices=witnesses[0]["reference_indices"],
            pair_status=witnesses[0]["pair_status"],
        )
    with _ackredit.scope(_CALLER) as provider:
        _ackredit.credit(
            provider, [biopython_reference(biopython_version)], _CALLER, contextual=True
        )
    return _finish(report, query_groups, reference_groups)
