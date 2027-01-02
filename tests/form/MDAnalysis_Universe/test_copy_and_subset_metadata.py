"""Preserving stored MDAnalysis data through public independent operations."""

import numpy as np
import pytest

import molsysmt as msm

_PAIRS = [(0, 1), (1, 2), (2, 3), (3, 4)]
_ORDERS = [1.5, 2, 1, None]
_TYPES = ["aromatic", "unrecognized bond class longer than eight", "single", "dative"]
_GUESSED = [False, True, False, True]
_FORMAL_CHARGES = [0, 0, 1, -1, 0]


@pytest.fixture
def stored_universe():
    """Build three structures with independently declared chemical metadata."""
    mda = pytest.importorskip("MDAnalysis")
    from MDAnalysis.core.topologyattrs import Bonds, FormalCharges

    universe = mda.Universe.empty(
        5,
        n_residues=2,
        n_segments=1,
        atom_resindex=[0, 0, 1, 1, 1],
        residue_segindex=[0, 0],
    )
    for name, values in (
        ("names", ["C1", "C2", "N", "O", "S"]),
        ("types", ["C", "C", "N", "O", "S"]),
        ("ids", [10, 11, 12, 13, 14]),
        ("resnames", ["L1", "L2"]),
        ("resids", [7, 7]),
        ("segids", ["source-chain"]),
    ):
        universe.add_TopologyAttr(name, values)
    universe.add_TopologyAttr(FormalCharges(_FORMAL_CHARGES))
    universe.add_TopologyAttr(
        Bonds(_PAIRS, order=_ORDERS, types=_TYPES, guessed=_GUESSED)
    )
    coordinates = np.arange(45, dtype=np.float32).reshape(3, 5, 3)
    universe.load_new(
        coordinates,
        format=mda.coordinates.memory.MemoryReader,
        order="fac",
        velocities=coordinates / 10,
        forces=coordinates / 100,
        dimensions=np.array(
            [
                [20, 30, 40, 80, 90, 100],
                [21, 31, 41, 81, 91, 101],
                [22, 32, 42, 82, 92, 102],
            ],
            dtype=np.float32,
        ),
        dt=2,
        time_offset=5,
    )
    universe.trajectory[1]
    return universe


def _source(universe, source_kind):
    if source_kind == "universe":
        return universe, [0, 1, 2, 3, 4]
    indices = [4, 1, 3, 2, 0]
    return universe.atoms[indices], indices


def _bonds(item):
    """Read stored values by stable atom labels, without chemical interpretation."""
    atoms = item.atoms
    topology = atoms.universe._topology
    members = set(atoms.indices.tolist())
    output = {}
    bonds = topology.bonds
    for pair, order, kind, guessed in zip(
        bonds.values, bonds.order, bonds.types, bonds._guessed, strict=True
    ):
        if all(index in members for index in pair):
            labels = tuple(
                sorted(int(atoms.universe.atoms.ids[index]) for index in pair)
            )
            output[labels] = (order, kind, bool(guessed))
    return output


def _stamp(universe):
    """Capture the complete fixture's cursor, arrays and stored declarations."""
    reader = universe.trajectory
    return (
        reader.frame,
        tuple(universe.atoms.ids),
        tuple(universe.atoms.names),
        tuple(universe.atoms.formalcharges),
        tuple(sorted(_bonds(universe).items())),
        reader.coordinate_array.tobytes(),
        reader.velocity_array.tobytes(),
        reader.force_array.tobytes(),
        reader.dimensions_array.tobytes(),
        reader.ts.dt,
        reader.ts.data.get("time_offset"),
    )


def _expected_bonds(indices, types=None):
    selected = set(indices)
    types = _TYPES if types is None else types
    return {
        (left + 10, right + 10): (order, kind, guessed)
        for (left, right), order, kind, guessed in zip(
            _PAIRS, _ORDERS, types, _GUESSED, strict=True
        )
        if left in selected and right in selected
    }


