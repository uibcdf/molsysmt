"""Receive the three OpenMM runtime forms against one controlled Reference pose."""

from pathlib import Path

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import (
    ArgumentError,
    NotCompatibleConversionError,
    NotImplementedMethodError,
    StructuralInconsistencyError,
)
from molsysmt.form import _dict_modules, load_converter

SIM, CTX, STATE = "openmm.Simulation", "openmm.Context", "openmm.State"
SOURCES = (SIM, CTX, STATE)
NATIVE = [(source, "molsysmt.Structures") for source in SOURCES] + [
    (SIM, "molsysmt.MolSys")
]
POSES = ("openmm.Modeller", "pdbfixer.PDBFixer", "file:pdb")
INVENTORIES = ("openmm.Topology", "molsysmt.Topology")
LINKS = [(SIM, CTX), (CTX, "openmm.System")]
EDGES = (
    set(NATIVE + LINKS)
    | {(SIM, target) for target in (*POSES, *INVENTORIES)}
    | {(source, source) for source in SOURCES}
    | {(STATE, "XYZ")}
)
XYZ = np.arange(12).reshape(4, 3) / 7 + 0.123456789
VELOCITIES = 0.25 - XYZ * 3
CELL = np.array([[4.0, 0.0, 0.0], [0.2, 5.0, 0.0], [0.1, 0.3, 6.0]])
ORIGINAL = np.diag([3.0, 3.0, 3.0])


def test_cookbook_snapshot_capture():
    pytest.importorskip("openmm")
    page = (
        Path(__file__).resolve().parents[3]
        / "docs/content/user/cookbook/delivering_coordinates.md"
    )
    section = (
        page.read_text()
        .split("## Capturing an OpenMM state", 1)[1]
        .split("\n## ", 1)[0]
    )
    source = section.split("```python\n", 1)[1].split("```", 1)[0]
    namespace = {}
    exec(compile(source, str(page), "exec"), namespace)
    series = namespace["series"]
    check_quantity(series.coordinates, [[[0.1, 0.2, 0.3]]] * 2, "nm")
    assert series.velocities is None


@pytest.fixture
def runtime():
    mm = pytest.importorskip("openmm")
    from openmm import app, unit

    topology = app.Topology()
    group = topology.addResidue("LIG", topology.addChain("A"), "29")
    system = mm.System()
    atoms = []
    elements = (
        app.element.nitrogen,
        app.element.carbon,
        app.element.oxygen,
        app.element.sulfur,
    )
    for i, element in enumerate(elements):
        atoms.append(
            topology.addAtom(element.symbol + str(i), element, group, str(i + 11))
        )
        system.addParticle(element.mass)
    for a, b in zip(atoms[:-1], atoms[1:], strict=True):
        topology.addBond(a, b, app.Single, 1)
    topology.setPeriodicBoxVectors(ORIGINAL * unit.nanometer)
    simulation = app.Simulation(
        topology,
        system,
        mm.VerletIntegrator(0.001),
        mm.Platform.getPlatformByName("Reference"),
    )
    context = simulation.context
    context.setPositions(XYZ * unit.nanometer)
    context.setVelocities(VELOCITIES * unit.nanometer / unit.picosecond)
    context.setTime(3.75 * unit.picosecond)
    context.setStepCount(299)
    context.setPeriodicBoxVectors(*(CELL * unit.nanometer))
    state = context.getState(getPositions=True, getVelocities=True)
    yield {SIM: simulation, CTX: context, STATE: state}
    assert context.getStepCount() == 299
    np.testing.assert_array_equal(
        topology.getPeriodicBoxVectors().value_in_unit(unit.nanometer), ORIGINAL
    )
    assert [atom.id for atom in topology.atoms()] == ["11", "12", "13", "14"]


@pytest.fixture(params=["public", "adapter"])
def convert(request):
    def run(item, target, atoms="all", **kwargs):
        if request.param == "public":
            result = msm.convert(item, to_form=target, selection=atoms, **kwargs)
        else:
            module = _dict_modules[msm.get_form(item)]
            adapter = load_converter(module, module._convert_to[target])
            result = adapter(item, atom_indices=atoms, **kwargs)
        assert msm.get_form(result) == target
        return result

    return run


def check_quantity(actual, expected, unit):
    assert actual is not None
    np.testing.assert_allclose(
        puw.get_value(actual, to_unit=unit), expected, rtol=0, atol=2e-14
    )


@pytest.mark.parametrize("source,target", NATIVE)
@pytest.mark.parametrize("models,count", [("all", 1), (0, 1), ([0, 0], 2), ([], 0)])
@pytest.mark.parametrize("selection", [[3, 2, 1, 3], []])
def test_native_series(runtime, convert, source, target, models, count, selection):
    with puw.context(standard_units=["pm", "fs", "radians"]):
        result = convert(runtime[source], target, selection, structure_indices=models)
    if target == "molsysmt.MolSys":
        kept = sorted(set(selection))
        series = result.structures
        assert result.topology.atoms.atom_id.tolist() == [str(i + 11) for i in kept]
        bonds = msm.get(result, element="bond", bonded_atom_pairs=True)
        assert sorted(tuple(sorted(pair)) for pair in bonds) == (
            [(0, 1), (1, 2)] if kept else []
        )
    else:
        kept = selection
        series = result
    assert (series.n_structures, series.n_atoms) == (count, len(kept))
    check_quantity(series.coordinates, np.repeat(XYZ[None, kept], count, axis=0), "nm")
    check_quantity(
        series.velocities, np.repeat(VELOCITIES[None, kept], count, axis=0), "nm/ps"
    )
    check_quantity(series.time, np.repeat([3.75], count), "ps")
    check_quantity(series.box, np.repeat(CELL[None], count, axis=0), "nm")


