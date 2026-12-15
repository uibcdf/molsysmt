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
