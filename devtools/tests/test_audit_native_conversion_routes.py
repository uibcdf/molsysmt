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


def test_pdbfixer_comparison_keeps_default_and_explicit_chain_id_results_separate():
    import pytest

    for package in ("mdtraj", "openmm", "pdbfixer"):
        pytest.importorskip(package)
    from devtools.scripts.audit_native_conversion_routes import pilot

    poses = {
        (row["via"], row["output_options"].get("pdb_chain_id")): row
        for row in pilot(1)["rows"]
        if row["target"] == "pdbfixer.PDBFixer"
    }
    assert poses[None, None]["chain_ids_match"]
    assert not poses["molsysmt.MolSys", None]["chain_ids_match"]
    assert poses["molsysmt.MolSys", "chain_id"]["chain_ids_match"]
    for pose in poses.values():
        assert pose["atom_ids_match"] and pose["labels_match"]
        assert pose["coordinates_exact"] and pose["box_matches"] and pose["bonds_match"]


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
    assert len(routes) == 16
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
    for fixture, labels in (
        ("mapped_hydrogens", [23, 7, 19]),
        ("mapped_conformers", [8, 0, 0, 0, 37] + [0] * 7),
    ):
        witnesses = {
            row["via"]: row["atom_map"]
            for row in routes
            if row.get("fixture") == fixture
        }
        assert witnesses == {None: labels, "molsysmt.MolSys": [0] * len(labels)}


def test_runtime_bridges_distinguish_live_cell_from_declared_topology():
    import numpy as np
    import pytest

    pytest.importorskip("openmm")
    pytest.importorskip("pdbfixer")
    from devtools.scripts.audit_native_conversion_routes import runtime_bridges

    rows = runtime_bridges(1)["rows"]
    assert len(rows) == 11
    by_route = {(r["target"], r["via"]): r for r in rows}
    for hub in (None, "molsysmt.Structures"):
        assert by_route["XYZ", hub]["coordinates_exact"]
    for target in (
        "openmm.Topology",
        "openmm.Modeller",
        "pdbfixer.PDBFixer",
        "file:pdb",
    ):
        direct = by_route[target, None]
        assert direct["labels_match"] and direct["box_matches"]
        assert direct["insertion_codes"] == ["B"] * 3
        assert direct["formal_charges"] == [0, -1, None]
        assert direct["bond_pairs"] == [[0, 1], [1, 2]]
        if target != "file:pdb":
            assert direct["serials"] == ["12", "13", "14"]
            assert direct["bond_orders"] == [1, 1]
        staged = by_route[target, "molsysmt.MolSys"]
        assert staged["labels_match"] and staged["bond_pairs"] == direct["bond_pairs"]
        if target != "file:pdb":
            assert staged["formal_charges"] == direct["formal_charges"]
            assert staged["serials"] == direct["serials"]
            assert staged["bond_orders"] == direct["bond_orders"]
        if target != "openmm.Topology":
            assert staged["box_matches"]
            for row in (direct, staged):
                assert row["max_error_nm"] <= (
                    5.01e-5 if target == "file:pdb" else 1e-12
                )
    top = by_route["openmm.Topology", None]
    np.testing.assert_array_equal(top["box_nm"], np.diag([3.0, 3.0, 3.0]))
    # A topology exported from a live native snapshot legitimately has its current cell.
    through_pose = by_route["openmm.Topology", "molsysmt.MolSys"]
    np.testing.assert_array_equal(
        through_pose["box_nm"], [[4.0, 0, 0], [0.2, 5.0, 0], [0.1, 0.3, 6.0]]
    )
    assert not through_pose["box_matches"]
    assert by_route["openmm.Topology", "molsysmt.Topology"]["labels_match"]


def test_cryst1_comparison_checks_lengths_and_angles_separately():
    import numpy as np

    from devtools.scripts.audit_native_conversion_routes import _matches_cryst1

    expected = np.eye(3)
    assert _matches_cryst1(expected * 1.000049, expected)
    assert not _matches_cryst1(expected * 1.000051, expected)
    for degrees, matches in ((0.0049, True), (0.0051, False)):
        observed = expected.copy()
        angle = np.radians(degrees)
        observed[1] = [np.sin(angle), np.cos(angle), 0]
        assert _matches_cryst1(observed, expected) is matches
