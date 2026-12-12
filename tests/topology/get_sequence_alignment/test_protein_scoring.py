"""Check the certificate against an independently configured Biopython aligner."""

import importlib
import itertools
import json

import pytest

import molsysmt as msm
from molsysmt._private.smonitor import ArgumentError
from molsysmt.topology._alignment_scoring import resolve_scoring
from molsysmt.topology._optimal_sequence_paths import optimal_support
from molsysmt.topology._sequence import global_sequence_aligner

Bio = pytest.importorskip("Bio")
find = msm.topology.get_invariant_sequence_pairs
PROTEIN = {"scoring_profile": "BLOSUM62"}


@pytest.mark.parametrize("ends", ["penalized", "free"])
def test_all_short_protein_maps_against_every_optimum(ends):
    from Bio import Align
    from Bio.Align import substitution_matrices

    provider = Align.PairwiseAligner(
        mode="global",
        substitution_matrix=substitution_matrices.load("BLOSUM62"),
        open_gap_score=-10,
        extend_gap_score=-0.5,
    )
    if ends == "free":
        provider.end_gap_score = 0
    words = [
        "".join(letters)
        for n in range(1, 5)
        for letters in itertools.product("AW", repeat=n)
    ]
    profile = resolve_scoring("BLOSUM62", ends, "AW", "AW", caller=__name__)
    for query, reference in itertools.product(words, repeat=2):
        paths = provider.align(reference, query)
        choices = [set() for _ in query]
        for path in paths:
            for i, j in zip(*path.indices, strict=True):
                if j >= 0:
                    choices[j].add(int(i))
        score, partners, counts, gaps = optimal_support(query, reference, profile)
        assert score == paths.score
        for j, candidates in enumerate(choices):
            assert gaps[j] == (-1 in candidates)
            assert counts[j] == len(candidates - {-1})
            if counts[j] == 1:
                assert partners[j] in candidates


def test_original_axes_positive_substitution_and_reciprocal_pairs():
    args = dict(selection=[0, 2, 4], reference_selection=[1, 2, 5], **PROTEIN)
    report = find("MAIAW", "AMVAAW", **args)
    assert report["status"] == "evaluated" and report["alignment_score"] == 19
    assert report["query_indices"] == [0, 2, 4]
    assert report["selected_reference_indices"] == [1, 2, 5]
    assert report["identical_group_pairs"] == [[0, 1], [4, 5]]
    assert report["substitution_group_pairs"] == [[2, 2]]
    reverse = find(
        "AMVAAW", "MAIAW", selection=[1, 2, 5], reference_selection=[0, 2, 4], **PROTEIN
    )
    for key in ("identical_group_pairs", "substitution_group_pairs"):
        assert reverse[key] == [[r, q] for q, r in report[key]]
    assert report == find("MAIAW", "AMVAAW", end_gap_policy="penalized", **args)


@pytest.mark.parametrize("query", ["AACDE", "CDEAA"])
@pytest.mark.parametrize("ends,expected", [("free", 20), ("penalized", 9.5)])
def test_end_scores_both_directions_and_internal_extension(query, ends, expected):
    args = dict(end_gap_policy=ends, **PROTEIN)
    for q, r in ((query, "CDE"), ("CDE", query)):
        result = find(q, r, **args)
        assert result["alignment_score"] == expected
        assert result["counts"]["identical"] == 3
    internal = find("WWWAAWWW", "WWWWWW", **args)
    assert (
        internal["pair_status"] == ["identical"] * 3 + ["gap"] * 2 + ["identical"] * 3
    )
    assert internal["alignment_score"] == 55.5


def test_ties_and_zero_invariants_are_distinct_from_an_unexamined_grid(monkeypatch):
    from Bio import Align

    ties = find("AAA", "AAAA", **PROTEIN)
    assert ties["status"] == "evaluated" and ties["optimal_alignment_count"] == 4
    assert ties["reference_candidate_count"] == [2, 2, 2]
    assert ties["pair_status"] == ["ambiguous"] * 3
    assert ties["identical_group_pairs"] == []
    monkeypatch.setattr(Align, "PairwiseAligner", lambda: pytest.fail("Grid allocated"))
    limited = find("AAA", "AAAA", max_alignment_cells=19, **PROTEIN)
    assert limited["status"] == "unevaluated" and limited["alignment_score"] is None
    assert limited["scoring"]["matrix"] == "BLOSUM62"
    assert limited["scoring"]["epsilon"] is None
    assert limited["pair_status"] == ["unresolved"] * 3
    assert limited["gap_possible"] == [None] * 3


def test_count_overflow_needs_no_enumeration(monkeypatch):
    from Bio.Align import PairwiseAlignments

    def forbidden(*args):
        pytest.fail("The certificate enumerated a traceback")

    monkeypatch.setattr(PairwiseAlignments, "__next__", forbidden)
    monkeypatch.setattr(PairwiseAlignments, "__getitem__", forbidden)
    report = find("WWAAAW" * 36, "WWAAAAW" * 36, **PROTEIN)
    assert report["status"] == "evaluated" and report["count_status"] == "overflow"
    assert report["examined_alignments"] == 0
    assert report["counts"]["identical"] == report["counts"]["ambiguous"] == 108


