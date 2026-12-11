"""Keep a declared two-step path distinct from a fidelity verdict."""

from devtools.scripts.audit_native_conversion_routes import inventory, possible_hubs


def test_candidates_require_both_direct_legs_on_same_native_domain():
    graph = {
        ("a", "b"),
        ("a", "a"),
        ("a", "c"),
        ("a", "d"),
        ("c", "b"),
        ("a", "molsysmt.MolSys"),
        ("molsysmt.MolSys", "b"),
        ("a", "molsysmt.Topology"),
        ("molsysmt.Topology", "b"),
        ("molsysmt.Structures", "c"),
    }
    paths = possible_hubs(graph)
    assert paths == {
        ("a", "b"): ["molsysmt.MolSys", "molsysmt.Topology"],
        ("a", "c"): [],
        ("a", "d"): [],
        ("c", "b"): [],
    }
    summary = inventory(graph)
    assert summary["external"] == 4
    assert summary["with_native_path"] == 1


def test_pose_comparison_detects_same_shape_coordinate_swap_and_missing_bond():
    import numpy as np
    import pytest

    md = pytest.importorskip("mdtraj")
    pytest.importorskip("openmm")
    from openmm import app, unit

    from devtools.scripts.audit_native_conversion_routes import _pose_facts

    top = md.Topology()
    group = top.add_residue("GLY", top.add_chain())
    n = top.add_atom("N", md.element.nitrogen, group)
    ca = top.add_atom("CA", md.element.carbon, group)
    xyz = np.arange(6, dtype=np.float32).reshape(2, 3)
    incomplete = top.to_openmm()
    top.add_bond(n, ca)
    source = md.Trajectory(xyz[None], top)
    changed = app.Modeller(incomplete, unit.Quantity(xyz[::-1].copy(), unit.nanometer))
    facts = _pose_facts(changed, source, [0, 1])
    assert facts["labels_match"] and not facts["bonds_match"]
    assert not facts["coordinates_exact"] and facts["max_coordinate_error_nm"] == 3.0
