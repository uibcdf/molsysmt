"""Check registered PDBFile exports against the loaded OpenMM hierarchy and models."""

import re
from pathlib import Path

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import ArgumentError, NotImplementedMethodError
from molsysmt.form import _dict_modules, load_converter

SOURCE = "openmm.PDBFile"
INVENTORIES = ("molsysmt.Topology", "mdtraj.Topology", "openmm.Topology")
POSES = ("molsysmt.MolSys", "mdtraj.Trajectory", SOURCE, "openmm.Modeller")
GEOMETRIES = (*POSES, "molsysmt.Structures")
EDGES = {(SOURCE, target) for target in (*INVENTORIES, *GEOMETRIES)}


def test_coordinate_delivery_recipe_compares_both_selected_poses():
    pytest.importorskip("mdtraj")
    pytest.importorskip("pdbfixer")
    from openmm import unit

    page = (
        Path(__file__).resolve().parents[3]
        / "docs/content/user/cookbook/delivering_coordinates.md"
    )
    text = page.read_text()
    blocks = []
    for title in (
        "Selecting atoms from an OpenMM PDB file",
        "Supplying a pose to PDBFixer",
    ):
        section = text.split(f"\n## {title}\n", 1)[1].split("\n## ", 1)[0]
        blocks.extend(re.findall(r"```python\n(.*?)```", section, re.S))
    inventory, first, selected = blocks
    namespace = {}
    exec(compile(inventory, str(page), "exec"), namespace)
    reader = namespace["reader"]
    atoms = list(reader.topology.atoms())
    assert [a.name for a in namespace["inventory"].atoms] == [
        atoms[i].name for i in (0, 2)
    ]
    for block, model in ((first, 0), (selected, 2)):
        exec(compile(block, str(page), "exec"), namespace)
        fixer = namespace["fixer"]
        assert [a.id for a in fixer.topology.atoms()] == [atoms[i].id for i in (1, 3)]
        np.testing.assert_allclose(
            fixer.positions.value_in_unit(unit.nanometer),
            reader.getPositions(asNumpy=True, frame=model).value_in_unit(
                unit.nanometer
            )[[1, 3]],
            rtol=0,
            atol=1e-12,
        )


@pytest.fixture(params=["public", "adapter"])
def convert(request):
    def run(source, target, atoms, **kwargs):
        if target.startswith("mdtraj."):
            pytest.importorskip("mdtraj")
        if request.param == "public":
            result = msm.convert(source, to_form=target, selection=atoms, **kwargs)
        else:
            module = _dict_modules[SOURCE]
            adapter = load_converter(module, module._convert_to[target])
            result = adapter(source, atom_indices=atoms, **kwargs)
        assert msm.get_form(result) == target
        return result

    return run


def _inventory(result, target):
    """Read labels and remapped bond endpoints through the receiving API."""
    topology = result if target in INVENTORIES else result.topology
    if target.startswith("molsysmt."):
        groups = topology.groups
        labels = [
            (
                atom.atom_name,
                groups.group_name.iat[atom.group_index],
                groups.group_id.iat[atom.group_index],
                topology.chains.chain_id.iat[atom.chain_index],
            )
            for atom in topology.atoms.itertuples()
        ]
        bonds = (
            msm.get(result, element="bond", bonded_atom_pairs=True)
            if target == "molsysmt.MolSys"
            else None
        )
        return labels, topology.atoms.atom_id.tolist(), bonds
    if target.startswith("mdtraj."):
        atoms = list(topology.atoms)
        labels = [
            (a.name, a.residue.name, str(a.residue.resSeq), a.residue.chain.chain_id)
            for a in atoms
        ]
        bonds = topology.bonds
        ids = None
    else:
        atoms = list(topology.atoms())
        labels = [
            (a.name, a.residue.name, a.residue.id, a.residue.chain.id) for a in atoms
        ]
        bonds = topology.bonds()
        ids = [a.id for a in atoms]
    return labels, ids, [(a.index, b.index) for a, b in bonds]


@pytest.mark.parametrize("target", [*INVENTORIES, *POSES])
@pytest.mark.parametrize(
    "atoms,kept",
    [("all", [0, 1, 2, 3]), (1, [1]), ([3, 2, 1], [1, 2, 3]), ([], [])],
)
def test_selected_inventory(openmm_pdb_ensemble, convert, target, atoms, kept):
    source = openmm_pdb_ensemble
    original = list(source.topology.atoms())
    expected = [original[i] for i in kept]
    mapping = {old: new for new, old in enumerate(kept)}
    expected_pairs = sorted(
        tuple(sorted((mapping[a.index], mapping[b.index])))
        for a, b in source.topology.bonds()
        if a.index in mapping and b.index in mapping
    )
    result = convert(source, target, atoms)
    labels, ids, pairs = _inventory(result, target)
    assert labels == [
        (a.name, a.residue.name, a.residue.id, a.residue.chain.id) for a in expected
    ]
    if target != "molsysmt.Topology":
        assert sorted(tuple(sorted(pair)) for pair in pairs) == expected_pairs
    if not target.startswith("mdtraj."):
        assert ids == [a.id for a in expected]
    assert source.topology.getNumAtoms() == 4
    assert source.getNumFrames() == 3