@pytest.mark.parametrize("source,target", NATIVE)
def test_single_snapshot_no_alias(runtime, convert, source, target, monkeypatch):
    from openmm import unit

    context = runtime[CTX]
    get_state = context.getState
    calls = []

    def capture(*args, **kwargs):
        calls.append(kwargs)
        return get_state(*args, **kwargs)

    monkeypatch.setattr(context, "getState", capture)
    result = convert(runtime[source], target)
    assert len(calls) == (0 if source == STATE else 1)
    series = result.structures if target == "molsysmt.MolSys" else result
    context.setPositions(XYZ * 2 * unit.nanometer)
    context.setVelocities(VELOCITIES * 2 * unit.nanometer / unit.picosecond)
    check_quantity(series.coordinates, XYZ[None], "nm")
    check_quantity(series.velocities, VELOCITIES[None], "nm/ps")
    for output, captured in (
        (series.coordinates, runtime[STATE].getPositions(asNumpy=True)),
        (series.velocities, runtime[STATE].getVelocities(asNumpy=True)),
    ):
        assert not np.shares_memory(puw.get_value(output), puw.get_value(captured))
    series.set_coordinates(value=puw.quantity(2 * XYZ[None], "nm"))
    series.set_velocities(value=puw.quantity(2 * VELOCITIES[None], "nm/ps"))
    check_quantity(runtime[STATE].getPositions(asNumpy=True), XYZ, "nm")
    check_quantity(runtime[STATE].getVelocities(asNumpy=True), VELOCITIES, "nm/ps")


@pytest.mark.parametrize("source", SOURCES)
def test_repeated_snapshot_getters(runtime, source):
    item = runtime[source]
    assert msm.get(item, n_structures=True, structure_indices=[0, 0]) == 2
    assert msm.get(item, n_structures=True, structure_indices=[]) == 0
    check_quantity(
        msm.get(item, time=True, structure_indices=[0, 0]), [3.75, 3.75], "ps"
    )
    check_quantity(
        msm.get(
            item,
            element="atom",
            selection=[3, 1],
            velocities=True,
            structure_indices=[0, 0],
        ),
        np.repeat(VELOCITIES[None, [3, 1]], 2, axis=0),
        "nm/ps",
    )


@pytest.mark.parametrize(
    "positions,velocities", [(True, False), (False, True), (False, False)]
)
def test_partial_state(runtime, convert, positions, velocities):
    state = runtime[CTX].getState(getPositions=positions, getVelocities=velocities)
    assert msm.has_attribute(state, "coordinates") == positions
    assert msm.has_attribute(state, "velocities") == velocities
    assert msm.has_attribute(state, "velocities", include_none=True)
    if not positions:
        assert msm.get(state, coordinates=True) is None
    if not velocities:
        assert msm.get(state, velocities=True) is None
    assert msm.get(state, n_atoms=True) == (4 if positions or velocities else None)
    atoms = [3, 1, 3] if positions or velocities else "all"
    for _ in range(2):
        result = convert(state, "molsysmt.Structures", atoms)
        check_quantity(result.box, CELL[None], "nm")
        check_quantity(result.time, [3.75], "ps")
        if positions:
            check_quantity(result.coordinates, XYZ[None, atoms], "nm")
        else:
            assert result.coordinates is None
        if velocities:
            check_quantity(result.velocities, VELOCITIES[None, atoms], "nm/ps")
        else:
            assert result.velocities is None
    if positions:
        xyz = convert(state, "XYZ", atoms, structure_indices=[0, 0])
        check_quantity(xyz, np.repeat(XYZ[None, atoms], 2, axis=0), "nm")
    else:
        with pytest.raises(NotCompatibleConversionError, match="coordinates"):
            convert(state, "XYZ")


def test_forces_only_identify_particles_but_cannot_supply_positions(runtime, convert):
    state = runtime[CTX].getState(getForces=True)
    assert msm.get(state, n_atoms=True) == 4
    assert msm.get(state, element="atom", atom_index=True) == [0, 1, 2, 3]
    result = convert(state, "molsysmt.Structures")
    assert result.coordinates is None and result.velocities is None
    check_quantity(result.time, [3.75], "ps")
    check_quantity(result.box, CELL[None], "nm")


def test_snapshot_reports_captured_losses_before_fetching_coordinates(
    runtime, monkeypatch, tmp_path
):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    state = runtime[CTX].getState(
        getPositions=True, getVelocities=True, getForces=True, getEnergy=True
    )
    atoms = [3, 0, 3]
    rows = [0, 0]
    (xyz, report), view = msm.convert(
        state,
        to_form="XYZ",
        selection=atoms,
        structure_indices=rows,
        return_report=True,
        return_recorda=True,
    )
    check_quantity(xyz, np.repeat(XYZ[None, atoms], 2, axis=0), "nm")
    captured = {"step_count", "forces", "potential_energy", "kinetic_energy"}
    fields = {issue.attribute for issue in report.issues}
    assert fields == captured | {"velocities", "time", "box"}
    assert report.outcome == "lossy" and "structures" in report.audited_scopes
    assert recorda.inspect_operation(view.journal_path, view.operation_id) == view
    (leg,) = view.operations[0]["outputs"]["conversion_path"]
    assert set(leg["openmm_snapshot_projection"]["omitted_fields"]) == fields
    assert leg["openmm_snapshot"]["step"] == 299

    (series, resident_report), view = msm.convert(
        state,
        to_form="molsysmt.Structures",
        selection=atoms,
        structure_indices=rows,
        return_report=True,
        return_recorda=True,
    )
    assert {issue.attribute for issue in resident_report.issues} == captured
    (leg,) = view.operations[0]["outputs"]["conversion_path"]
    assert set(leg["openmm_snapshot_projection"]["omitted_fields"]) == captured
    check_quantity(
        series.velocities, np.repeat(VELOCITIES[None, atoms], 2, axis=0), "nm/ps"
    )
    staged, staged_report = msm.convert(series, to_form="XYZ", return_report=True)
    check_quantity(staged, np.repeat(XYZ[None, atoms], 2, axis=0), "nm")
    assert {issue.attribute for issue in staged_report.issues} == {
        "velocities",
        "time",
        "box",
    }

    def fail(**kwargs):
        pytest.fail("Strict preflight must not fetch selected position vectors.")

    monkeypatch.setattr(state, "getPositions", fail)
    with pytest.raises(NotCompatibleConversionError, match="forces"):
        msm.convert(state, to_form="XYZ", strict=True)


