"""Compare the complete support of the affine graph with provider tracebacks."""

import importlib
import itertools
import json

import pytest

import molsysmt as msm
from molsysmt.topology._optimal_sequence_paths import optimal_support
from molsysmt.topology._sequence import global_sequence_aligner

pytest.importorskip("Bio")
find = msm.topology.get_invariant_sequence_pairs


def _enumerate(aligner, query, reference):
    paths = aligner.align(reference, query)
    options = [set() for _ in query]
    for path in paths:
        for i, j in zip(*path.indices, strict=True):
            if j >= 0:
                options[j].add(int(i))
    return paths.score, len(paths), options


def test_all_short_binary_sequences_match_exhaustive_provider_support():
    words = [
        "".join(chars)
        for n in range(1, 5)
        for chars in itertools.product("AC", repeat=n)
    ]
    aligner = global_sequence_aligner()
    for query, reference in itertools.product(words, repeat=2):
        expected, _, options = _enumerate(aligner, query, reference)
        score, partners, counts, gaps = optimal_support(query, reference)
        assert score == pytest.approx(expected)
        for j, choices in enumerate(options):
            assert gaps[j] == (-1 in choices)
            assert counts[j] == len(choices - {-1})
            if counts[j] == 1:
                assert partners[j] in choices


@pytest.mark.parametrize(
    ("query", "reference"),
    [
        ("ACD", "ACD"),
        ("ACD", "AED"),
        ("ACD", "AD"),
        ("AA", "AAAA"),
        ("ACDEAAAK", "ACDEAAK"),
        ("ACDEAAK", "ACDEAAAK"),
        ("ACDEFGHIK", "ACHIK"),
        ("AAACDDDGGG", "AAGGG"),
    ],
)
def test_project_every_status_to_the_original_axes(query, reference):
    score, total, options = _enumerate(global_sequence_aligner(), query, reference)
    result = find(query, reference)
    assert json.loads(json.dumps(result, allow_nan=False)) == result
    assert result["status"] == "evaluated" and result["examined_alignments"] == 0
    assert result["alignment_score"] == pytest.approx(score)
    assert result["optimal_alignment_count"] == total
    assert result["count_status"] == "available"
    pairs = {"identical": [], "substitution": []}
    for j, choices in enumerate(options):
        target = None
        if len(choices) > 1:
            status = "ambiguous"
        elif -1 in choices:
            status = "gap"
        else:
            target = next(iter(choices))
            status = "identical" if query[j] == reference[target] else "substitution"
            pairs[status].append([j, target])
        assert result["pair_status"][j] == status
        assert result["reference_indices"][j] == target
        assert result["gap_possible"][j] == (-1 in choices)
        assert result["reference_candidate_count"][j] == len(choices - {-1})
    for kind in pairs:
        assert result[kind + "_group_pairs"] == pairs[kind]
    assert sum(result["counts"].values()) == len(query)


def test_possible_gap_disqualifies_even_a_single_identical_candidate():
    report = find("ACDEAAAK", "ACDEAAK")
    assert report["reference_candidate_count"][4] == 1
    assert report["gap_possible"][4] is True
    assert report["pair_status"][4] == "ambiguous"
    assert report["reference_indices"][4] is None
    assert [4, 4] not in report["identical_group_pairs"]


def test_conflict_does_not_prevent_partial_invariance_or_guarantee_a_pair():
    region = msm.topology.assess_sequence_alignment_region("ACDEAAK", "all", "ACDEAAAK")
    assert region["status"] == "conflicting"
    assert find("ACDEAAK", "ACDEAAAK")["identical_group_pairs"] == [
        [0, 0],
        [1, 1],
        [2, 2],
        [3, 3],
        [6, 7],
    ]
    empty = find("AA", "AAAA")
    assert empty["status"] == "evaluated"
    assert empty["counts"]["ambiguous"] == 2
    assert empty["identical_group_pairs"] == empty["substitution_group_pairs"] == []


def test_independent_noncontiguous_source_axes_and_caps():
    query = msm.build.build_peptide("AceAlaGlyCysGlyAspNme")
    result = find(
        query, "MAGCED", selection=[0, 1, 3, 5, 6], reference_selection=[1, 3, 5]
    )
    assert result["query_indices"] == [1, 3, 5]
    assert result["selected_reference_indices"] == [1, 3, 5]
    assert result["identical_group_pairs"] == [[1, 1], [3, 3], [5, 5]]
    result = find("DMCYA", "MACFD", selection=[4, 2, 0], reference_selection=[1, 2, 4])
    assert result["identical_group_pairs"] == [[4, 1], [2, 2], [0, 4]]


