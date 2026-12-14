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


def test_xtc_verifier_rejects_label_and_structure_exchanges():
    import numpy as np
    import pytest

    md = pytest.importorskip("mdtraj")
    from devtools.scripts.audit_native_conversion_routes import _verify_xtc_samples

    top = md.Topology()
    group = top.add_residue("GLY", top.add_chain())
    top.add_atom("CA", md.element.carbon, group, serial=9)
    xyz = np.arange(6, dtype=np.float32).reshape(2, 1, 3)
    trajectory = md.Trajectory(xyz.copy(), top, time=np.array([0, 1]))
    boxes = np.stack([np.eye(3), 2 * np.eye(3)])
    trajectory.unitcell_vectors = boxes
    _verify_xtc_samples(trajectory, ["9"], xyz, [0, 1], boxes)
    with pytest.raises(ValueError, match="serials"):
        _verify_xtc_samples(trajectory, ["8"], xyz, [0, 1], boxes)
    for samples, times, cells in [
        (xyz[::-1], [0, 1], boxes),
        (xyz, [1, 0], boxes),
        (xyz, [0, 1], boxes[::-1]),
    ]:
        with pytest.raises(AssertionError):
            _verify_xtc_samples(trajectory, ["9"], samples, times, cells)


def test_trajectory_pilot_observes_provider_rows_and_coordinate_width():
    import pytest

    pytest.importorskip("mdtraj")
    from devtools.scripts.audit_native_conversion_routes import (
        trajectory_metadata_pilot,
    )

    measured = trajectory_metadata_pilot(1)
    for fmt in ("xtc", "dcd"):
        reader = measured[fmt]["reader"]
        assert reader["source_intervals"] == [[0, 1], [2, 1]]
        assert reader["structures_returned"] == 2
        assert reader["coordinate_bytes_returned"] == 0


def test_resident_bridges_check_the_selected_atoms_chemistry_and_cells():
    import pytest

    for name in ("openmm", "mdtraj", "MDAnalysis"):
        pytest.importorskip(name)
    from devtools.scripts.audit_native_conversion_routes import resident_bridges

    routes = resident_bridges(1)["routes"]
    assert len(routes) == 14
    for row in routes:
        assert row["labels_match"], row
        carries_chemistry = row["via"] != "molsysmt.Topology"
        assert row["bonds_match"] == carries_chemistry, row
        assert row["formal_charges_match"] == carries_chemistry, row
        if not row["target"].endswith(".Topology"):
            assert row["coordinates_match"] and row["box_matches"], row
        if row["source"] == "MDAnalysis.Universe":
            assert row["cursor_restored"] and row["time_matches"], row
        if row["source"] == "openmm.Modeller":
            assert row["output_time"] == ([0, 1] if row["via"] else [0, 0])


def test_chemical_bridges_check_charges_graph_and_parent_labels():
    import pytest

    for name in ("rdkit", "openff.toolkit", "openmm", "parmed", "mdtraj"):
        pytest.importorskip(name)
    from devtools.scripts.audit_native_conversion_routes import chemical_bridges

    routes = chemical_bridges(1)["routes"]
    assert len(routes) == 12
    assert {r["via"] for r in routes} == {None, "molsysmt.MolSys"}
    for row in routes:
        if row["source"] == "parmed.Structure":
            assert row["atoms_match"] and row["bonds_match"], row
            if row["target"].startswith("openmm."):
                assert row["cell_present"], row
                if row["via"] is None:
                    assert row["insertion_code"] == "A"
        else:
            assert row["isomeric_graph_matches"], row
            if row["source"] == "openff.Molecule":
                assert row["openff_graph_matches"], row