def test_snapshot_report_distinguishes_empty_selection_and_uncaptured_fields(runtime):
    state = runtime[CTX].getState(getPositions=True)
    _, report = msm.convert(state, to_form="XYZ", return_report=True)
    assert {issue.attribute for issue in report.issues} == {"step_count", "time", "box"}
    state = runtime[CTX].getState(getPositions=True, getForces=True, getVelocities=True)
    _, report = msm.convert(state, to_form="XYZ", atom_indices=[], return_report=True)
    assert {issue.attribute for issue in report.issues} == {"step_count", "time", "box"}
    xyz, report = msm.convert(
        state, to_form="XYZ", structure_indices=[], return_report=True, strict=True
    )
    assert xyz.shape == (0, 4, 3) and not report.issues
    forces_only = runtime[CTX].getState(getForces=True)
    with pytest.raises(NotCompatibleConversionError, match="coordinates"):
        msm.convert(forces_only, to_form="XYZ", strict=True)


def test_native_inventory_reports_selected_insertion_codes(
    runtime, monkeypatch, tmp_path
):
    pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    source = runtime[SIM]
    next(source.topology.residues()).insertionCode = "B"
    atoms = [3, 1, 3]
    topo, direct_report = msm.convert(
        source, to_form="openmm.Topology", selection=atoms, return_report=True
    )
    assert next(topo.residues()).insertionCode == "B"
    assert "insertion_code" not in {issue.attribute for issue in direct_report.issues}
    (model, native_report), view = msm.convert(
        source,
        to_form="molsysmt.MolSys",
        selection=atoms,
        return_report=True,
        return_recorda=True,
    )
    (issue,) = (
        issue for issue in native_report.issues if issue.attribute == "insertion_code"
    )
    assert issue.scope == "source_metadata"
    assert "source_metadata" in native_report.audited_scopes
    assert model.topology.atoms.atom_id.tolist() == ["12", "14"]
    (leg,) = view.operations[0]["outputs"]["conversion_path"]
    assert leg["openmm_native_inventory"] == {
        "n_groups_with_omitted_insertion_codes": 1
    }
    with pytest.raises(NotCompatibleConversionError, match="insertion_code"):
        msm.convert(topo, to_form="molsysmt.Topology", strict=True)
    _, empty_report = msm.convert(
        source, to_form="molsysmt.MolSys", selection=[], return_report=True
    )
    assert "insertion_code" not in {issue.attribute for issue in empty_report.issues}


@pytest.mark.parametrize("target", (*POSES, *INVENTORIES))
@pytest.mark.parametrize(
    "selection,kept", [("all", [0, 1, 2, 3]), ([3, 2, 1, 3], [1, 2, 3])]
)
def test_inventory_and_pose(runtime, convert, target, selection, kept, tmp_path):
    from openmm import app, unit

    if target == "pdbfixer.PDBFixer":
        pytest.importorskip("pdbfixer")
    kwargs = (
        {"output_filename": str(tmp_path / "model.pdb")} if target == "file:pdb" else {}
    )
    with puw.context(standard_units=["pm", "fs"]):
        result = convert(runtime[SIM], target, selection, **kwargs)
    atoms = list(runtime[SIM].topology.atoms())
    if target == "molsysmt.Topology":
        assert result.atoms.atom_id.tolist() == [atoms[i].id for i in kept]
        return
    if target == "file:pdb":
        assert result == kwargs["output_filename"]
        result = app.PDBFile(result)
    topology = result if target == "openmm.Topology" else result.topology
    assert [a.name for a in topology.atoms()] == [atoms[i].name for i in kept]
    assert [a.residue.id for a in topology.atoms()] == ["29"] * len(kept)
    assert {tuple(sorted((a.index, b.index))) for a, b in topology.bonds()} == {
        (i, i + 1) for i in range(len(kept) - 1)
    }
    if target != "file:pdb":
        assert [a.id for a in topology.atoms()] == [atoms[i].id for i in kept]
        assert all(b.order == 1 for b in topology.bonds())
    if target == "openmm.Topology":
        check_quantity(topology.getPeriodicBoxVectors(), ORIGINAL, "nm")
        return
    tolerance = 5.1e-5 if target == "file:pdb" else 2e-14
    np.testing.assert_allclose(
        result.positions.value_in_unit(unit.nanometer),
        XYZ[kept],
        rtol=0,
        atol=tolerance,
    )
    np.testing.assert_allclose(
        topology.getPeriodicBoxVectors().value_in_unit(unit.nanometer),
        CELL,
        rtol=0,
        atol=0.0007 if target == "file:pdb" else 2e-14,
    )


