"""Validate bounded proofs of regional correspondence through the public API."""

import pytest

import molsysmt as msm

pytest.importorskip("Bio")

assess = msm.topology.assess_sequence_alignment_region


def test_agreement_requires_examining_all_tied_optima():
    query, reference = "ACDEAAK", "ACDEAAAK"
    truncated = assess(query, [1, 2], reference, max_alignments=2)
    assert truncated["status"] == "unevaluated"
    assert truncated["stop_reason"] == "alignment_budget"
    assert truncated["examined_alignments"] == 2
    assert truncated["optimal_alignment_count"] == 3
    assert truncated["reference_indices"] is None
    assert truncated["witnesses"][0]["reference_indices"] == (1, 2)

    complete = assess(query, [1, 2], reference, max_alignments=3)
    assert complete["status"] == "agreed"
    assert complete["stop_reason"] == "all_optima_examined"
    assert complete["examined_alignments"] == complete["optimal_alignment_count"] == 3
    assert complete["reference_indices"] == (1, 2)
    assert complete["pair_status"] == ("identical", "identical")


def test_conflicting_maps_provide_a_pair_of_witnesses():
    report = assess("AA", [0], "AAAA")
    assert report["status"] == "conflicting"
    assert report["stop_reason"] == "distinct_region_maps"
    assert report["reference_indices"] is None
    assert report["examined_alignments"] == 2 < report["optimal_alignment_count"]
    witnesses = report["witnesses"]
    assert len({witness["reference_indices"] for witness in witnesses}) == 2
    assert {witness["alignment_index"] for witness in witnesses} == {0, 1}
    for witness in witnesses:
        full = msm.topology.get_sequence_alignment(
            "AA",
            reference_molecular_system="AAAA",
            alignment_index=witness["alignment_index"],
            return_report=True,
        )
        column = full["query_indices"].index(0)
        assert witness["reference_indices"] == (full["reference_indices"][column],)


def test_alignment_cell_budget_precedes_provider_execution(monkeypatch):
    from Bio import Align

    def unexpected_aligner():
        pytest.fail("The scoring grid is larger than the declared budget.")

    monkeypatch.setattr(Align, "PairwiseAligner", unexpected_aligner)
    report = assess("ACDE", [0], "ACDEF", max_alignment_cells=29)
    assert report["status"] == "unevaluated"
    assert report["stop_reason"] == "alignment_cell_budget"
    assert report["alignment_cells"] == 30
    assert report["examined_alignments"] == 0
    assert report["witnesses"] == []


def test_an_optimal_count_overflow_keeps_the_result_bounded():
    report = assess("WNAAK" * 50, [0, 1], "WNAAAK" * 50, max_alignments=3)
    assert report["status"] == "unevaluated"
    assert report["optimal_alignment_count"] is None
    assert report["examined_alignments"] == 3
    assert report["reference_indices"] is None


@pytest.mark.parametrize(
    ("query", "reference", "position", "ref_position", "relationship"),
    [("ACD", "AD", 1, None, "gap"), ("AAGCDC", "AAGCFC", 4, 4, "substitution")],
)
def test_consensus_retains_gaps_and_substitutions(
    query, reference, position, ref_position, relationship
):
    report = assess(query, [position], reference)
    assert report["status"] == "agreed"
    assert report["reference_indices"] == (ref_position,)
    assert report["pair_status"] == (relationship,)


def test_region_uses_original_group_indices_and_keeps_request_order():
    query = msm.build.build_peptide("AlaCysAspGluAlaAlaLys")
    report = assess(query, [2, 1, 2], "MACDEAAAK", selection="group_index > 0")
    assert report["status"] == "agreed"
    assert report["query_indices"] == (2, 1, 2)
    assert report["reference_indices"] == (3, 2, 3)
    with pytest.raises(msm.ArgumentError, match="represented in the selected query"):
        assess(query, [0], "MACDEAAAK", selection="group_index > 0")
