"""Protect the distinction between registered paths and assigned test cases."""

import json
import sys

from devtools.scripts import audit_form_attributes as audit


def test_source_filter_retains_both_legs_without_mixing_native_domains():
    molsys = "molsysmt.MolSys"
    topology = "molsysmt.Topology"
    graph = {
        ("a", "a"),
        ("a", "b"),
        ("a", "c"),
        ("a", molsys),
        (molsys, "b"),
        ("a", topology),
        (topology, "b"),
        ("b", "a"),
    }
    rows = [
        {
            "form": "a",
            "get": {"form": "a", "declared": 1, "partial_levels": 1},
            "set": {
                "methods": {
                    "x": {"declared": True, "implementation": "refusal"},
                    "y": {"declared": False, "implementation": "candidate"},
                }
            },
            "iterator": {"inventory": "candidate", "structures": "refusal"},
        }
    ]
    fidelity = [
        {"source": "a", "target": "b", "coverage": "scoped_preflight"},
        {"source": "b", "target": "a", "coverage": "exhaustive_preflight"},
    ]
    planned = graph - {("a", topology), (molsys, "b")}
    result = audit.consolidation(rows, graph, planned, fidelity, details=True)
    assert result["external_nonidentity"] == {
        "total": 2,
        "with_native_path": 1,
        "direct_and_both_legs_assigned": 0,
    }
    assert result["assigned"] == {
        "total": 4,
        "scoped_preflight": 1,
        "exhaustive_preflight": 0,
        "outside_tier1": 3,
    }
    assert result["unassigned"]["total"] == 1
    paths = {row["target"]: row["native_paths"] for row in result["routes"]}
    assert paths["a"] is None and paths[molsys] is None
    assert paths["c"] == {}
    assert paths["b"] == {
        molsys: {"first_assigned": True, "second_assigned": False},
        topology: {"first_assigned": False, "second_assigned": True},
    }
    assert result["access_all_outgoing_assigned"]["forms"] == 0
    assert result["access"]["declared_setter_candidates"] == 0
    assert result["access"]["iterator_candidates"] == {"inventory": 1, "structures": 0}

    complete = audit.consolidation(rows, graph, graph, fidelity)
    assert complete["external_nonidentity"]["direct_and_both_legs_assigned"] == 1
    assert complete["access_all_outgoing_assigned"] == result["access"]
    assert "routes" not in complete
    missing_direct = audit.consolidation(rows, graph, graph - {("a", "b")}, fidelity)
    assert missing_direct["external_nonidentity"]["direct_and_both_legs_assigned"] == 0


def test_cli_uses_live_gro_inventory_and_restores_visibility(monkeypatch, capsys):
    from molsysmt import configure
    from molsysmt.form import _dict_modules

    monkeypatch.setattr(
        sys,
        "argv",
        ["audit", "--consolidation", "--form", "file:gro", "--form", "file:gro"],
    )
    with configure.context(show_all_capabilities=False):
        audit.main()
        assert configure.show_all_capabilities is False
    report = json.loads(capsys.readouterr().out)
    assert report["scope"] == "static_candidates"
    (row,) = report["forms"]
    assert row["iterator"]["owner"] == "molsysmt.MolSys"
    assert report["access"]["forms"] == 1
    with configure.context(show_all_capabilities=True):
        assert report["access"]["reads"]["declared"] == sum(
            _dict_modules["file:gro"].attributes.values()
        )
    routes = {r["target"]: r for r in report["routes"]}
    assert set(routes) == set(row["conversion_targets"])
    assert routes["mdtraj.Topology"]["native_paths"]["molsysmt.Topology"] == {
        "first_assigned": True,
        "second_assigned": True,
    }