@pytest.mark.parametrize("source,target", LINKS)
def test_whole_runtime_links(runtime, convert, source, target):
    result = convert(runtime[source], target)
    if target == CTX:
        assert result is runtime[CTX]
    else:
        assert result.getNumParticles() == 4
        assert result.this == runtime[SIM].system.this
    with pytest.raises(NotImplementedMethodError):
        convert(runtime[source], target, [3, 1])


@pytest.mark.parametrize("source", SOURCES)
def test_same_form_reuse_is_explicit(runtime, convert, source):
    item = runtime[source]
    assert convert(item, source, copy_if_all=False) is item
    with pytest.raises(NotImplementedMethodError):
        convert(item, source)
    with pytest.raises(NotImplementedMethodError):
        convert(item, source, [1], copy_if_all=False)


@pytest.mark.parametrize("source", SOURCES)
def test_invalid_axes(runtime, convert, source):
    for selection, models in [([4], [0]), ([-1], [0]), ([0], [1])]:
        with pytest.raises(ArgumentError):
            convert(
                runtime[source],
                "molsysmt.Structures",
                selection,
                structure_indices=models,
            )


@pytest.mark.parametrize("target", [*POSES, CTX])
@pytest.mark.parametrize("models", [[], [0, 0]])
def test_single_pose_cannot_drop_structure_requests(
    runtime, convert, target, models, tmp_path
):
    if target == "pdbfixer.PDBFixer":
        pytest.importorskip("pdbfixer")
    path = tmp_path / "invalid.pdb"
    kwargs = {"output_filename": str(path)} if target == "file:pdb" else {}
    with pytest.raises(NotImplementedMethodError):
        convert(runtime[SIM], target, structure_indices=models, **kwargs)
    assert not path.exists()


def test_public_pdb_export_requires_a_destination(runtime):
    with pytest.raises(NotCompatibleConversionError, match="output_filename"):
        msm.convert(runtime[SIM], to_form="file:pdb")


def test_pdb_requires_a_destination_and_preserves_it_on_empty_selection(
    runtime, convert, tmp_path
):
    with pytest.raises(ArgumentError, match="destination PDB path"):
        convert(runtime[SIM], "file:pdb", output_filename=None)
    path = tmp_path / "existing.pdb"
    path.write_text("END\n")
    with pytest.raises(NotCompatibleConversionError, match="at least one atom"):
        convert(runtime[SIM], "file:pdb", [], output_filename=str(path))
    assert path.read_text() == "END\n"


def test_mismatched_inventory_cannot_relabel_particles(runtime, convert, monkeypatch):
    from openmm import app

    sim = runtime[SIM]
    with monkeypatch.context() as patch:
        patch.setattr(sim, "topology", app.Topology())
        for target in ("molsysmt.MolSys", "openmm.Modeller"):
            with pytest.raises(StructuralInconsistencyError, match="particle counts"):
                convert(sim, target)


def test_snapshot_journal_keeps_capture_scope_and_ownership(
    runtime, tmp_path, monkeypatch
):
    recorda = pytest.importorskip("recorda")
    if not hasattr(recorda, "call"):
        pytest.skip("The Recorda development API is required.")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    positions = runtime[CTX].getState(getPositions=True)
    for source, velocities in [
        (positions, False),
        (runtime[SIM], True),
        (runtime[CTX], True),
    ]:
        series, view = msm.convert(
            source, to_form="molsysmt.Structures", selection=[3, 1], return_recorda=True
        )
        assert (series.velocities is not None) == velocities
        assert recorda.inspect_operation(view.journal_path, view.operation_id) == view
        (leg,) = view.operations[0]["outputs"]["conversion_path"]
        assert leg["adapter_indices"]["atom_indices"] == [3, 1]
        assert leg["openmm_snapshot"] == {
            "step": 299,
            "positions_captured": True,
            "velocities_captured": velocities,
            "coordinates_delivered": True,
            "velocities_delivered": velocities,
            "box_delivered": True,
        }
    model, view = msm.convert(
        runtime[SIM],
        to_form="molsysmt.MolSys",
        selection=[3, 1, 3],
        return_recorda=True,
    )
    assert recorda.inspect_operation(view.journal_path, view.operation_id) == view
    (leg,) = view.operations[0]["outputs"]["conversion_path"]
    assert leg["adapter_indices"]["atom_indices"] == [3, 1, 3]
    assert leg["openmm_inventory"] == {
        "source_atom_indices": [1, 3],
        "n_atoms": 2,
        "order": "unique_in_topology_order",
    }
    check_quantity(model.structures.coordinates, XYZ[None, [1, 3]], "nm")
    assert leg["openmm_snapshot"]["step"] == 299
    for target, options, ownership in [
        (SIM, {"copy_if_all": False}, "same_object"),
        (CTX, {}, "borrowed"),
    ]:
        result, view = msm.convert(
            runtime[SIM], to_form=target, return_recorda=True, **options
        )
        assert result is runtime[target]
        (leg,) = view.operations[0]["outputs"]["conversion_path"]
        assert leg["openmm_access"]["ownership"] == ownership


