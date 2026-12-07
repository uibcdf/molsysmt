"""Verify the particle population delivered by a parameterized AMBER reader."""

from pathlib import Path

import numpy as np
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import NotImplementedMethodError
from molsysmt.form import _dict_modules, load_converter

EDGE = ("file:prmtop", "openmm.AmberPrmtopFile")
TOPOLOGY_EDGES = {
    (source, target)
    for source in EDGE
    for target in ("molsysmt.MolSys", "molsysmt.Topology", "openmm.Topology")
} | {("file:prmtop", "mdtraj.Topology")}
SYSTEM_EDGE = ("openmm.AmberPrmtopFile", "openmm.System")
COORDINATE_EXPORTS = {
    ("file:prmtop", target) for target in ["file:pdb", "openmm.Modeller"]
}
IDENTITY_EDGES = {(form, form) for form in EDGE}
EDGES = {EDGE, SYSTEM_EDGE} | TOPOLOGY_EDGES | COORDINATE_EXPORTS | IDENTITY_EDGES


@pytest.mark.parametrize(
    "selection", ["all", list(range(5207))], ids=["all", "source-order"]
)
def test_complete_reader_preserves_the_parameterized_inventory(selection):
    pytest.importorskip("openmm")
    source = msm.systems["pentalanine"]["pentalanine.prmtop"]
    module = _dict_modules[EDGE[0]]
    direct = load_converter(module, module._convert_to[EDGE[1]])(
        source, atom_indices=selection
    )
    public = msm.convert(source, selection=selection, to_form=EDGE[1])
    for reader in (direct, public):
        assert msm.get_form(reader) == EDGE[1]
        atoms = list(reader.topology.atoms())
        assert len(atoms) == 5207
        assert [(a.name, a.residue.name) for a in atoms[62:65]] == [
            ("O", "HOH"),
            ("H1", "HOH"),
            ("H2", "HOH"),
        ]


@pytest.mark.parametrize(
    "selection",
    [[62, 63, 64], [], list(reversed(range(5207)))],
    ids=["one-water", "empty", "reordered"],
)
def test_parameterized_reader_refuses_an_unrepresentable_atom_selection(selection):
    pytest.importorskip("openmm")
    source = msm.systems["pentalanine"]["pentalanine.prmtop"]
    with pytest.raises(NotImplementedMethodError, match="source order"):
        msm.convert(source, selection=selection, to_form="openmm.AmberPrmtopFile")


@pytest.fixture
def amber_reader():
    app = pytest.importorskip("openmm.app")
    filename = msm.systems["pentalanine"]["pentalanine.prmtop"]
    return filename, app.AmberPrmtopFile(filename)


@pytest.mark.parametrize("source_form,target", sorted(TOPOLOGY_EDGES))
def test_amber_topology_routes_follow_source_particle_selection(
    amber_reader, source_form, target
):
    filename, reference = amber_reader
    source = filename if source_form == "file:prmtop" else reference
    selected = [62, 63, 64, 66]
    reference_atoms = list(reference.topology.atoms())
    source_atoms = [reference_atoms[index] for index in selected]
    names = [atom.name for atom in source_atoms]
    group_names = [atom.residue.name for atom in source_atoms]
    atom_ids = [str(atom.id) for atom in source_atoms]
    group_ids = [str(atom.residue.id) for atom in source_atoms]
    if target == "mdtraj.Topology":
        pytest.importorskip("mdtraj")
    module = _dict_modules[source_form]
    direct = load_converter(module, module._convert_to[target])(
        source, atom_indices=selected
    )
    public = msm.convert(source, to_form=target, selection=selected)
    for result in (direct, public):
        assert msm.get_form(result) == target
        if target == "molsysmt.MolSys":
            assert msm.get(result, n_structures=True) == 0
            assert list(map(tuple, msm.get(result, bonded_atom_pairs=True))) == [
                (0, 1),
                (0, 2),
            ]
            result = result.topology
        if target.startswith("molsysmt."):
            groups = result.groups.iloc[result.atoms["group_index"].to_numpy(dtype=int)]
            assert result.atoms["atom_name"].tolist() == names
            assert result.atoms["atom_id"].tolist() == atom_ids
            assert groups["group_name"].tolist() == group_names
            assert groups["group_id"].tolist() == group_ids
        else:
            atoms = list(
                result.atoms() if target == "openmm.Topology" else result.atoms
            )
            assert [atom.index for atom in atoms] == list(range(len(selected)))
            assert [atom.name for atom in atoms] == names
            assert [atom.residue.name for atom in atoms] == group_names
            if target == "openmm.Topology":
                assert [atom.id for atom in atoms] == atom_ids
                assert [atom.residue.id for atom in atoms] == group_ids
                assert sorted(
                    tuple(sorted((first.index, second.index)))
                    for first, second in result.bonds()
                ) == [
                    (0, 1),
                    (0, 2),
                ]
    assert reference.topology.getNumAtoms() == 5207