def test_native_inventory_alone_requires_unique_indices(openmm_pdb_ensemble, convert):
    with pytest.raises(ArgumentError):
        convert(openmm_pdb_ensemble, "molsysmt.Topology", [2, 1, 2])


def test_recorda_captures_public_adapter_and_empty_model_axis(
    openmm_pdb_ensemble, tmp_path, monkeypatch
):
    pytest.importorskip("mdtraj")
    recorda = pytest.importorskip("recorda")
    if not hasattr(recorda, "call"):
        pytest.skip("The Recorda development API is required.")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    for target, options in (
        ("mdtraj.Topology", {}),
        ("molsysmt.Structures", {"structure_indices": []}),
    ):
        result, view = msm.convert(
            openmm_pdb_ensemble,
            to_form=target,
            selection='group_name == "ALA"',
            return_recorda=True,
            **options,
        )
        assert result.n_atoms == 3
        assert recorda.inspect_operation(view.journal_path, view.operation_id) == view
        (leg,) = view.operations[0]["outputs"]["conversion_path"]
        assert leg["source_form"] == SOURCE and leg["target_form"] == target
        assert leg["adapter"].endswith("to_" + target.replace(".", "_"))
        assert leg["adapter_indices"] == {"atom_indices": [0, 1, 2], **options}


@pytest.mark.parametrize("target", GEOMETRIES)
@pytest.mark.parametrize(
    "models,selected,atoms,periodic",
    [
        ("all", [0, 1, 2], [3, 2, 1, 3], True),
        ([2, 0, 2], [2, 0, 2], [3, 2, 1, 3], True),
        (1, [1], [3, 2, 1, 3], False),
        ([1, 0], [1, 0], [], True),
        ([], [], [3, 2, 1, 3], True),
    ],
)
def test_model_selection_and_cell(
    openmm_pdb_ensemble, convert, target, models, selected, atoms, periodic
):
    from openmm import unit

    source = openmm_pdb_ensemble
    if not periodic:
        source.topology.setPeriodicBoxVectors(None)
    xyz = np.asarray(
        [
            source.getPositions(frame=i, asNumpy=True).value_in_unit(unit.nanometer)
            for i in range(3)
        ]
    )
    kept = atoms if target == "molsysmt.Structures" else sorted(set(atoms))
    expected = xyz[selected][:, kept]
    with puw.context(standard_units=["pm", "fs", "radians"]):
        if not selected and target in (SOURCE, "openmm.Modeller"):
            with pytest.raises(NotImplementedMethodError):
                convert(source, target, atoms, structure_indices=models)
            return
        result = convert(source, target, atoms, structure_indices=models)
    if target.startswith("molsysmt."):
        structures = result if target == "molsysmt.Structures" else result.structures
        assert structures.n_structures == len(selected)
        assert structures.n_atoms == len(kept)
        actual = puw.get_value(structures.coordinates, to_unit="nm")
        box = (
            None
            if structures.box is None
            else puw.get_value(structures.box, to_unit="nm")
        )
    elif target == "mdtraj.Trajectory":
        actual = result.xyz
        expected = expected.astype("float32")
        box = result.unitcell_vectors
    else:
        if target == SOURCE:
            assert result.getNumFrames() == len(selected)
            actual = np.asarray(
                [
                    result.getPositions(frame=i, asNumpy=True).value_in_unit(
                        unit.nanometer
                    )
                    for i in range(len(selected))
                ]
            )
        else:
            actual = result.positions.value_in_unit(unit.nanometer)
            expected = expected[0]
        vectors = result.topology.getPeriodicBoxVectors()
        box = None if vectors is None else vectors.value_in_unit(unit.nanometer)
    np.testing.assert_allclose(actual, expected, rtol=0, atol=1e-12)
    if periodic and (selected or target != "mdtraj.Trajectory" or box is not None):
        cell = np.diag([4.0, 5.0, 6.0])
        if not target.startswith("openmm."):
            cell = np.repeat(cell[None], len(selected), axis=0)
        np.testing.assert_allclose(box, cell, rtol=0, atol=1e-12)
    else:
        assert box is None
