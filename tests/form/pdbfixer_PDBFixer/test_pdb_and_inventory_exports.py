"""Receive file, topology and same-form PDBFixer routes against source data."""

from pathlib import Path

import numpy as np
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import (
    ArgumentError,
    NotCompatibleConversionError,
    NotImplementedMethodError,
)
from molsysmt.form import _dict_modules, load_converter

SOURCE = "pdbfixer.PDBFixer"
TARGETS = ("file:pdb", "openmm.Topology", SOURCE)
EDGES = {(SOURCE, target) for target in TARGETS}
BOX = np.array([[2.4, 0, 0], [0.3, 2.3, 0], [-0.1, 0.2, 2.2]])


@pytest.fixture(params=["public", "direct"])
def convert(request):
    def run(source, target, selection="all", **kwargs):
        if request.param == "public":
            return msm.convert(source, to_form=target, selection=selection, **kwargs)
        module = _dict_modules[SOURCE]
        adapter = load_converter(module, module._convert_to[target])
        return adapter(source, atom_indices=selection, **kwargs)

    return run


@pytest.fixture
def labelled(fixer):
    from openmm import Platform, Vec3, app, unit

    topology = fixer.topology
    group = topology.addResidue("LIG", topology.addChain("Z"), "42", "B")
    c = topology.addAtom("C1", app.element.carbon, group, "57")
    o = topology.addAtom("O1", app.element.oxygen, group, "83", formalCharge=-1)
    topology.addBond(c, o, app.Double, 2)
    topology.setPeriodicBoxVectors(tuple(Vec3(*v) for v in BOX) * unit.nanometer)
    coords = np.asarray(fixer.positions.value_in_unit(unit.nanometer))
    fixer.positions = (
        np.vstack((coords, [[0.444435, 0.35, -0.1], [0.566665, 0.35, -0.1]]))
        * unit.nanometer
    )
    fixer.platform = Platform.getPlatformByName("Reference")
    return fixer


def _identity(atom):
    group = atom.residue
    return (
        atom.name,
        atom.element.symbol,
        atom.formalCharge,
        group.name,
        group.id,
        group.insertionCode,
        group.chain.id,
    )


@pytest.mark.parametrize(
    "atoms,retained",
    [("all", list(range(6))), (2, [2]), ([5, 4, 2, 1, 5], [1, 2, 4, 5])],
)
@pytest.mark.parametrize("structures,n", [("all", 1), ([0, 0], 2)])
def test_written_pdb_reopens_on_the_selected_axes(
    labelled, convert, tmp_path, atoms, retained, structures, n
):
    from openmm import app, unit

    src = labelled
    path = tmp_path / "selected.pdb"
    path.write_text("previous contents")
    with msm.pyunitwizard.context(standard_units=["pm", "fs"]):
        output = convert(
            src,
            "file:pdb",
            atoms,
            output_filename=str(path),
            structure_indices=structures,
        )
    assert Path(output) == path
    reopened = app.PDBFile(output)
    original = list(src.topology.atoms())
    written = list(reopened.topology.atoms())
    assert [_identity(a) for a in written] == [_identity(original[i]) for i in retained]
    assert reopened.getNumFrames() == n
    coords = np.asarray(src.positions.value_in_unit(unit.nanometer))[retained]
    for i in range(n):
        np.testing.assert_allclose(
            reopened.getPositions(frame=i).value_in_unit(unit.nanometer),
            coords,
            atol=5.1e-5,
            rtol=0,
        )
    np.testing.assert_allclose(
        reopened.topology.getPeriodicBoxVectors().value_in_unit(unit.nanometer),
        BOX,
        atol=3e-4,
        rtol=0,
    )
    written_serial = {i: int(a.id) for i, a in zip(retained, written)}
    expected = {
        tuple(sorted((written_serial[a.index], written_serial[b.index])))
        for a, b in src.topology.bonds()
        if a.index in written_serial and b.index in written_serial
    }
    text = path.read_text().splitlines()
    connections = [
        (int(line[6:11]), int(line[start : start + 5]))
        for line in text
        if line.startswith("CONECT")
        for start in range(11, len(line.rstrip()), 5)
    ]
    # Include TER gaps and require every direction exactly once.
    assert connections == sorted(expected | {(b, a) for a, b in expected})
    assert sum(line.startswith("ENDMDL") for line in text) == (n if n > 1 else 0)


@pytest.mark.parametrize("target", ["openmm.Topology", SOURCE])
@pytest.mark.parametrize(
    "atoms,retained",
    [("all", list(range(6))), ([5, 4, 2, 1, 5], [1, 2, 4, 5]), ([], [])],
)
def test_independent_in_memory_inventories(labelled, convert, target, atoms, retained):
    from openmm import unit

    original = list(labelled.topology.atoms())
    output = convert(labelled, target, atoms)
    top = output.topology if target == SOURCE else output
    assert top is not labelled.topology
    assert [(_identity(a), a.id) for a in top.atoms()] == [
        (_identity(original[i]), original[i].id) for i in retained
    ]
    source_to_target = {i: j for j, i in enumerate(retained)}
    assert [(a.atom1.index, a.atom2.index, a.type, a.order) for a in top.bonds()] == [
        (
            source_to_target[b.atom1.index],
            source_to_target[b.atom2.index],
            b.type,
            b.order,
        )
        for b in labelled.topology.bonds()
        if b.atom1.index in retained and b.atom2.index in retained
    ]
    np.testing.assert_array_equal(
        top.getPeriodicBoxVectors().value_in_unit(unit.nanometer), BOX
    )
    top.setPeriodicBoxVectors(None)
    assert labelled.topology.getPeriodicBoxVectors() is not None
    if target == SOURCE:
        expected = np.asarray(labelled.positions.value_in_unit(unit.nanometer))[
            retained
        ]
        np.testing.assert_array_equal(
            output.positions.value_in_unit(unit.nanometer), expected
        )
        assert output.platform is labelled.platform