def _assert_stored_data(output, source, indices, structures):
    atoms = output.atoms
    np.testing.assert_array_equal(atoms.ids, np.array(indices) + 10)
    np.testing.assert_array_equal(atoms.names, source.atoms.names[indices])
    np.testing.assert_array_equal(
        atoms.formalcharges, np.array(_FORMAL_CHARGES)[indices]
    )
    assert _bonds(output) == _expected_bonds(indices)
    assert atoms.residues.resids.tolist() == [7, 7]
    assert atoms.segments.segids.tolist() == ["source-chain"]

    reader = atoms.universe.trajectory
    frame = reader.frame
    assert len(reader) == len(structures)
    try:
        for output_index, source_index in enumerate(structures):
            ts = reader[output_index]
            np.testing.assert_allclose(
                atoms.positions,
                source.trajectory.coordinate_array[source_index, indices],
            )
            assert ts.has_velocities
            np.testing.assert_allclose(
                atoms.velocities,
                source.trajectory.velocity_array[source_index, indices],
            )
            assert ts.has_forces
            np.testing.assert_allclose(
                atoms.forces, source.trajectory.force_array[source_index, indices]
            )
            np.testing.assert_allclose(
                ts.dimensions, source.trajectory.dimensions_array[source_index]
            )
            assert ts.time == 5 + 2 * source_index
    finally:
        reader[frame]


@pytest.mark.parametrize("source_kind", ["universe", "atomgroup"])
def test_public_copy_preserves_stored_data_independently(stored_universe, source_kind):
    item, indices = _source(stored_universe, source_kind)
    before = _stamp(stored_universe)

    output = msm.copy(item)

    assert output is not item
    assert output.atoms.universe is not stored_universe
    _assert_stored_data(output, stored_universe, indices, [0, 1, 2])
    output.atoms.positions += 100
    output.atoms.formalcharges = np.zeros(len(indices), dtype=int)
    output.atoms.universe._topology.bonds.order[0] = 4
    output.atoms.universe._topology.bonds.types[0] = "changed independent label"
    assert _stamp(stored_universe) == before


@pytest.mark.parametrize("source_kind", ["universe", "atomgroup"])
@pytest.mark.parametrize("operation", ["extract", "same_form", "to_universe"])
@pytest.mark.parametrize(
    "selection_kind", ["all", "atoms_and_structures", "structures"]
)
def test_public_extraction_preserves_stored_data(
    stored_universe, source_kind, operation, selection_kind
):
    item, indices = _source(stored_universe, source_kind)
    before = _stamp(stored_universe)
    selection = "all"
    structures = [0, 1, 2]
    options = {}
    if selection_kind == "atoms_and_structures":
        indices = [4, 1, 3, 2]
        selection = indices if source_kind == "universe" else [0, 1, 2, 3]
    if selection_kind != "all":
        structures = [2, 0]
        options["structure_indices"] = structures

    if operation == "extract":
        output = msm.extract(item, selection=selection, **options)
    else:
        target = (
            "MDAnalysis.Universe" if operation == "to_universe" else msm.get_form(item)
        )
        output = msm.convert(item, to_form=target, selection=selection, **options)

    assert output is not item
    assert output.atoms.universe is not stored_universe
    _assert_stored_data(output, stored_universe, indices, structures)
    assert _stamp(stored_universe) == before


@pytest.mark.parametrize("source_kind", ["universe", "atomgroup"])
def test_missing_bond_type_does_not_erase_other_stored_types(
    stored_universe, source_kind
):
    kinds = list(_TYPES)
    kinds[2] = None
    stored_universe._topology.bonds.types[2] = None
    item, indices = _source(stored_universe, source_kind)
    before = _stamp(stored_universe)

    output = msm.extract(item)

    assert _bonds(output) == _expected_bonds(indices, kinds)
    assert _stamp(stored_universe) == before