def test_native_pdbfixer_pairs_selected_cell_with_verified_chemistry(
    runtime, tmp_path, monkeypatch
):
    pytest.importorskip("pdbfixer")
    recorda = pytest.importorskip("recorda")
    from openmm import app, unit

    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    sim = runtime[SIM]
    for atom, charge in zip(sim.topology.atoms(), (0, 0, -1, None), strict=True):
        atom.formalCharge = charge
    source = msm.convert(sim, to_form="molsysmt.MolSys", structure_indices=[0, 0])
    msm.set(source, structure_indices=[0], box=puw.quantity(ORIGINAL[None], "nm"))
    msm.set(
        source, structure_indices=[0], coordinates=puw.quantity(XYZ[None] + 1, "nm")
    )

    fixer, view = msm.convert(
        source,
        to_form="pdbfixer.PDBFixer",
        selection=[3, 1, 2],
        structure_indices=[1, 0],
        return_recorda=True,
    )
    np.testing.assert_array_equal(
        fixer.topology.getPeriodicBoxVectors().value_in_unit(unit.nanometer), CELL
    )
    np.testing.assert_array_equal(
        fixer.positions.value_in_unit(unit.nanometer), XYZ[1:]
    )
    assert [atom.formalCharge for atom in fixer.topology.atoms()] == [0, -1, None]
    assert {
        (bond.atom1.index, bond.atom2.index, bond.type, bond.order)
        for bond in fixer.topology.bonds()
    } == {(0, 1, app.Single, 1), (1, 2, app.Single, 1)}
    assert recorda.inspect_operation(view.journal_path, view.operation_id) == view
    (leg,) = view.operations[0]["outputs"]["conversion_path"]
    assert leg["companion_box"] == {
        "source_form": "molsysmt.MolSys",
        "structure_index": 1,
    }
    assert leg["pdbfixer_pose"]["chemical_state_index"] == 0
    assert leg["pdbfixer_pose"]["n_restored_formal_charges"] == 2
    assert leg["pdbfixer_pose"]["n_annotated_bonds"] == 2
    check_quantity(source.structures.box, np.stack([ORIGINAL, CELL]), "nm")


@pytest.mark.parametrize("source", [SIM, CTX])
def test_live_query_reads_one_state_before_grouping(runtime, monkeypatch, source):
    ctx = runtime[CTX]
    read = ctx.getState
    calls = []

    def capture(**kwargs):
        calls.append(kwargs)
        return read(**kwargs)

    monkeypatch.setattr(ctx, "getState", capture)
    item = runtime[source]
    result = msm.get(
        item,
        selection=[3, 0, 3],
        structure_indices=[0, 0],
        coordinates=True,
        velocities=True,
        time=True,
        box=True,
        box_volume=True,
        structure_index=True,
        output_type="dictionary",
    )
    assert calls == [dict(getPositions=True, getVelocities=True)]
    assert result["structure_index"] == [0, 0]
    for key, values, units in (
        ("coordinates", XYZ, "nm"),
        ("velocities", VELOCITIES, "nm/ps"),
    ):
        check_quantity(
            result[key], np.repeat(values[None, [3, 0, 3]], 2, axis=0), units
        )
    check_quantity(result["box"], np.repeat(CELL[None], 2, axis=0), "nm")
    check_quantity(result["time"], [3.75, 3.75], "ps")
    np.testing.assert_allclose(
        puw.get_value(result["box_volume"], to_unit="nm**3"), [120.0, 120.0]
    )

    calls.clear()
    time, lengths = msm.get(item, time=True, box_lengths=True)
    assert calls == [dict(getPositions=False, getVelocities=False)]
    check_quantity(time, [3.75], "ps")
    # The public PBC length operation rounds to six decimal places.
    check_quantity(lengths, np.linalg.norm(CELL, axis=1)[None].round(6), "nm")

    calls.clear()
    ctx.setTime(9.0)
    with puw.context(standard_units=["pm", "fs"]):
        positions, time = msm.get(item, coordinates=True, time=True)
        np.testing.assert_allclose(puw.get_value(positions), XYZ[None] * 1000)
        np.testing.assert_allclose(puw.get_value(time), [9000])
    assert calls == [dict(getPositions=True, getVelocities=False)]


@pytest.mark.parametrize("source", SOURCES)
def test_source_positions_and_available_attributes(runtime, source):
    item = runtime[source]
    present = msm.get_attributes(item)
    supported = msm.form.get_attributes(source, output_type="list")
    assert set(present) <= set(supported)
    assert "structure_id" in supported and "structure_id" not in present
    assert "structure_index" in present
    assert msm.get(item, structure_index=True, structure_id=True) == [[0], None]
    assert msm.get(item, structure_indices=[], structure_index=True) == []
    assert msm.get(item, structure_indices=[0, 0], structure_index=True) == [0, 0]
    with pytest.raises(ArgumentError):
        msm.get(item, structure_indices=[1], structure_index=True)
    # The fixture uses Verlet. The catalog represents Langevin by name.
    assert not {"temperature", "integrator", "friction"}.intersection(present)
    for field in ("temperature", "integrator", "friction"):
        assert not msm.has_attribute(item, field)
        assert msm.has_attribute(item, field, include_none=True) == (field in supported)


def test_optional_state_fields_are_independent(runtime):
    state = runtime[CTX].getState(getVelocities=True)
    present = msm.get_attributes(state)
    assert "coordinates" not in present and "velocities" in present
    assert "coordinates" in msm.get_attributes(state, include_none=True)
    coords, velocities, time = msm.get(
        state, coordinates=True, velocities=True, time=True
    )
    assert coords is None
    check_quantity(velocities, VELOCITIES[None], "nm/ps")
    check_quantity(time, [3.75], "ps")
    only_metadata = runtime[CTX].getState()
    assert not {"coordinates", "velocities", "n_atoms", "atom_index"}.intersection(
        msm.get_attributes(only_metadata)
    )
    index, vectors = msm.get(only_metadata, structure_index=True, box=True)
    assert index == [0]
    check_quantity(vectors, CELL[None], "nm")


