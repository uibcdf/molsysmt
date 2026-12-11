"""Receive OpenMM-to-PDBFixer conversions against the original resident pose."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import ArgumentError, NotImplementedMethodError
from molsysmt.form import _dict_modules, load_converter

TARGET = "pdbfixer.PDBFixer"
EDGES = {("openmm.Modeller", TARGET), ("openmm.Topology", TARGET)}


@pytest.fixture
def pose():
    pytest.importorskip("pdbfixer")
    from openmm import app, unit

    topology = app.Topology()
    chain = topology.addChain("chain-A")
    group = topology.addResidue("ALA", chain, "007", insertionCode="X")
    n = topology.addAtom("N", app.element.nitrogen, group, "site-91", formalCharge=1)
    topology.addAtom("CA", app.element.carbon, group, "108", formalCharge=0)
    o = topology.addAtom("O", app.element.oxygen, group, "site-91", formalCharge=-1)
    ligand = topology.addResidue("LIG", topology.addChain("chain-B"), "42")
    c = topology.addAtom("C", app.element.carbon, ligand, "32")
    topology.addBond(n, o, app.Double, 2)
    topology.addBond(o, c, app.Aromatic)
    topology.addResidue("GLY", topology.addChain("empty-group"), "001")
    topology.addChain("empty-chain")
    box = np.array([[2.3456789, 0, 0], [0.23456789, 2.1, 0], [-0.1, 0.2, 2.2]])
    topology.setPeriodicBoxVectors(box * unit.nanometer)
    xyz = np.arange(12, dtype=float).reshape(4, 3) / 7 + 0.123456789
    return topology, xyz * unit.nanometer


@pytest.fixture(params=["public", "direct"])
def convert(request):
    def run(source, selection="all", **kwargs):
        if request.param == "public":
            return msm.convert(source, to_form=TARGET, selection=selection, **kwargs)
        module = _dict_modules[msm.get_form(source)]
        adapter = load_converter(module, module._convert_to[TARGET])
        return adapter(source, atom_indices=selection, **kwargs)

    return run


def identity(atom):
    group = atom.residue
    return (
        atom.id,
        atom.name,
        atom.element,
        atom.formalCharge,
        group.id,
        group.name,
        group.insertionCode,
        group.chain.id,
    )


@pytest.mark.parametrize("source_form,target", sorted(EDGES))
@pytest.mark.parametrize(
    "selection,retained", [("all", [0, 1, 2, 3]), ([3, 0, 2, 3], [0, 2, 3]), ([], [])]
)
def test_resident_import_retains_only_declared_atoms_bonds_and_exact_geometry(
    pose, convert, source_form, target, selection, retained
):
    from openmm import app, unit

    topology, positions = pose
    xyz = positions.value_in_unit(unit.nanometer).copy()
    box = topology.getPeriodicBoxVectors().value_in_unit(unit.nanometer).copy()
    if source_form == "openmm.Topology":
        source, kwargs = topology, {"coordinates": positions}
    else:
        source, kwargs = app.Modeller(topology, positions), {"structure_indices": [0]}
    with msm.pyunitwizard.context(standard_units=["pm", "fs"]):
        fixer = convert(source, selection, **kwargs)
    assert msm.get_form(fixer) == target
    assert fixer.topology is not topology
    source_atoms = list(topology.atoms())
    atoms = list(fixer.topology.atoms())
    assert [identity(a) for a in atoms] == [identity(source_atoms[i]) for i in retained]
    assert [a.index for a in atoms] == list(range(len(retained)))
    source_groups = {source_atoms[i].residue for i in retained}
    source_chains = {group.chain for group in source_groups}
    assert [chain.id for chain in fixer.topology.chains()] == [
        c.id for c in topology.chains() if selection == "all" or c in source_chains
    ]
    assert [group.id for group in fixer.topology.residues()] == [
        g.id for g in topology.residues() if selection == "all" or g in source_groups
    ]
    mapping = {i: j for j, i in enumerate(retained)}
    assert [
        (b[0].index, b[1].index, b.type, b.order) for b in fixer.topology.bonds()
    ] == [
        (mapping[b[0].index], mapping[b[1].index], b.type, b.order)
        for b in topology.bonds()
        if b[0].index in mapping and b[1].index in mapping
    ]
    np.testing.assert_array_equal(
        fixer.positions.value_in_unit(unit.nanometer), xyz[retained]
    )
    np.testing.assert_array_equal(
        fixer.topology.getPeriodicBoxVectors().value_in_unit(unit.nanometer), box
    )
    assert (
        fixer.source is None and fixer.sequences == [] and fixer.modifiedResidues == []
    )
    if retained:
        atoms[0].id = "changed"
        fixer.positions[0] = np.zeros(3) * unit.nanometer
        assert source_atoms[retained[0]].id == "site-91"
        np.testing.assert_array_equal(positions.value_in_unit(unit.nanometer), xyz)


def test_preselected_coordinates_use_retained_atom_order(pose, convert):
    from openmm import unit

    topology, positions = pose
    xyz = positions.value_in_unit(unit.angstrom)[[0, 3]]
    result = convert(topology, [3, 0, 3], coordinates=xyz * unit.angstrom)
    np.testing.assert_allclose(
        result.positions.value_in_unit(unit.angstrom), xyz, rtol=1e-15, atol=0
    )
    assert [a.id for a in result.topology.atoms()] == ["site-91", "32"]


@pytest.mark.parametrize(
    "selection", [[2, 0], [2, 0, 2], [2, 0, 2, 0], [3, 2, 1, 0], []]
)
def test_composed_coordinate_source_follows_topology_selection(pose, selection):
    from openmm import unit

    from molsysmt.native import Structures

    topology, positions = pose
    xyz = positions.value_in_unit(unit.nanometer)
    structures = Structures()
    structures.append(
        coordinates=msm.pyunitwizard.quantity(np.stack([xyz + 10, xyz]), "nm")
    )
    result = msm.convert(
        [topology, structures],
        to_form=TARGET,
        selection=selection,
        structure_indices=[1],
    )
    retained = sorted(set(selection))
    atoms = list(topology.atoms())
    assert [identity(a) for a in result.topology.atoms()] == [
        identity(atoms[i]) for i in retained
    ]
    np.testing.assert_array_equal(
        result.positions.value_in_unit(unit.nanometer), xyz[retained]
    )


@pytest.mark.parametrize("topology_has_cell", [False, True])
@pytest.mark.parametrize("models,first", [("all", 0), ([1], 1), ([1, 0], 1)])
def test_composed_box_tracks_imported_pose(pose, topology_has_cell, models, first):
    from openmm import unit

    from molsysmt.native import Structures

    topology, positions = pose
    if not topology_has_cell:
        topology.setPeriodicBoxVectors(None)
    original = topology.getPeriodicBoxVectors()
    xyz = positions.value_in_unit(unit.nanometer)
    cells = np.array(
        [np.diag([3.0, 4.0, 5.0]), [[5.0, 0.0, 0.0], [0.1, 4.0, 0.0], [0.0, 0.2, 3.0]]]
    )
    structures = Structures(
        coordinates=msm.pyunitwizard.quantity(np.stack([xyz, xyz + 1]), "nm"),
        box=msm.pyunitwizard.quantity(cells, "nm"),
    )
    with msm.pyunitwizard.context(standard_units=["pm", "fs"]):
        result = msm.convert(
            [topology, structures],
            to_form=TARGET,
            selection=[3, 2, 0, 3],
            structure_indices=models,
        )
    assert result.topology is not topology
    atoms = list(topology.atoms())
    assert [identity(a) for a in result.topology.atoms()] == [
        identity(atoms[i]) for i in [0, 2, 3]
    ]
    np.testing.assert_allclose(
        result.positions.value_in_unit(unit.nanometer),
        (xyz + first)[[0, 2, 3]],
        rtol=0,
        atol=1e-14,
    )
    np.testing.assert_allclose(
        result.topology.getPeriodicBoxVectors().value_in_unit(unit.nanometer),
        cells[first],
        rtol=0,
        atol=1e-14,
    )
    if topology_has_cell:
        np.testing.assert_array_equal(
            topology.getPeriodicBoxVectors().value_in_unit(unit.nanometer),
            original.value_in_unit(unit.nanometer),
        )
    else:
        assert topology.getPeriodicBoxVectors() is None


def test_topology_multiple_poses_uses_first_and_emits_count(pose, convert):
    import smonitor
    from openmm import unit
    from smonitor.handlers import MemoryHandler

    topology, positions = pose
    xyz = positions.value_in_unit(unit.nanometer)
    manager = smonitor.get_manager()
    handler = MemoryHandler()
    manager.add_handler(handler)
    try:
        result = convert(
            topology, coordinates=np.stack([xyz, xyz + 10]) * unit.nanometer
        )
    finally:
        manager.remove_handler(handler)
    events = [
        event for event in handler.events if event.get("code") == "MSM-WARN-STRUCT-002"
    ]
    assert [e["extra"]["count"] for e in events] == [2]
    np.testing.assert_array_equal(result.positions.value_in_unit(unit.nanometer), xyz)


@pytest.mark.parametrize(
    "coordinates",
    [None, np.zeros((0, 4, 3)), np.zeros((3, 3)), np.full((4, 3), np.nan)],
)
def test_invalid_coordinate_inputs_are_rejected(pose, convert, coordinates):
    from openmm import unit

    topology, _ = pose
    payload = None if coordinates is None else coordinates * unit.nanometer
    with pytest.raises(ArgumentError):
        convert(topology, [2, 0], coordinates=payload)


@pytest.mark.parametrize(
    "indices,error",
    [
        ([], NotImplementedMethodError),
        ([0, 0], NotImplementedMethodError),
        ([1], ArgumentError),
        ([-1], ArgumentError),
        (None, NotImplementedMethodError),
    ],
)
def test_modeller_requires_its_one_pose(pose, convert, indices, error):
    from openmm import app

    with pytest.raises(error):
        convert(app.Modeller(*pose), structure_indices=indices)


def test_invalid_modeller_position_count_cannot_look_like_a_selected_pose(
    pose, convert
):
    from openmm import app

    topology, positions = pose
    with pytest.raises(ArgumentError, match="number of Modeller positions"):
        convert(app.Modeller(topology, positions[:2]), [0, 2])


def test_initialized_repair_templates_operate_on_imported_inventory(pose, convert):
    from openmm import app

    topology, positions = pose
    fixer = convert(app.Modeller(topology, positions), [0, 1, 2])
    fixer.findMissingResidues()
    fixer.findMissingAtoms()
    group = next(fixer.topology.residues())
    assert fixer.missingResidues == {}
    assert {a.name for a in fixer.missingAtoms[group]} == {"C", "CB"}
    assert fixer.missingTerminals == {group: ["OXT"]}


@pytest.mark.parametrize("source_form", ["openmm.Topology", "openmm.Modeller"])
@pytest.mark.parametrize("invalid", [None, [1, False], [4], [-1]])
def test_explicit_atom_indices_are_valid_source_positions(pose, source_form, invalid):
    from openmm import app

    topology, positions = pose
    source, kwargs = (
        (topology, {"coordinates": positions})
        if source_form == "openmm.Topology"
        else (app.Modeller(*pose), {})
    )
    module = _dict_modules[source_form]
    adapter = load_converter(module, module._convert_to[TARGET])
    with pytest.raises(ArgumentError):
        adapter(source, atom_indices=invalid, **kwargs)
    with pytest.raises(ArgumentError):
        msm.convert(source, to_form=TARGET, atom_indices=invalid, **kwargs)


def test_empty_source_inventory_keeps_declared_parents(convert):
    pytest.importorskip("pdbfixer")
    from openmm import app, unit

    topology = app.Topology()
    topology.addResidue("GLY", topology.addChain("unobserved"), "002")
    empty = app.Modeller(topology, [] * unit.nanometer)
    fixer = convert(empty)
    assert [c.id for c in fixer.topology.chains()] == ["unobserved"]
    assert [r.id for r in fixer.topology.residues()] == ["002"]
    assert list(fixer.topology.atoms()) == []
    assert fixer.topology.getPeriodicBoxVectors() is None
    assert fixer.positions.value_in_unit(unit.nanometer).shape == (0, 3)
