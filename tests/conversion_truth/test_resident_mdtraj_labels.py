"""Check label types, selection, cell delivery and numeric PDB boundaries."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import ArgumentError

md = pytest.importorskip("mdtraj")
pytest.importorskip("openmm")


@pytest.mark.parametrize("kind", ["gro", "pdb", "h5"])
def test_reader_and_native_bridge_preserve_selected_labels_and_graph(kind, tmp_path):
    from tests.conversion_truth.test_declared_gro_edges import GRO_TEXT

    gro = tmp_path / "water.gro"
    gro.write_text(GRO_TEXT)
    reader, path, selection = {
        "gro": (md.formats.GroTrajectoryFile, gro, [2, 0, 2]),
        "pdb": (
            md.formats.PDBTrajectoryFile,
            msm.systems["rhodopsin"]["md_1u19.pdb"],
            [5, 0, 5, 4],
        ),
        "h5": (
            md.formats.HDF5TrajectoryFile,
            msm.systems["pentalanine"]["traj_pentalanine.h5"],
            [3, 1, 3, 2],
        ),
    }[kind]
    retained = sorted(set(selection))
    with reader(str(path)) as source:
        original = source.topology
        direct = msm.convert(source, to_form="mdtraj.Topology", selection=selection)
        native = msm.convert(
            source,
            to_form="molsysmt.MolSys",
            selection=selection,
            structure_indices=[0],
        )
        via = msm.convert(native, to_form="mdtraj.Topology")
        labels = dict(
            atom_id=True, atom_name=True, group_id=True, group_name=True, chain_id=True
        )
        expected = msm.get(
            original,
            element="atom",
            selection=retained,
            output_type="dictionary",
            **labels,
        )
        local = {atom: index for index, atom in enumerate(retained)}
        edges = sorted(
            (local[b.atom1.index], local[b.atom2.index], b.order, b.type)
            for b in original.bonds
            if b.atom1.index in local and b.atom2.index in local
        )
        for result in (direct, via):
            assert (
                msm.get(result, element="atom", output_type="dictionary", **labels)
                == expected
            )
            assert (
                sorted(
                    (b.atom1.index, b.atom2.index, b.order, b.type)
                    for b in result.bonds
                )
                == edges
            )
            assert all(
                (a.serial is None) == (original.atom(i).serial is None)
                for a, i in zip(result.atoms, retained, strict=True)
            )
            assert (
                result.chain(0).chain_id
                == original.atom(retained[0]).residue.chain.chain_id
            )


@pytest.mark.parametrize("source_kind", ["pdb", "modeller"])
@pytest.mark.parametrize("rows", [[], [0, 0]])
def test_selected_cells_and_identity_are_independent_of_atom_order(
    openmm_pdb_ensemble, source_kind, rows
):
    from openmm import app, unit

    source = openmm_pdb_ensemble
    if source_kind == "modeller":
        source = app.Modeller(
            source.topology, source.positions.in_units_of(unit.angstrom)
        )
    labels = ["003", "Q9", "901", "905"]
    for atom, label in zip(source.topology.atoms(), labels, strict=True):
        atom.id = label
    next(source.topology.residues()).id = "A8"
    selected = msm.convert(
        source,
        to_form="mdtraj.Trajectory",
        selection=[3, 1, 0, 1],
        structure_indices=rows,
    )
    assert [a.serial for a in selected.topology.atoms] == ["003", "Q9", 905]
    assert selected.topology.residue(0).resSeq == "A8"
    assert selected.xyz.shape == (len(rows), 3, 3)
    if rows:
        np.testing.assert_allclose(selected.unitcell_lengths, [[4, 5, 6]] * len(rows))
        np.testing.assert_array_equal(
            selected.time, [0, 0] if source_kind == "modeller" else [0, 1]
        )
    assert [a.id for a in source.topology.atoms()] == labels


@pytest.mark.parametrize("field", ["serial", "resSeq"])
def test_nonnumeric_pdb_label_rejected_before_open(
    mdtraj_selection_ensemble, tmp_path, field
):
    trajectory = mdtraj_selection_ensemble
    topology = trajectory.topology
    owner = topology.atom(2) if field == "serial" else topology.residue(1)
    setattr(owner, field, "Z2")
    target = tmp_path / "result.pdb"
    target.write_bytes(b"previous content")
    with pytest.raises(ArgumentError, match=field):
        msm.convert(trajectory, to_form=target)
    assert target.read_bytes() == b"previous content"
    assert getattr(owner, field) == "Z2"


@pytest.mark.parametrize("source_kind", ["mdtraj", "openmm"])
def test_standalone_inventory_keeps_unique_index_contract(
    builder_openmm_topology, source_kind
):
    source = builder_openmm_topology
    if source_kind == "mdtraj":
        source = md.Topology.from_openmm(source)
    with pytest.raises(ArgumentError):
        msm.convert(source, to_form="molsysmt.Topology", selection=[2, 1, 2])
    joined = msm.convert(source, to_form="molsysmt.MolSys", selection=[2, 1, 2])
    assert joined.topology.atoms.atom_name.tolist() == ["CA", "C"]


@pytest.mark.parametrize("as_modeller", [False, True])
@pytest.mark.parametrize("subset", [False, True])
def test_trp_cage_projections_match_loaded_openmm_models(as_modeller, subset):
    from openmm import app, unit

    pdb = app.PDBFile(str(msm.systems["Trp-Cage"]["1l2y.pdb"]))
    topology = pdb.topology
    source = app.Modeller(topology, pdb.positions) if as_modeller else pdb
    rows = [0] if as_modeller else [pdb.getNumFrames() - 1, 0, 1]
    atoms = [atom for atom in topology.atoms() if not subset or atom.name == "CA"]
    assert len(atoms) == (20 if subset else 304)
    indices = [a.index for a in atoms]
    selection = indices[::-1] if subset else "all"
    expected = [
        (a.id, a.name, a.residue.name, a.residue.id, a.residue.chain.id, a.formalCharge)
        for a in atoms
    ]
    local = {a: i for i, a in enumerate(atoms)}
    edges = sorted(
        (
            min(local[b[0]], local[b[1]]),
            max(local[b[0]], local[b[1]]),
            b.order,
            str(b.type),
        )
        for b in topology.bonds()
        if b[0] in local and b[1] in local
    )
    assert len(edges) == (0 if subset else 310)
    positions = np.stack(
        [
            pdb.getPositions(frame=i, asNumpy=True).value_in_unit(unit.nanometer)[
                indices
            ]
            for i in rows
        ]
    )
    cell = topology.getPeriodicBoxVectors().value_in_unit(unit.nanometer)
    for target in ("mdtraj.Trajectory", "molsysmt.MolSys"):
        result = msm.convert(
            source, to_form=target, selection=selection, structure_indices=rows
        )
        if target == "molsysmt.MolSys":
            result = msm.convert(result, to_form="mdtraj.Trajectory")
        labels = [
            (
                str(a.serial),
                a.name,
                a.residue.name,
                str(a.residue.resSeq),
                a.residue.chain.chain_id,
                a.formal_charge,
            )
            for a in result.topology.atoms
        ]
        assert labels == expected
        observed = sorted(
            (
                min(b[0].index, b[1].index),
                max(b[0].index, b[1].index),
                b.order,
                str(b.type),
            )
            for b in result.topology.bonds
        )
        assert observed == edges
        np.testing.assert_allclose(result.xyz, positions, atol=1e-7, rtol=0)
        np.testing.assert_allclose(
            result.unitcell_vectors,
            np.repeat([cell], len(rows), axis=0),
            atol=1e-6,
            rtol=0,
        )


def _labelled_topology():
    topology = md.Topology()
    chain = topology.add_chain(chain_id="A")
    for i, label in enumerate((md.Single, md.Double, md.Triple, md.Amide, md.Aromatic)):
        group = topology.add_residue(
            "LIG", chain, resSeq=i, segment_id="S1" if i == 0 else ""
        )
        left = topology.add_atom("C1", md.element.carbon, group, serial=2 * i)
        right = topology.add_atom("C2", md.element.carbon, group, serial=2 * i + 1)
        topology.add_bond(left, right, type=label, order=3 if i == 2 else None)
    return topology


@pytest.mark.parametrize("trajectory", [False, True])
def test_selected_mdtraj_provider_labels(trajectory):
    topology = _labelled_topology()
    source = md.Trajectory(np.zeros((1, 10, 3)), topology) if trajectory else topology
    for selection, expected in (
        ([0], {"segment_id"}),
        ([3, 2, 3], {"bond_type"}),
        ([0, 1], {"segment_id", "bond_type"}),
        ([2, 4, 5, 6, 7, 8, 9], set()),
    ):
        native, report = msm.convert(source, selection=selection, return_report=True)
        assert {issue.attribute for issue in report.issues} == expected
        assert {"source_metadata", "chemical_state"} <= set(report.audited_scopes)
        assert not report.is_exhaustive
        if expected:
            with pytest.raises(msm.NotCompatibleConversionError):
                msm.convert(source, selection=selection, strict=True)
        else:
            restored = msm.convert(native, to_form="mdtraj.Topology")
            assert [(b.type, b.order) for b in restored.bonds] == [
                (md.Triple, 3),
                (md.Amide, None),
                (md.Aromatic, None),
            ]
            msm.convert(source, selection=selection, strict=True)

    copy = msm.convert(source, to_form="mdtraj.Topology", selection=[1, 0])
    assert copy.residue(0).segment_id == "S1"
    assert list(copy.bonds)[0].type == md.Single


def test_mdtraj_topology_projection_checks_only_retained_chemistry():
    source = _labelled_topology()
    source.atom(9).formal_charge = 0
    for selection, expected in (
        ([], set()),
        ([0], {"segment_id"}),
        ([2, 4], set()),
        ([9], {"formal_charge"}),
        ([4, 5], {"bond_order", "bond_type", "bond_is_aromatic", "bonded_atom_pairs"}),
    ):
        _, report = msm.convert(
            source, to_form="molsysmt.Topology", selection=selection, return_report=True
        )
        assert {issue.attribute for issue in report.issues} == expected


def test_mdtraj_preflight_protects_existing_h5msm(tmp_path):
    target = tmp_path / "existing.h5msm"
    target.write_bytes(b"previous content")
    with pytest.raises(msm.NotCompatibleConversionError):
        msm.convert(_labelled_topology(), to_form=target, strict=True)
    assert target.read_bytes() == b"previous content"


def test_mdtraj_native_label_loss_reopens_in_recorda(tmp_path):
    recorda = pytest.importorskip("recorda")
    path = tmp_path / "projection.jsonl"
    with recorda.session("projection", path=path) as session:
        with pytest.raises(msm.NotCompatibleConversionError):
            msm.convert(_labelled_topology(), selection=[0, 1], strict=True)
    failure = recorda.inspect_operation(path, session.record.operations[0]["id"])
    assert failure.status == "failed"
    rejection = failure.operations[0]["outputs"]["rejection"]
    assert rejection["reason"] == "strict_loss"
    assert rejection["fields"] == ["bond_type", "segment_id"]


def _pose_ensemble():
    topology = _labelled_topology()
    topology.atom(2).formal_charge = 0
    return md.Trajectory(
        np.arange(90).reshape(3, 10, 3) / 100,
        topology,
        time=[7, 12, 19],
        unitcell_lengths=np.array([[2] * 3, [3] * 3, [4] * 3]),
        unitcell_angles=np.full((3, 3), 90),
    )


@pytest.mark.parametrize("target", ["openmm.Topology", "openmm.Modeller"])
def test_mdtraj_openmm_projection_reports_only_omitted_fields(target):
    source = _pose_ensemble()
    for rows, expected in (
        ([1], {"time"}),
        ([2, 0, 2], {"time", "box", "coordinates"}),
    ):
        options = dict(to_form=target, selection=[3, 2, 3], structure_indices=rows)
        if target == "openmm.Topology":
            expected.update(("box", "coordinates"))
        result, report = msm.convert(source, return_report=True, **options)
        assert {i.attribute for i in report.issues} == expected
        assert not report.is_exhaustive
        with pytest.raises(msm.NotCompatibleConversionError):
            msm.convert(source, strict=True, **options)
        topology = result if target == "openmm.Topology" else result.topology
        assert [(a.id, a.formalCharge) for a in topology.atoms()] == [
            ("2", 0),
            ("3", None),
        ]
        assert [(str(b.type), b.order) for b in topology.bonds()] == [("Double", None)]
        if target == "openmm.Modeller":
            from openmm import unit

            np.testing.assert_array_equal(
                result.positions.value_in_unit(unit.nanometer),
                source.xyz[rows[0], [2, 3]],
            )
            np.testing.assert_allclose(
                topology.getPeriodicBoxVectors().value_in_unit(unit.nanometer),
                source.unitcell_vectors[rows[0]],
                atol=1e-6,
            )
        else:
            assert topology.getPeriodicBoxVectors() is None

    report = msm.get_conversion_report(
        source, to_form=target, selection=[0], structure_indices=[1]
    )
    assert "segment_id" in {i.attribute for i in report.issues}
    assert "source_metadata" in report.audited_scopes


def test_mdtraj_openmm_empty_axes_distinguish_missing_pose_from_missing_atoms():
    source = _pose_ensemble()
    report = msm.get_conversion_report(
        source, to_form="openmm.Modeller", structure_indices=[]
    )
    assert report.outcome == "rejected"
    assert [(i.kind, i.attribute) for i in report.issues] == [
        ("missing_input", "coordinates")
    ]
    report = msm.get_conversion_report(source, to_form="openmm.Topology", selection=[])
    assert {i.attribute for i in report.issues} == {"time", "box"}
    report = msm.get_conversion_report(
        source, to_form="openmm.Topology", selection=[2], structure_indices=[]
    )
    assert not report.is_lossy


def test_mdtraj_topology_modeller_requires_and_projects_companion_coordinates():
    source = _pose_ensemble()
    target = "openmm.Modeller"
    report = msm.get_conversion_report(source.topology, to_form=target)
    assert report.outcome == "rejected"
    assert [(i.kind, i.attribute) for i in report.issues] == [
        ("missing_input", "coordinates")
    ]
    with pytest.raises(msm.NotCompatibleConversionError, match="coordinates"):
        msm.convert(source.topology, to_form=target)
    coordinates = msm.get(source, coordinates=True, structure_indices=[2])
    for options in ({"selection": [3, 2, 3]}, {"atom_indices": [3, 2, 3]}):
        obj = msm.convert(
            source.topology,
            to_form=target,
            coordinates=coordinates,
            strict=True,
            **options,
        )
        assert [a.id for a in obj.topology.atoms()] == ["2", "3"]
        np.testing.assert_array_equal(
            msm.pyunitwizard.get_value(msm.get(obj, coordinates=True), to_unit="nm")[0],
            source.xyz[2, [2, 3]],
        )
        assert [(str(b.type), b.order) for b in obj.topology.bonds()] == [
            ("Double", None)
        ]


def test_mdtraj_openmm_pose_recorda_reopens_selected_axes(tmp_path):
    recorda = pytest.importorskip("recorda")
    path = tmp_path / "pose.jsonl"
    options = dict(
        to_form="openmm.Modeller", selection=[3, 0, 3, 2], structure_indices=[2, 0, 2]
    )
    source = _pose_ensemble()
    with recorda.session("pose", path=path):
        (_, report), view = msm.convert(
            source, return_report=True, return_recorda=True, **options
        )
    outputs = recorda.inspect_operation(path, view.operation_id).operations[0][
        "outputs"
    ]
    fields = ["box", "coordinates", "segment_id", "time"]
    assert outputs["mdtraj_reader_preflight"]["fields"] == fields
    assert sorted(i.attribute for i in report.issues) == fields
    leg = outputs["conversion_path"][0]
    assert leg["mdtraj_inventory"]["source_atom_indices"] == [0, 2, 3]
    assert leg["mdtraj_pose"] == dict(
        source_structure_index=2,
        n_selected_structures=3,
        n_omitted_structures=2,
        box_transferred=True,
        time_omitted=True,
    )
    with recorda.session("rejected", path=tmp_path / "rejected.jsonl") as session:
        with pytest.raises(msm.NotCompatibleConversionError):
            msm.convert(source, strict=True, **options)
    failure = recorda.inspect_operation(
        tmp_path / "rejected.jsonl", session.record.operations[0]["id"]
    )
    assert failure.operations[0]["outputs"]["rejection"]["fields"] == fields