def test_copy_reuse_and_repair_state(labelled, convert):
    from pdbfixer.pdbfixer import Sequence

    labelled.sequences = [Sequence("A", ["ALA", "GLY"])]
    labelled.findMissingResidues()
    labelled.findNonstandardResidues()
    labelled.findMissingAtoms()
    assert convert(labelled, SOURCE, copy_if_all=False) is labelled
    full = convert(labelled, SOURCE, structure_indices=[0])
    assert full is not labelled
    assert full.sequences[0].residues == ["ALA", "GLY"]
    assert full.missingResidues == labelled.missingResidues
    assert all(r in set(full.topology.residues()) for r in full.missingAtoms)
    subset = convert(labelled, SOURCE, [0, 1], copy_if_all=False)
    assert subset.sequences == subset.modifiedResidues == []
    assert all(
        key not in vars(subset)
        for key in (
            "missingAtoms",
            "missingResidues",
            "nonstandardResidues",
            "missingTerminals",
        )
    )
    assert subset.templates is not labelled.templates
    subset.findMissingResidues()
    subset.findMissingAtoms()
    assert all(r in set(subset.topology.residues()) for r in subset.missingAtoms)
    assert labelled.sequences[0].residues == ["ALA", "GLY"]


@pytest.mark.parametrize("structures", [[], None, [0, 0]])
def test_fixer_requires_exactly_one_pose(fixer, convert, structures):
    with pytest.raises(NotImplementedMethodError):
        convert(fixer, SOURCE, structure_indices=structures)


@pytest.mark.parametrize("target", TARGETS)
def test_invalid_atom_never_creates_a_partial_projection(
    fixer, convert, target, tmp_path
):
    path = tmp_path / "existing.pdb"
    path.write_bytes(b"previous")
    with pytest.raises(ArgumentError):
        convert(
            fixer,
            target,
            [1, 4],
            **({"output_filename": str(path)} if target == "file:pdb" else {}),
        )
    assert path.read_bytes() == b"previous"


@pytest.mark.parametrize("atoms,structures", [([], [0]), ("all", []), ("all", None)])
def test_no_empty_pdb_file(fixer, convert, tmp_path, atoms, structures):
    path = tmp_path / "selected.pdb"
    with pytest.raises(NotCompatibleConversionError):
        convert(
            fixer,
            "file:pdb",
            atoms,
            output_filename=str(path),
            structure_indices=structures,
        )
    assert not path.exists()


def test_file_failure_leaves_previous_contents(fixer, convert, tmp_path, monkeypatch):
    from openmm.app import PDBFile

    path = tmp_path / "existing.pdb"
    path.write_bytes(b"previous")

    def interrupt(topology, handle):
        handle.write("incomplete")
        raise OSError("interrupted write")

    monkeypatch.setattr(PDBFile, "writeHeader", interrupt)
    with pytest.raises(OSError, match="interrupted write"):
        convert(fixer, "file:pdb", output_filename=str(path))
    assert path.read_bytes() == b"previous"
    assert list(tmp_path.iterdir()) == [path]


def test_unrepresentable_pdb_label_refuses_before_write(fixer, convert, tmp_path):
    next(fixer.topology.chains()).id = "long"
    with pytest.raises(NotCompatibleConversionError, match="PDB fields"):
        convert(fixer, "file:pdb", output_filename=str(tmp_path / "out.pdb"))
    assert list(tmp_path.iterdir()) == []


def test_legacy_positional_destination_and_nonperiodic_cell(fixer, tmp_path):
    from openmm import app

    from molsysmt.form.pdbfixer_PDBFixer.to_file_pdb import to_file_pdb

    fixer.topology.setPeriodicBoxVectors(None)
    path = str(tmp_path / "out.pdb")
    assert to_file_pdb(fixer, [3, 1], path, False) == path
    assert app.PDBFile(path).topology.getPeriodicBoxVectors() is None


def test_no_bonds_invented_for_a_standard_group(fixer, convert, tmp_path):
    from openmm import app, unit

    topology = app.Topology()
    group = topology.addResidue("ALA", topology.addChain("A"), id="8")
    topology.addAtom("CA", app.element.carbon, group)
    topology.addAtom("C", app.element.carbon, group)
    fixer.topology = topology
    fixer.positions = np.array([[0, 0, 0], [0.15, 0, 0]]) * unit.nanometer
    output = convert(fixer, "file:pdb", output_filename=str(tmp_path / "unbonded.pdb"))
    assert "CONECT" not in Path(output).read_text()
    restored = msm.convert(output, to_form="molsysmt.MolSys", get_missing_bonds=False)
    assert restored.topology.n_atoms == 2
    assert restored.get(n_bonds=True) == 0