@pytest.mark.parametrize("source", [SIM, "openmm.Modeller", "pdbfixer.PDBFixer"])
def test_topology_queries_borrow_the_inventory(runtime, source, monkeypatch):
    import inspect
    from unittest.mock import Mock

    from openmm import app

    if source.startswith("pdbfixer"):
        pytest.importorskip("pdbfixer")
    item = runtime[SIM] if source == SIM else msm.convert(runtime[SIM], to_form=source)
    inventory = item.topology
    owner = _dict_modules[source].get_topological_attributes
    target = _dict_modules["openmm.Topology"].get_topological_attributes
    expected = [
        n
        for n in target.__all__
        if source != "pdbfixer.PDBFixer" or not n.startswith("get_total_")
    ]
    assert owner.__all__ == expected
    for name in expected:
        getter = getattr(owner, name)
        assert getter.__module__ == owner.__name__
        signature = inspect.signature(getter)
        assert signature == inspect.signature(getattr(target, name))
        options = {"indices": [2, 0, 2]} if "indices" in signature.parameters else {}
        with monkeypatch.context() as patch:
            observe = Mock()
            patch.setattr(target, name, observe)
            result = getter(item, **options, skip_digestion=True)
            observe.assert_called_once_with(inventory, **options, skip_digestion=True)
            assert result is observe.return_value

    def unexpected_copy(*args, **kwargs):
        pytest.fail("A read-only topology getter constructed another Topology")

    monkeypatch.setattr(app.Topology, "__init__", unexpected_copy)
    assert msm.get(item, n_atoms=True) == 4
    assert msm.get(item, element="atom", selection=[3, 0, 3], atom_id=True) == [
        "14",
        "11",
        "14",
    ]
    assert msm.get(
        item, element="bond", selection=[2, 0, 2], bonded_atom_pairs=True
    ) == [[2, 3], [0, 1], [2, 3]]
    assert msm.get(item, element="bond", selection=[2, 1], bond_order=True) == [1, 1]
    assert owner.get_n_bonds_from_bond(item, indices=[1, 0]) == 2
    assert item.topology is inventory
    assert [a.id for a in inventory.atoms()] == ["11", "12", "13", "14"]


@pytest.mark.parametrize("source", ["openmm.Modeller", "pdbfixer.PDBFixer"])
def test_pose_system_query_matches_selected_axes(runtime, source):
    if source.startswith("pdbfixer"):
        pytest.importorskip("pdbfixer")
    pose = msm.convert(runtime[SIM], to_form=source)
    pose.topology.setPeriodicBoxVectors(None)
    fields = msm.get_attributes(pose)
    assert "coordinates" in fields
    assert not {"structure_id", "time", "box", "box_angles", "box_volume"}.intersection(
        fields
    )
    assert msm.has_attribute(pose, "box", include_none=True)
    for positions in ([0, 0], [], [0]):
        indices, size, xyz = msm.get(
            pose,
            structure_indices=positions,
            structure_index=True,
            n_structures=True,
            coordinates=True,
        )
        assert indices == positions
        assert size == len(positions)
        check_quantity(xyz, XYZ[None][positions], "nm")


def test_runtime_charges_follow_live_topology(runtime):
    simulation = runtime[SIM]
    assert not msm.has_attribute(simulation, "formal_charge")
    assert msm.has_attribute(simulation, "formal_charge", include_none=True)
    atoms = list(simulation.topology.atoms())
    atoms[0].formalCharge = 0
    atoms[1].formalCharge = -1
    assert msm.has_attribute(simulation, "formal_charge")
    assert msm.get(simulation, formal_charge=True) == [0, -1, None, None]
    charge, xyz = msm.get(
        simulation,
        element="atom",
        selection=[2, 1, 0, 1],
        formal_charge=True,
        coordinates=True,
    )
    assert charge == [None, -1, 0, -1]
    check_quantity(xyz, XYZ[[2, 1, 0, 1]][None], "nm")
    assert (
        msm.get(simulation, element="bond", selection=[2, 1, 2], bond_is_aromatic=True)
        == [False] * 3
    )


@pytest.mark.parametrize("source", [SIM, CTX])
def test_live_query_keeps_inventory_and_vectors_on_one_capture(
    runtime, monkeypatch, source
):
    from openmm import unit

    ctx = runtime[CTX]
    read = ctx.getState
    calls = []

    def advance_after_read(**kwargs):
        state = read(**kwargs)
        calls.append(kwargs)
        ctx.setTime(12.25)
        ctx.setPositions((XYZ + 2) * unit.nanometer)
        ctx.setVelocities((VELOCITIES - 1) * unit.nanometer / unit.picosecond)
        return state

    monkeypatch.setattr(ctx, "getState", advance_after_read)
    fields = {"atom_id": True} if source == SIM else {}
    result = msm.get(
        runtime[source],
        selection=[3, 0, 3],
        structure_indices=[0, 0],
        atom_index=True,
        coordinates=True,
        n_atoms=True,
        time=True,
        velocities=True,
        box=True,
        output_type="dictionary",
        **fields,
    )
    assert calls == [dict(getPositions=True, getVelocities=True)]
    assert list(result) == [
        "atom_index",
        "coordinates",
        "n_atoms",
        "time",
        "velocities",
        "box",
        *fields,
    ]
    assert result["atom_index"] == [3, 0, 3]
    assert result["n_atoms"] == 3
    if source == SIM:
        assert result["atom_id"] == ["14", "11", "14"]
    check_quantity(
        result["coordinates"], np.repeat(XYZ[None, [3, 0, 3]], 2, axis=0), "nm"
    )
    check_quantity(
        result["velocities"], np.repeat(VELOCITIES[None, [3, 0, 3]], 2, axis=0), "nm/ps"
    )
    check_quantity(result["time"], [3.75, 3.75], "ps")
    check_quantity(result["box"], np.repeat(CELL[None], 2, axis=0), "nm")

    time, count, positions = msm.get(
        runtime[source], time=True, n_atoms=True, coordinates=True
    )
    assert count == 4
    check_quantity(time, [12.25], "ps")
    check_quantity(positions, (XYZ + 2)[None], "nm")
    assert calls[1:] == [dict(getPositions=True, getVelocities=False)]