@pytest.mark.parametrize("source_kind", ["universe", "atomgroup"])
@pytest.mark.parametrize("operation", ["extract", "same_form"])
def test_structure_selection_preserves_stored_forces(
    stored_universe, source_kind, operation
):
    item, indices = _source(stored_universe, source_kind)
    before = _stamp(stored_universe)
    options = {"structure_indices": [2, 0]}

    if operation == "extract":
        output = msm.extract(item, **options)
    else:
        output = msm.convert(item, to_form=msm.get_form(item), **options)

    reader = output.atoms.universe.trajectory
    assert reader.ts.has_forces
    np.testing.assert_allclose(
        reader.force_array[:, output.atoms.indices],
        stored_universe.trajectory.force_array[[2, 0]][:, indices],
    )
    assert _stamp(stored_universe) == before


@pytest.mark.parametrize("source_kind", ["universe", "atomgroup"])
def test_native_projection_reports_forces_and_only_retained_opaque_bonds(
    stored_universe, source_kind, tmp_path, monkeypatch
):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    source, _ = _source(stored_universe, source_kind)
    select_opaque = [2, 1, 2] if source_kind == "universe" else [3, 1, 3]
    select_aromatic = [1, 0] if source_kind == "universe" else [1, 4]
    frames = [2, 0, 2]
    before = _stamp(stored_universe)
    (output, report), view = msm.convert(
        source,
        to_form="molsysmt.MolSys",
        selection=select_opaque,
        structure_indices=frames,
        return_report=True,
        return_recorda=True,
    )
    assert {issue.attribute for issue in report.issues} == {
        "forces",
        "bond_source_type",
    }
    assert output.topology.atoms.atom_id.tolist() == ["11", "12"]
    np.testing.assert_array_equal(output.structures.structure_id, frames)
    assert recorda.inspect_operation(view.journal_path, view.operation_id) == view
    (leg,) = view.operations[0]["outputs"]["conversion_path"]
    assert leg["mdanalysis_chemistry"]["n_omitted_bond_source_types"] == 1
    facts = leg["mdanalysis_structures"]
    assert facts["observed_structure_counts"]["forces"] == 3
    assert facts["source_atom_indices"] == [1, 2]
    assert facts["source_structure_indices"] == frames
    assert facts["restored_frame"] == 1
    _, report = msm.convert(
        source, selection=select_aromatic, structure_indices=frames, return_report=True
    )
    assert {issue.attribute for issue in report.issues} == {"forces"}
    assert _stamp(stored_universe) == before


@pytest.mark.parametrize("source_kind", ["universe", "atomgroup"])
def test_projection_audits_spatial_selection_on_requested_geometry(
    stored_universe, source_kind
):
    source, _ = _source(stored_universe, source_kind)
    stored_universe.trajectory[0]
    selected, report = msm.convert(
        source,
        to_form="molsysmt.MolSys",
        selection="prop x > 20",
        syntax="MDAnalysis",
        structure_indices=[2],
        return_report=True,
    )
    assert selected.topology.atoms.atom_id.tolist() == ["10", "11", "12", "13", "14"]
    assert {issue.attribute for issue in report.issues} == {
        "forces",
        "bond_source_type",
    }
    with pytest.raises(msm.NotCompatibleConversionError, match="bond_source_type"):
        msm.convert(
            source,
            to_form="molsysmt.MolSys",
            selection="prop x > 20",
            syntax="MDAnalysis",
            structure_indices=[2],
            strict=True,
        )
    assert stored_universe.trajectory.frame == 0