def test_amber_system_requires_complete_particle_axis(amber_reader):
    _, reader = amber_reader
    source_form, target = SYSTEM_EDGE
    module = _dict_modules[source_form]
    compute = load_converter(module, module._convert_to[target])
    expected = reader.createSystem()
    count = expected.getNumParticles()
    direct = compute(reader, atom_indices=list(range(count)))
    public = msm.convert(reader, to_form=target)
    for result in (direct, public):
        assert msm.get_form(result) == target
        assert result.getNumParticles() == count
        assert result.getNumConstraints() == expected.getNumConstraints()
        assert result.getParticleMass(62) == expected.getParticleMass(62)
    for selection in ([62, 63, 64], [], list(reversed(range(count)))):
        with pytest.raises(NotImplementedMethodError, match="source order"):
            compute(reader, atom_indices=selection)
        with pytest.raises(NotImplementedMethodError, match="source order"):
            msm.convert(reader, to_form=target, selection=selection)


@pytest.mark.parametrize("target", ["file:pdb", "openmm.Modeller"])
@pytest.mark.parametrize("coordinate_axis", ["source", "selected"])
def test_amber_pdb_and_modeller_exports_use_the_same_atom_axis(
    amber_reader, target, coordinate_axis, tmp_path
):
    from openmm.app import PDBFile

    puw = msm.pyunitwizard
    filename, reference = amber_reader
    positions = msm.get(
        msm.systems["pentalanine"]["pentalanine.inpcrd"], coordinates=True
    )
    selected = [62, 63, 64]
    selection = [64, 62, 63, 62]
    expected = puw.get_value(positions, to_unit="nm")[0, selected]
    if coordinate_axis == "selected":
        positions = positions[:, selected, :]
    module = _dict_modules["file:prmtop"]
    direct = load_converter(module, module._convert_to[target])
    if target == "file:pdb":
        public_file = msm.convert(
            filename,
            to_form=tmp_path / "public.pdb",
            selection=selection,
            coordinates=positions,
        )
        adapted_file = direct(
            filename,
            output_filename=tmp_path / "direct.pdb",
            atom_indices=selection,
            coordinates=positions,
        )
        public = PDBFile(str(public_file))
        adapted = PDBFile(str(adapted_file))
    else:
        public = msm.convert(
            filename, to_form=target, selection=selection, coordinates=positions
        )
        adapted = direct(filename, atom_indices=selection, coordinates=positions)
    source = list(reference.topology.atoms())
    for result in (public, adapted):
        assert [atom.name for atom in result.topology.atoms()] == [
            source[i].name for i in selected
        ]
        np.testing.assert_allclose(
            puw.get_value(result.positions, to_unit="nm"), expected, atol=5e-5
        )


def test_amber_pdb_export_refuses_an_incompatible_coordinate_axis_before_writing(
    amber_reader, tmp_path
):
    source, _ = amber_reader
    destination = tmp_path / "existing.pdb"
    destination.write_text("existing\n")
    coordinates = msm.pyunitwizard.quantity(np.zeros((1, 2, 3)), "nm")
    with pytest.raises(msm.ArgumentError, match="coordinates"):
        msm.convert(
            source, to_form=destination, selection=[62, 63, 64], coordinates=coordinates
        )
    assert destination.read_text() == "existing\n"


def test_amber_parameter_identity_preserves_parser_and_file_bytes(
    amber_reader, tmp_path
):
    source, reader = amber_reader
    file_module = _dict_modules["file:prmtop"]
    direct = load_converter(file_module, file_module._convert_to["file:prmtop"])
    direct_file = direct(source, output_filename=tmp_path / "direct.prmtop")
    public_file = msm.convert(source, to_form=tmp_path / "public.prmtop")
    assert (
        Path(direct_file).read_bytes()
        == Path(public_file).read_bytes()
        == Path(source).read_bytes()
    )
    reader_module = _dict_modules["openmm.AmberPrmtopFile"]
    direct = load_converter(
        reader_module, reader_module._convert_to["openmm.AmberPrmtopFile"]
    )
    assert direct(reader) is reader
    assert msm.convert(reader, to_form="openmm.AmberPrmtopFile") is reader
    with pytest.raises(NotImplementedMethodError):
        msm.convert(reader, to_form="openmm.AmberPrmtopFile", selection=[62, 63, 64])