@pytest.mark.parametrize("source", [SIM, CTX])
def test_live_inventory_does_not_need_vector_buffers(runtime, monkeypatch, source):
    ctx = runtime[CTX]
    read = ctx.getState
    calls = []

    def capture(**kwargs):
        calls.append(kwargs)
        return read(**kwargs)

    monkeypatch.setattr(ctx, "getState", capture)
    indices, count, time, lengths = msm.get(
        runtime[source],
        element="atom",
        selection=[2, 0, 2],
        mask=[0, 2],
        atom_index=True,
        n_atoms=True,
        time=True,
        box_lengths=True,
    )
    assert indices == [0, 2] and count == 2
    check_quantity(time, [3.75], "ps")
    check_quantity(lengths, np.linalg.norm(CELL, axis=1)[None].round(6), "nm")
    assert calls == [dict(getPositions=False, getVelocities=False)]
    assert msm.get(runtime[source], selection=[], n_atoms=True) == 0
    assert len(calls) == 1


@pytest.mark.parametrize("source", SOURCES)
def test_selected_particle_count_uses_positions_including_repetitions(runtime, source):
    assert msm.get(runtime[source], selection=[2, 1, 2], n_atoms=True) == 3
    with pytest.raises(ArgumentError):
        msm.get(runtime[source], selection=[4], n_atoms=True)
    assert msm.get(runtime[CTX].getState(), element="atom", n_atoms=True) is None


@pytest.mark.parametrize(
    "selection,mask,expected,spatial",
    [
        ('atom_name=="C1"', None, ["12"], False),
        ("all bonded to atom_index==0", None, ["12"], False),
        ([1, 0, 2], 'atom_name=="C1"', ["12"], False),
        ("all within 0.2 nm of atom_index==0", None, ["11"], True),
        ([0, 1], "all within 0.2 nm of atom_index==0", ["11"], True),
    ],
)
def test_simulation_selection_uses_captured_positions(
    runtime, monkeypatch, selection, mask, expected, spatial
):
    from openmm import unit

    ctx = runtime[CTX]
    read = ctx.getState
    calls = []

    def capture(**kwargs):
        state = read(**kwargs)
        calls.append(kwargs)
        ctx.setPositions(np.zeros_like(XYZ) * unit.nanometer)
        ctx.setTime(10)
        return state

    monkeypatch.setattr(ctx, "getState", capture)
    ids, time = msm.get(
        runtime[SIM],
        element="atom",
        selection=selection,
        mask=mask,
        atom_id=True,
        time=True,
    )
    assert ids == expected
    check_quantity(time, [3.75], "ps")
    assert calls == [dict(getPositions=spatial, getVelocities=False)]


def test_simulation_rejects_mismatched_labels_before_capture(runtime, monkeypatch):
    from openmm import app

    def unexpected(**kwargs):
        pytest.fail("Read positions before checking the particle axis.")

    with monkeypatch.context() as patch:
        patch.setattr(runtime[SIM], "topology", app.Topology())
        patch.setattr(runtime[CTX], "getState", unexpected)
        with pytest.raises(StructuralInconsistencyError, match="particle counts"):
            msm.get(runtime[SIM], element="atom", atom_id=True, coordinates=True)


def test_simulation_selection_uses_context_cell_instead_of_topology_box(
    runtime, monkeypatch
):
    from openmm import unit

    ctx = runtime[CTX]
    # Particle 1 is near the original 3 nm boundary, particle 2 near the live 4 nm one.
    xyz = np.array([[0, 0, 0], [2.91, 0, 0], [3.91, 0, 0], [1.3, 0, 0]])
    ctx.setPositions(xyz * unit.nanometer)
    read = ctx.getState
    calls = []

    def capture(**kwargs):
        state = read(**kwargs)
        calls.append(kwargs)
        ctx.setPeriodicBoxVectors(*(ORIGINAL * unit.nanometer))
        return state

    monkeypatch.setattr(ctx, "getState", capture)
    labels, cell, coordinates = msm.get(
        runtime[SIM],
        selection="all within 0.2 nm with pbc of atom_index==0",
        atom_id=True,
        box=True,
        coordinates=True,
    )
    assert calls == [dict(getPositions=True, getVelocities=False)]
    assert labels == ["11", "13"]
    check_quantity(cell, CELL[None], "nm")
    check_quantity(coordinates, xyz[None, [0, 2]], "nm")


@pytest.mark.parametrize("source", [SIM, CTX])
def test_live_iterator_freezes_one_snapshot_and_keeps_both_axes(
    runtime, source, monkeypatch
):
    from openmm import unit

    ctx = runtime[CTX]
    original = ctx.getState
    calls = []

    def observe(*args, **kwargs):
        calls.append(kwargs)
        return original(*args, **kwargs)

    monkeypatch.setattr(ctx, "getState", observe)
    atoms = [3, 0, 3, 1]
    iterator = msm.Iterator(
        runtime[source],
        selection=atoms,
        structure_indices=[0] * 6,
        start=1,
        stop=6,
        step=2,
        chunk=2,
        coordinates=True,
        velocities=True,
        atom_index=True,
        structure_index=True,
        time=True,
        box=True,
        box_volume=True,
        box_shape=True,
        output_type="dictionary",
    )
    assert len(calls) == 1
    assert calls[0]["getPositions"] and calls[0]["getVelocities"]
    ctx.setPositions((XYZ + 1) * unit.nanometer)
    ctx.setVelocities((VELOCITIES + 2) * unit.nanometer / unit.picosecond)
    ctx.setTime(7 * unit.picosecond)
    ctx.setPeriodicBoxVectors(*(2 * CELL * unit.nanometer))
    blocks = list(iterator)
    assert len(calls) == 1
    assert len(blocks) == 2
    for block, n in zip(blocks, [2, 1], strict=True):
        assert block["atom_index"] == atoms
        assert block["structure_index"] == [0] * n
        assert block["box_shape"] == "triclinic"
        check_quantity(block["time"], [3.75] * n, "ps")
        check_quantity(block["coordinates"], [XYZ[atoms]] * n, "nm")
        check_quantity(block["velocities"], [VELOCITIES[atoms]] * n, "nm/ps")
        check_quantity(block["box"], [CELL] * n, "nm")
        np.testing.assert_allclose(
            puw.get_value(block["box_volume"], to_unit="nm**3"), [120] * n, rtol=1e-14
        )
    check_quantity(
        next(msm.Iterator(runtime[source], coordinates=True)), (XYZ + 1)[None], "nm"
    )
    assert len(calls) == 2
    assert calls[-1]["getPositions"] and not calls[-1].get("getVelocities", False)