def test_atomgroup_to_mdtraj_matches_explicit_native_route(
    stored_universe, tmp_path, monkeypatch
):
    pytest.importorskip("mdtraj")
    pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    source, _ = _source(stored_universe, "atomgroup")
    selection = [3, 1, 3]
    frames = [2, 0, 2]
    before = _stamp(stored_universe)
    (direct, report), view = msm.convert(
        source,
        to_form="mdtraj.Trajectory",
        selection=selection,
        structure_indices=frames,
        return_report=True,
        return_recorda=True,
    )
    native = msm.convert(
        source, to_form="molsysmt.MolSys", selection=selection, structure_indices=frames
    )
    staged = msm.convert(native, to_form="mdtraj.Trajectory")
    np.testing.assert_array_equal(direct.xyz, staged.xyz)
    np.testing.assert_allclose(
        direct.xyz, stored_universe.trajectory.coordinate_array[frames][:, [1, 2]] / 10
    )
    np.testing.assert_array_equal(direct.unitcell_vectors, staged.unitcell_vectors)
    np.testing.assert_array_equal(direct.time, [9, 5, 9])
    assert [str(atom.serial) for atom in direct.topology.atoms] == ["11", "12"]
    assert {"velocities", "forces", "structure_id", "bond_source_type"} <= {
        issue.attribute for issue in report.issues
    }
    final_leg = view.operations[0]["outputs"]["conversion_path"][-1]
    assert final_leg["mdtraj_native_projection"] == {
        "velocities_omitted": True,
        "time_source": "native_time",
    }
    assert _stamp(stored_universe) == before


@pytest.mark.parametrize("source_kind", ["universe", "atomgroup"])
def test_materialized_inventory_refuses_duplicate_atoms_without_reading_trajectory(
    stored_universe, source_kind, monkeypatch
):
    source, _ = _source(stored_universe, source_kind)

    def unexpected_visit(index):
        pytest.fail(
            f"Duplicate atoms must be rejected before reading structure {index}."
        )

    monkeypatch.setattr(stored_universe.trajectory, "_read_frame", unexpected_visit)
    repeated = [2, 1, 2]
    with pytest.raises(msm.NotCompatibleConversionError, match="unique atoms"):
        msm.convert(source, to_form="MDAnalysis.Universe", selection=repeated)
    with pytest.raises(msm.NotCompatibleConversionError, match="unique atoms"):
        msm.extract(source, selection=repeated)
    assert stored_universe.trajectory.frame == 1


@pytest.mark.parametrize("source_kind", ["universe", "atomgroup"])
@pytest.mark.parametrize("operation", ["extract", "same_form"])
def test_unrestricted_no_copy_returns_the_original(
    stored_universe, source_kind, operation
):
    item, _ = _source(stored_universe, source_kind)
    before = _stamp(stored_universe)

    if operation == "extract":
        output = msm.extract(item, copy_if_all=False)
    else:
        output = msm.convert(item, to_form=msm.get_form(item), copy_if_all=False)

    assert output is item
    assert _stamp(stored_universe) == before


@pytest.fixture
def labelled_universe():
    mda = pytest.importorskip("MDAnalysis")
    source = mda.Universe.empty(
        4, n_residues=2, atom_resindex=[0, 0, 1, 1], trajectory=True
    )
    for name, values in (
        ("names", ["C1", "O1", "C2", "N2"]),
        ("elements", ["C", "O", "C", "N"]),
        ("ids", [7, 13, 18, 21]),
        ("resnames", ["LIG", "LIG"]),
        ("resids", [2, 3]),
        ("resnums", [2, 11]),
        ("segids", ["S1"]),
        ("chainIDs", ["A", "A", "B", "B"]),
        ("icodes", ["", "X"]),
    ):
        source.add_TopologyAttr(name, values)
    source.atoms.positions = np.arange(12).reshape(4, 3)
    return source