@pytest.mark.parametrize(
    "kwargs",
    [
        {"selection": [0, 0]},
        {"reference_selection": [1, 1]},
        {"max_alignment_cells": 0},
        {"max_alignment_cells": True},
    ],
)
def test_invalid_axes_and_budgets(kwargs):
    with pytest.raises(msm.ArgumentError):
        find("ACD", "ACD", **kwargs)


def _assert_unresolved(report):
    assert (
        report["reference_indices"]
        == report["gap_possible"]
        == report["reference_candidate_count"]
        == [None] * 3
    )
    assert report["pair_status"] == ["unresolved"] * 3
    assert report["identical_group_pairs"] == report["substitution_group_pairs"] == []


def test_grid_budget_precedes_alignment(monkeypatch):
    from Bio import Align

    assert find("ACD", "ACD", max_alignment_cells=16)["status"] == "evaluated"
    monkeypatch.setattr(
        Align, "PairwiseAligner", lambda: pytest.fail("Unexpected grid allocation")
    )
    report = find("ACD", "ACD", max_alignment_cells=15)
    assert report["status"] == "unevaluated" and report["alignment_cells"] == 16
    assert report["stop_reason"] == "alignment_cell_budget"
    _assert_unresolved(report)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("match_score", 2),
        ("epsilon", 0.1),
        ("epsilon", 1e-20),
        ("open_gap_score", -0.3),
    ],
)
def test_changed_scoring_or_unsafe_tolerance_cannot_certify_pairs(
    field, value, monkeypatch
):
    module = importlib.import_module(find.__module__)
    aligner = global_sequence_aligner()
    setattr(aligner, field, value)
    monkeypatch.setattr(module, "global_sequence_aligner", lambda profile: aligner)
    report = find("ACD", "ACD")
    assert (
        report["status"] == "unsupported"
        and report["stop_reason"] == "unsupported_scoring_profile"
    )
    _assert_unresolved(report)


def test_disagreement_with_provider_score_fails_closed(monkeypatch):
    module = importlib.import_module(find.__module__)
    monkeypatch.setattr(
        module, "optimal_support", lambda q, r, profile: (2.0, [], [], [])
    )
    report = find("ACD", "ACD")
    assert (
        report["status"] == "unsupported"
        and report["stop_reason"] == "provider_score_mismatch"
    )
    _assert_unresolved(report)


def test_overflow_does_not_require_any_traceback(monkeypatch):
    from Bio.Align import PairwiseAlignments

    def forbidden(*args):
        pytest.fail("The algorithm must not ask the provider for an alignment.")

    monkeypatch.setattr(PairwiseAlignments, "__next__", forbidden)
    monkeypatch.setattr(PairwiseAlignments, "__getitem__", forbidden)
    report = find("WNAAK" * 50, "WNAAAK" * 50)
    assert report["status"] == "evaluated"
    assert (
        report["optimal_alignment_count"] is None
        and report["count_status"] == "overflow"
    )
    assert report["identical_group_pairs"] == [
        [5 * k + i, 6 * k + j] for k in range(50) for i, j in ((0, 0), (1, 1), (4, 5))
    ]
    assert report["counts"]["ambiguous"] == 100


def test_recorda_keeps_axes_status_and_bounded_evidence(tmp_path, monkeypatch):
    recorda = pytest.importorskip("recorda")
    if not hasattr(recorda, "call"):
        pytest.skip("Requires per-call provenance.")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    report, view = find("ACDEAAK", "ACDEAAAK", return_recorda=True)
    outputs = view.operations[0]["outputs"]
    assert (
        outputs["sequence_axes"]["reference_indices"]
        == report["selected_reference_indices"]
    )
    facts = outputs["invariant_sequence_pairs"]
    for key in (
        "method",
        "status",
        "counts",
        "scoring",
        "max_alignment_cells",
        "pair_status",
        "reference_indices",
    ):
        assert facts[key] == report[key]
    assert recorda.inspect_operation(view.journal_path, view.operation_id) == view
    report, view = find(
        "ACD" * 44, "ACD" * 44, max_alignment_cells=12, return_recorda=True
    )
    facts = view.operations[0]["outputs"]["invariant_sequence_pairs"]
    assert facts["scope"] == "counts_only" and "pair_status" not in facts
    assert (
        facts["counts"]["unresolved"] == 132
        and facts["stop_reason"] == "alignment_cell_budget"
    )