@pytest.mark.parametrize("source", [SIM, CTX])
def test_direct_snapshot_cursor_retains_context_manager_support(runtime, source):
    cursor = _dict_modules[source].StructuresIterator
    options = {"interval": 2} if source == SIM else {"step": 2}
    with cursor(
        runtime[source],
        atom_indices=[2, 0, 2],
        structure_indices=[0, 0, 0],
        chunk=2,
        coordinates=True,
        **options,
    ) as snapshots:
        check_quantity(next(snapshots), [XYZ[[2, 0, 2]]] * 2, "nm")
        with pytest.raises(StopIteration):
            next(snapshots)
    check_quantity(msm.get(runtime[source], time=True), [3.75], "ps")


@pytest.mark.parametrize("source", [SIM, CTX])
def test_live_structure_iteration_empty_and_invalid(runtime, source):
    assert list(msm.Iterator(runtime[source], structure_indices=[], time=True)) == []
    with pytest.raises(ArgumentError):
        msm.Iterator(runtime[source], structure_indices=[1], time=True)
    assert list(
        msm.Iterator(runtime[source], selection=[3, 0, 3], chunk=2, atom_index=True)
    ) == [[3, 0], [3]]


def test_simulation_inventory_iterator_uses_declared_order_without_reading_state(
    runtime, monkeypatch
):
    def unexpected(*args, **kwargs):
        pytest.fail("An inventory-only iterator requested the live state")

    monkeypatch.setattr(runtime[CTX], "getState", unexpected)
    iterator = msm.Iterator(
        runtime[SIM],
        element="atom",
        selection=[1, 3, 0, 3],
        start=1,
        chunk=2,
        atom_index=True,
        atom_name=True,
        atom_id=True,
        output_type="dictionary",
    )
    assert list(iterator) == [
        {"atom_index": [3, 0], "atom_name": ["S3", "N0"], "atom_id": ["14", "11"]},
        {"atom_index": [3], "atom_name": ["S3"], "atom_id": ["14"]},
    ]
    assert list(msm.Iterator(runtime[SIM], element="group", group_name=True)) == [
        ["LIG"]
    ]
    with pytest.raises(msm.NotWithThisFormError):
        msm.Iterator(runtime[SIM], atom_name=True, coordinates=True)


@pytest.mark.parametrize("source", [SIM, CTX])
def test_live_coordinate_assignment_is_aligned_and_does_not_broadcast(runtime, source):
    item = runtime[source]
    ctx = runtime[CTX]
    edited = XYZ.copy()
    edited[[3, 0]] += 0.125
    msm.set(
        item,
        selection=[3, 0],
        structure_indices=[0],
        coordinates=puw.quantity(10 * edited[None, [3, 0]], "angstrom"),
    )
    check_quantity(msm.get(ctx, coordinates=True), edited[None], "nm")
    check_quantity(msm.get(item, velocities=True), VELOCITIES[None], "nm/ps")
    check_quantity(msm.get(item, box=True), CELL[None], "nm")
    check_quantity(msm.get(item, time=True), [3.75], "ps")
    for selection, value in [([1, 2], XYZ[None, :1]), ([0, 0], XYZ[None, :2])]:
        with pytest.raises(ArgumentError):
            msm.set(item, selection=selection, coordinates=puw.quantity(value, "nm"))
    with pytest.raises(NotImplementedMethodError):
        msm.set(
            item, structure_indices=[0, 0], coordinates=puw.quantity(XYZ[None], "nm")
        )
    check_quantity(msm.get(item, coordinates=True), edited[None], "nm")
    msm.set(item, element="system", coordinates=puw.quantity(XYZ[None], "nm"))
    check_quantity(msm.get(ctx, coordinates=True), XYZ[None], "nm")


def test_live_simulation_requires_one_atom_per_particle_before_access(runtime):
    from openmm import app

    sim = runtime[SIM]
    top = sim.topology
    sim.topology = app.Topology()
    try:
        with pytest.raises(StructuralInconsistencyError):
            msm.set(sim, coordinates=puw.quantity(XYZ[None], "nm"))
        for field in ("coordinates", "velocities"):
            with pytest.raises(StructuralInconsistencyError):
                msm.get(sim, **{field: True})
            with pytest.raises(StructuralInconsistencyError):
                msm.Iterator(sim, **{field: True})
        with pytest.raises(StructuralInconsistencyError):
            msm.convert(sim, to_form="molsysmt.Structures")
        check_quantity(msm.get(runtime[CTX], coordinates=True), XYZ[None], "nm")
    finally:
        sim.topology = top