def test_changed_provider_matrix_cannot_certify(monkeypatch):
    module = importlib.import_module(find.__module__)

    def changed(profile):
        provider = global_sequence_aligner(profile)
        provider.substitution_matrix["W", "W"] += 1
        return provider

    monkeypatch.setattr(module, "global_sequence_aligner", changed)
    result = find("ACD", "ACD", **PROTEIN)
    assert result["stop_reason"] == "unsupported_scoring_profile"
    assert result["pair_status"] == ["unresolved"] * 3


@pytest.mark.parametrize("symbol", ["U", "O", "*", "J"])
def test_matrix_rejects_unsupported_symbols_on_either_axis(symbol):
    unsupported = "amino_acids_1:AI" + symbol
    for q, r in ((unsupported, "AIC"), ("AIC", unsupported)):
        with pytest.raises(ArgumentError, match="Unsupported BLOSUM62"):
            find(q, r, **PROTEIN)


def test_arguments_and_original_report():
    for option in (dict(scoring_profile="BLOSUM50"), dict(end_gap_policy="mixed")):
        with pytest.raises(ArgumentError):
            find("AA", "AA", **option)
    original = find("ACD", "AACD")
    assert original == find(
        "ACD", "AACD", scoring_profile="default", end_gap_policy="free"
    )
    assert original["scoring"] == dict(
        mode="global",
        match=1.0,
        mismatch=0.0,
        internal_open=-0.5,
        internal_extend=-0.1,
        end_gap=0.0,
        epsilon=1e-6,
    )
    assert find("ACD", "AACD", end_gap_policy="penalized")["alignment_score"] == 2.5


def test_witnesses_share_the_selected_optimum_and_budget_outcome(tmp_path, monkeypatch):
    pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    assess = msm.topology.assess_sequence_alignment_region
    region, view = assess("AAA", "all", "AAAA", return_recorda=True, **PROTEIN)
    assert region["status"] == "conflicting"
    assert region["optimal_alignment_count"] == 4
    facts = view.operations[0]["outputs"]["sequence_alignment_region"]
    assert facts["witness_count"] == len(facts["witnesses"]) == 2
    for witness in region["witnesses"]:
        chosen = msm.topology.get_sequence_alignment(
            "AAA",
            reference_molecular_system="AAAA",
            alignment_index=witness["alignment_index"],
            return_report=True,
            **PROTEIN,
        )
        assert chosen["scoring"] == region["scoring"]
        assert (
            tuple(
                r
                for q, r in zip(
                    chosen["query_indices"], chosen["reference_indices"], strict=True
                )
                if q is not None
            )
            == witness["reference_indices"]
        )
    limited, view = assess(
        "AAA", "all", "AAAA", max_alignment_cells=19, return_recorda=True, **PROTEIN
    )
    facts = view.operations[0]["outputs"]["sequence_alignment_region"]
    assert limited["status"] == "unevaluated"
    assert facts["scoring"]["epsilon"] is None and facts["witness_count"] == 0
    long, view = assess("A" * 129, "all", "A" * 129, return_recorda=True, **PROTEIN)
    facts = view.operations[0]["outputs"]["sequence_alignment_region"]
    assert len(long["witnesses"]) == facts["witness_count"] == 1
    assert facts["witnesses_omitted"] and "witnesses" not in facts


def test_all_alignment_tools_share_the_profile_and_recorda(tmp_path, monkeypatch):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    for args in (PROTEIN, dict(end_gap_policy="free", **PROTEIN)):
        report, view = find("IV", "VI", return_recorda=True, **args)
        region, rv = msm.topology.assess_sequence_alignment_region(
            "IV", "all", "VI", return_recorda=True, **args
        )
        single, sv = msm.topology.get_sequence_alignment(
            "IV",
            reference_molecular_system="VI",
            return_report=True,
            return_recorda=True,
            **args,
        )
        assert (
            region["status"] == "agreed"
            and region["pair_status"] == ("substitution",) * 2
        )
        assert single["substitutions"] == 2
        assert (
            msm.topology.get_sequence_identity(
                "IV", reference_molecular_system="VI", **args
            )[0]
            == 0
        )
        for result, operation, field in (
            (report, view, "invariant_sequence_pairs"),
            (region, rv, "sequence_alignment_region"),
            (single, sv, "alignment"),
        ):
            assert result["alignment_score"] == 6
            assert result["software"]["biopython"] == Bio.__version__
            scoring = result["scoring"]
            assert scoring["matrix"] == "BLOSUM62" and scoring["epsilon"] > 0
            assert (
                scoring["matrix_sha256"]
                == "af95872118604107e8bd45e6f98922fe238e54accf4a933637a15b3dac60e6e3"
            )
            assert (scoring["internal_open"], scoring["internal_extend"]) == (-10, -0.5)
            assert (scoring["end_open"], scoring["end_extend"]) == (
                (0, 0) if args.get("end_gap_policy") == "free" else (-10, -0.5)
            )
            reopened = recorda.inspect_operation(
                operation.journal_path, operation.operation_id
            )
            facts = reopened.operations[0]["outputs"][field]
            assert (
                facts["scoring"] == scoring and facts["software"] == result["software"]
            )
            json.dumps(result, allow_nan=False)
