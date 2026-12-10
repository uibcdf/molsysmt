"""Check sequence and topology exports against literal source identities."""

from io import StringIO

import numpy as np
import pytest

import molsysmt as msm

SEQUENCE_TARGETS = (
    "string:amino_acids_1",
    "string:amino_acids_3",
    "biopython.Seq",
    "biopython.SeqRecord",
)
HDF5_EDGE = ("mdtraj.HDF5TrajectoryFile", "openmm.Topology")
MODELLER_EDGE = ("pdbfixer.PDBFixer", "openmm.Modeller")
EDGES = {("pdbfixer.PDBFixer", target) for target in SEQUENCE_TARGETS} | {
    HDF5_EDGE,
    MODELLER_EDGE,
}


def _direct_converter(source, target):
    from molsysmt.form import _dict_modules, load_converter

    module = _dict_modules[source]
    return load_converter(module, module._convert_to[target])


@pytest.mark.parametrize("selection,expected", [("all", "AG"), ([1], "G"), ([], "")])
@pytest.mark.parametrize("target", SEQUENCE_TARGETS)
def test_pdbfixer_sequence_exports_follow_selected_atoms(target, selection, expected):
    PDBFixer = pytest.importorskip("pdbfixer").PDBFixer
    if target.startswith("biopython."):
        pytest.importorskip("Bio")
    pdb = """ATOM      1  CA  ALA A   1       1.000   1.000   1.000  1.00  0.00           C
ATOM      2  CA  GLY A   2       2.000   2.000   2.000  1.00  0.00           C
END
"""
    fixer = PDBFixer(pdbfile=StringIO(pdb))
    direct = _direct_converter("pdbfixer.PDBFixer", target)(
        fixer, atom_indices=selection
    )
    public = msm.convert(fixer, to_form=target, selection=selection)
    for actual in (direct, public):
        if target == "string:amino_acids_3":
            assert actual == "".join({"A": "Ala", "G": "Gly"}[c] for c in expected)
        else:
            if target.startswith("biopython."):
                assert msm.get_form(actual) == target
            assert (
                str(getattr(actual, "seq", actual)).removeprefix("amino_acids_1:")
                == expected
            )


def test_hdf5_reader_to_openmm_preserves_selected_atom_and_group_identities(tmp_path):
    md = pytest.importorskip("mdtraj")
    pytest.importorskip("openmm")
    topology = md.Topology()
    chain = topology.add_chain()
    for name in ("ALA", "GLY"):
        residue = topology.add_residue(name, chain)
        for atom, element in (
            ("N", md.element.nitrogen),
            ("CA", md.element.carbon),
            ("C", md.element.carbon),
            ("O", md.element.oxygen),
        ):
            topology.add_atom(atom, element, residue)
    path = str(tmp_path / "two_groups.h5")
    md.Trajectory(np.zeros((2, 8, 3)), topology).save_hdf5(path)
    with md.open(path) as reader:
        reader.seek(1)
        whole = msm.convert(reader, to_form=HDF5_EDGE[1])
        selected = msm.convert(reader, selection=[1, 5], to_form=HDF5_EDGE[1])
        direct = _direct_converter(*HDF5_EDGE)(reader, atom_indices=[1, 5])
        assert whole.getNumAtoms() == 8
        for result in (direct, selected):
            assert msm.get_form(result) == HDF5_EDGE[1]
            assert [(a.name, a.residue.name) for a in result.atoms()] == [
                ("CA", "ALA"),
                ("CA", "GLY"),
            ]
        expected = reader.topology.to_openmm()
        direct_whole = _direct_converter(*HDF5_EDGE)(reader)
        for result in (whole, direct_whole):
            assert [(a.name, a.residue.name) for a in result.atoms()] == [
                (a.name, a.residue.name) for a in expected.atoms()
            ]
        expected_empty = reader.topology.subset([]).to_openmm()
        for result in (
            msm.convert(reader, selection=[], to_form=HDF5_EDGE[1]),
            _direct_converter(*HDF5_EDGE)(reader, atom_indices=[]),
        ):
            assert result.getNumAtoms() == expected_empty.getNumAtoms() == 0
            assert result.getNumResidues() == expected_empty.getNumResidues() == 0
        assert reader.tell() == 1


@pytest.mark.parametrize(
    "selection,retained",
    [
        ("all", [0, 1, 2, 3]),
        ([3, 1], [1, 3]),
        ([3, 1, 3], [1, 3]),
        ([], []),
    ],
)
def test_pdbfixer_to_modeller_positions_follow_topology(selection, retained):
    PDBFixer = pytest.importorskip("pdbfixer").PDBFixer
    from openmm import unit

    names = ["N", "CA", "C", "O"]
    pdb = """ATOM      1  N   GLY A   8       1.000   0.000   0.000  1.00  0.00           N
ATOM      2  CA  GLY A   8       2.000   1.000   0.000  1.00  0.00           C
ATOM      3  C   GLY A   8       3.000   0.000   1.000  1.00  0.00           C
ATOM      4  O   GLY A   8       4.000   1.000   1.000  1.00  0.00           O
END
"""
    fixer = PDBFixer(pdbfile=StringIO(pdb))
    expected_nm = np.array([[1, 0, 0], [2, 1, 0], [3, 0, 1], [4, 1, 1]]) * 0.1
    for result in (
        _direct_converter(*MODELLER_EDGE)(fixer, atom_indices=selection),
        msm.convert(
            fixer, to_form=MODELLER_EDGE[1], selection=selection, structure_indices=[0]
        ),
    ):
        assert msm.get_form(result) == MODELLER_EDGE[1]
        assert result.topology is not fixer.topology
        assert [a.name for a in result.topology.atoms()] == [names[i] for i in retained]
        actual = np.asarray(result.positions.value_in_unit(unit.nanometer))
        assert actual.shape == (len(retained), 3)
        np.testing.assert_allclose(actual, expected_nm[retained])
        assert {frozenset((a.name, b.name)) for a, b in result.topology.bonds()} == {
            frozenset((names[i], names[i + 1]))
            for i in range(3)
            if i in retained and i + 1 in retained
        }
    assert [a.name for a in fixer.topology.atoms()] == names
    np.testing.assert_allclose(
        fixer.positions.value_in_unit(unit.nanometer), expected_nm
    )
