"""Testing the generated Tier 1 conversion-fidelity ratchet."""

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

SCRIPT_PATH = (
    Path(__file__).resolve().parents[2]
    / "devtools"
    / "scripts"
    / "audit_conversion_fidelity.py"
)


def _load_audit_module():
    spec = spec_from_file_location("audit_conversion_fidelity", SCRIPT_PATH)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_tier1_conversion_fidelity_audit_has_no_regressions():
    audit = _load_audit_module().build_audit()

    assert audit["scope"] == "direct Tier 1-to-Tier 1 registered conversions"
    assert audit["summary"]["tier1_forms"] > 0
    assert audit["summary"]["direct_edges"] == len(audit["edges"])
    assert not any(audit["violations"].values())


def test_compact_fidelity_baseline_roundtrips_current_debt():
    module = _load_audit_module()
    forms, edges = module._direct_tier1_edges()
    payload = module._baseline_payload(forms, edges)

    assert module._decode_masks(payload) == module._edge_pairs(edges)


def test_generated_matrix_never_calls_scoped_coverage_exhaustive():
    edges = _load_audit_module().build_audit()["edges"]

    for edge in edges:
        if edge["coverage"] == "scoped_preflight":
            assert edge["audited_scopes"] != ["all"]
            assert edge["audited_scopes"]
            assert edge["is_exhaustive"] is False


def test_identity_edges_require_explicit_execution_evidence():
    edges = _load_audit_module().build_audit()["edges"]
    # Selected coordinate copies below and the token-level checks in
    # test_declared_sequence_edges exercise these same-form projections.
    reviewed = {
        "molsysmt.MDCRDFileHandler",
        "XYZ",
        "file:xyz",
        "file:xyznpy",
        "string:amino_acids_1",
        "string:amino_acids_3",
    }
    assert {
        e["source"] for e in edges if e["source"] == e["target"] and e["is_exhaustive"]
    } == reviewed

    for edge in edges:
        if edge["source"] == edge["target"]:
            assert edge["possible_outcomes"] == ["exact", "rejected"]
            if edge["source"] in reviewed:
                assert edge["coverage"] == "exhaustive_preflight"
                assert edge["audited_scopes"] == ["all"]
                continue
            assert edge["coverage"] == "scoped_preflight"
            assert edge["audited_scopes"] == ["representation"]
            assert edge["is_exhaustive"] is False


def test_coordinate_identity_audits_match_selected_values(tmp_path):
    import numpy as np

    import molsysmt as msm

    values = np.arange(18, dtype=float).reshape(3, 2, 3)
    xyz = msm.pyunitwizard.quantity(values, "nm")
    ascii_path = tmp_path / "input.xyz"
    ascii_path.write_text(
        "3 2\n" + "\n".join(" ".join(map(str, row)) for row in values.reshape(-1, 3))
    )
    binary_path = tmp_path / "input.xyznpy"
    msm.convert(xyz, to_form=str(binary_path))
    for source, target in (
        (xyz, "XYZ"),
        (ascii_path, "file:xyz"),
        (binary_path, "file:xyznpy"),
    ):
        args = (
            {}
            if target == "XYZ"
            else {"output_filename": tmp_path / ("output" + source.suffix)}
        )
        result, report = msm.convert(
            source,
            to_form=target,
            selection=[1],
            structure_indices=[2, 0],
            strict=True,
            return_report=True,
            **args,
        )
        assert report.is_exhaustive and report.outcome == "exact"
        observed = result if target == "XYZ" else msm.convert(result, to_form="XYZ")
        np.testing.assert_array_equal(
            msm.pyunitwizard.get_value(observed, to_unit="nm"), values[[2, 0], 1:]
        )


def test_evidence_backed_native_declarative_routes_are_exhaustive():
    edges = {
        (edge["source"], edge["target"]): edge
        for edge in _load_audit_module().build_audit()["edges"]
    }
    routes = {
        ("molsysmt.MolSys", "molsysmt.MolSysDict"),
        ("molsysmt.Structures", "molsysmt.StructuresDict"),
        ("molsysmt.Topology", "molsysmt.TopologyDict"),
    }

    for route in routes:
        assert edges[route]["coverage"] == "exhaustive_preflight"
        assert edges[route]["audited_scopes"] == ["all"]
        assert edges[route]["is_exhaustive"] is True


def test_domain_cutover_routes_retain_honestly_scoped_preflight():
    import json

    module = _load_audit_module()
    baseline = json.loads(module.BASELINE_PATH.read_text())
    reviewed = baseline["reviewed_route_groups"]["chemical_states_separation_255"]
    assert reviewed["issue"] == "uibcdf/molsysmt#255"
    assert reviewed["scope"] == ["chemical_state"]
    assert len(reviewed["routes"]) == 13
    assert reviewed["guards"]
    edges = {
        (edge["source"], edge["target"]): edge for edge in module.build_audit()["edges"]
    }
    projected = {
        (source, target)
        for source in ("string:amino_acids_1", "string:amino_acids_3")
        for target in ("molsysmt.MolSys", "molsysmt.Topology")
    }
    assert projected <= set(map(tuple, reviewed["routes"]))
    for pair in reviewed["routes"]:
        edge = edges[tuple(pair)]
        if tuple(pair) in projected:
            assert edge["is_exhaustive"] is True
            assert edge["coverage"] == "exhaustive_preflight"
            assert edge["audited_scopes"] == ["all"]
            assert edge["possible_outcomes"] == ["equivalent", "lossy", "rejected"]
            continue
        assert edge["is_exhaustive"] is False
        assert edge["coverage"] == "scoped_preflight"
        assert edge["audited_scopes"] == ["chemical_state"]
    for selector in reviewed["guards"]:
        assert (module.REPOSITORY_ROOT / selector).is_file()