@pytest.mark.parametrize(
    "source_kind,target",
    [
        (kind, target)
        for kind in ("topology", "universe", "atomgroup")
        for target in ("molsysmt.MolSys", "molsysmt.Topology", "mdtraj.Trajectory")
        if kind != "topology" or target != "mdtraj.Trajectory"
    ],
)
def test_selected_source_labels_and_elements(labelled_universe, source_kind, target):
    universe = labelled_universe
    if target == "mdtraj.Trajectory":
        pytest.importorskip("mdtraj")
    source = {
        "topology": universe._topology,
        "universe": universe,
        "atomgroup": universe.atoms[[3, 1, 2, 3]],
    }[source_kind]
    parent = [1, 2, 3] if source_kind == "atomgroup" else [0, 1, 2, 3]
    expected = universe.atoms[parent]
    result, report = msm.convert(source, to_form=target, return_report=True)
    assert {issue.attribute for issue in report.issues} == {"insertion_code", "resnum"}
    assert {"topology", "source_metadata"} <= set(report.audited_scopes)
    with pytest.raises(msm.NotCompatibleConversionError):
        msm.convert(source, to_form=target, strict=True)
    fields = msm.get(
        result, element="atom", atom_type=True, chain_id=True, atom_id=True
    )
    assert fields == [
        expected.elements.tolist(),
        expected.chainIDs.tolist(),
        expected.ids.astype(str).tolist(),
    ]
    if target == "mdtraj.Trajectory":
        assert [group.segment_id for group in result.topology.residues] == ["S1", "S1"]
        np.testing.assert_allclose(result.xyz[0], expected.positions / 10)
    else:
        assert msm.get(result, element="chain", chain_name=True) == ["S1", "S1"]
    selected = msm.convert(source, to_form=target, selection=[1], strict=True)
    assert msm.get(selected, element="atom", chain_id=True) == ["A"]
    assert universe.atoms.chainIDs.tolist() == ["A", "A", "B", "B"]


def test_mixed_group_chain_ids_are_checked_on_retained_atoms(labelled_universe):
    pytest.importorskip("mdtraj")
    source = labelled_universe
    source.atoms.chainIDs = ["A", "B", "B", "B"]
    source.add_TopologyAttr("types", ["c3", "O", "C", "N"])
    native, report = msm.convert(source, selection=[0, 1], return_report=True)
    assert msm.get(native, element="atom", chain_id=True, atom_type=True) == [
        ["A", "B"],
        ["C", "O"],
    ]
    assert {issue.attribute for issue in report.issues} == {"atom_source_type"}
    target = "mdtraj.Trajectory"
    report = msm.get_conversion_report(source, to_form=target, selection=[0, 1])
    assert report.outcome == "rejected"
    assert {issue.attribute for issue in report.issues} == {
        "chain_index",
        "atom_source_type",
    }
    with pytest.raises(msm.NotCompatibleConversionError):
        msm.convert(source, to_form=target, selection=[0, 1], strict=True)
    result = msm.convert(source, to_form=target, selection=[1], strict=True)
    assert result.topology.chain(0).chain_id == "B"


def test_label_projection_recorda_retains_parent_positions(labelled_universe, tmp_path):
    pytest.importorskip("mdtraj")
    recorda = pytest.importorskip("recorda")
    source = labelled_universe.atoms[[3, 1, 2, 3]]
    path = tmp_path / "mda.jsonl"
    with recorda.session("labels", path=path):
        (_, report), view = msm.convert(
            source,
            to_form="mdtraj.Trajectory",
            selection=[3, 1, 0],
            return_report=True,
            return_recorda=True,
        )
    outputs = recorda.inspect_operation(path, view.operation_id).operations[0][
        "outputs"
    ]
    assert outputs["mdanalysis_preflight"]["fields"] == ["insertion_code", "resnum"]
    assert report.is_lossy
    leg = outputs["conversion_path"][0]
    assert leg["mdanalysis_inventory"]["source_atom_indices"] == [1, 3]
    assert leg["mdanalysis_labels"]["chain_source"] == "chainIDs"
    assert leg["mdanalysis_labels"]["element_source"] == "elements"
    assert leg["mdanalysis_mdtraj"]["n_segment_labels"] == 2
