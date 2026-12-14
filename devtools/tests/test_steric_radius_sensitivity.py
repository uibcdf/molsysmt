"""Frozen #746 pairs and independent controls for the paired radius study."""

import csv
import json
from hashlib import sha256
from pathlib import Path

import numpy as np
import pytest

from benchmarks import steric_radius_sensitivity as panel


@pytest.fixture
def journals(tmp_path, monkeypatch):
    pytest.importorskip("recorda")
    pytest.importorskip("scipy")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))


def test_observed_181l_decisions_and_displacements(journals):
    source = panel._load("181L")
    report = panel.study(source, "protein")
    assert report["source_counts"] == {"typed": 1289}
    data = report["profiles"]["graph3"]
    assert len(data["excluded_pairs"]) == 5046
    expected = {
        "vdw": "06607815c3bf6aeb08ac3d4b84c12050e274770c2860edeeafc6f2a56f35455a",
        "protor": "9e7502deb205b36b5ee1c2e5fd259985d371d4c47ebf42d8f19808fa0e56400b",
    }
    for name, digest in expected.items():
        rows = [r for r in data["rows"] if r[name]["overlap_nm"] >= 0.04 - 1e-12]
        assert (
            sha256(json.dumps([r["atom_indices"] for r in rows]).encode()).hexdigest()
            == digest
        )
        assert data["metrics"][name]["aggregates"]["0.4"]["n_pairs_evaluated"] == 825070
        assert max(rows, key=lambda r: r[name]["overlap_nm"])["atom_indices"] == [
            1261,
            1288,
        ]
        assert all(r["hbonds"] is None for r in rows)
    values = data["strata"]["0.4"]
    assert [values[k]["n"] for k in ("both", "vdw", "protor")] == [5, 20, 6]
    assert values["vdw"]["elements"] == {"C-O": 19, "N-O": 1}
    assert values["protor"]["elements"] == {"C-C": 4, "C-N": 2}
    lost = [
        r
        for r in data["rows"]
        if sorted(r["elements"]) == ["C", "O"]
        and r["vdw"]["overlap_nm"] >= 0.04 > r["protor"]["overlap_nm"]
    ]
    assert len(lost) == 19
    np.testing.assert_allclose(
        [r["delta_nm"] for r in lost], -0.019, atol=1e-12, rtol=0
    )
    _check_published_pairs(data["rows"])
    controls = panel._displacements(source, data["rows"])
    assert len(controls) == 12
    for start in range(0, 12, 3):
        triple = controls[start : start + 3]
        assert [row["n_overlaps"][row["boundary"]] for row in triple] == [1, 1, 0]


def _check_published_pairs(rows):
    path = Path(__file__).parents[1] / "data" / "steric_radius_181l_20261214.csv"
    with path.open(newline="") as handle:
        table = list(csv.DictReader(handle))
    observed = [
        row
        for row in rows
        if max(row[d]["overlap_nm"] for d in panel.DEFINITIONS) >= 0.04 - 1e-12
    ]
    assert len(observed) == len(table) == 31
    for row, item in zip(observed, table, strict=True):
        for key in (
            "atom_indices",
            "group_indices",
            "group_ids",
            "group_names",
            "atom_names",
            "roles",
            "protor_types",
            "radius_sources",
            "typing_provenance",
        ):
            assert [item[f"{key}_{side}"] for side in "AB"] == list(map(str, row[key]))
        for key in ("distance_nm", "delta_nm"):
            assert float(item[key]) == pytest.approx(row[key], abs=1e-12)
        hits = []
        for name in panel.DEFINITIONS:
            values = [float(item[f"{name}_radius_{side}_nm"]) for side in "AB"]
            np.testing.assert_allclose(
                values, row[name]["radii_nm"], atol=1e-12, rtol=0
            )
            overlap = sum(values) - float(item["distance_nm"])
            assert float(item[f"{name}_overlap_nm"]) == pytest.approx(
                overlap, abs=1e-12
            )
            if overlap >= 0.04 - 1e-12:
                hits.append(name)
        assert item["hit_at_0.40_angstrom"] == ("both" if len(hits) == 2 else hits[0])


def test_shared_input_rejects_changed_bytes_before_reading(tmp_path):
    (tmp_path / "P52270-fine-732.h5msm").write_bytes(b"same name, different input")
    with pytest.raises(ValueError, match="Changed input"):
        panel._tims(tmp_path, 732)


def test_effect_of_actual_openmm_exceptions_and_hydrogen_geometry(journals):
    pytest.importorskip("openmm")
    report = panel.study(panel._load("1L2Y"), "intra", mapped=True)
    assert report["graph_only_exclusions"] == report["modified_pairs"]
    assert len(report["modified_pairs"]) == 239 and not report["model_only_exclusions"]
    graph = report["profiles"]["graph3"]
    mapped = report["profiles"]["openmm"]
    assert graph["strata"]["0.4"]["vdw"]["n_hbond"] == 1
    hbond = next(r for r in graph["rows"] if r["hbonds"])["hbonds"][0]
    assert hbond["dha"] == [213, 218, 160]
    assert hbond["dha_deg"] == pytest.approx(167.42226, abs=1e-4)
    modified = set(report["modified_pairs"])
    for row in mapped["rows"]:
        expected = tuple(row["atom_indices"]) in modified
        assert row["exception"] == expected
    assert [r for r in mapped["rows"] if not r["exception"]] == graph["rows"]
    assert sum(r["n_modified"] for r in mapped["strata"]["0.4"].values()) == 49


def test_benzene_fallback_is_retained_separately(journals):
    result = panel.study(panel._load("181L"), "benzene")
    assert result["source_counts"] == {"typed": 1289, "element_fallback": 6}
    by_threshold = result["profiles"]["graph3"]["strata"]
    assert by_threshold["0.3"]["protor"]["sources"] == {"element_fallback-typed": 1}
    assert sum(bucket["n"] for bucket in by_threshold["0.4"].values()) == 0
