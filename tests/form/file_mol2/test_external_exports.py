"""Exercise every external MOL2 target against source records and the native route."""

import re
from pathlib import Path

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import (
    ArgumentError,
    FormatError,
    NotCompatibleConversionError,
    NotImplementedMethodError,
)
from tests.form._pdb_projection import convert

MOL2 = "file:mol2"
NATIVE = "molsysmt.MolSys"
PDB = "file:pdb"
MD_TOP = "mdtraj.Topology"
MD_TRAJ = "mdtraj.Trajectory"
OMM_TOP = "openmm.Topology"
OMM_MODEL = "openmm.Modeller"
RESIDENT = (MD_TOP, MD_TRAJ, OMM_TOP, OMM_MODEL)
EDGES = {(MOL2, target) for target in (*RESIDENT, PDB)}
# The identifiers are deliberately sparse. The labels supply elements and
# bond tokens, independently of any chemical inference from the coordinates.
RECORD = """@<TRIPOS>MOLECULE
LIG
6 5 1 0 0
SMALL
USER_CHARGES

@<TRIPOS>CRYSIN
20 30 40 90 90 80 1 1
@<TRIPOS>ATOM
10 Cl1 1.0 2.0 3.0 Cl 7 LIG -0.12
22 C1 2.0 3.0 4.0 C.ar 7 LIG 0.1
35 C2 3.0 4.0 5.0 C.ar 7 LIG 0.1
49 C3 4.0 5.0 6.0 C.2 7 LIG 0.3
50 N1 5.0 6.0 7.0 N.am 7 LIG -0.2
76 O1 6.0 7.0 8.0 O.2 7 LIG -0.18
@<TRIPOS>BOND
19 10 22 1
24 22 35 ar
34 35 49 1
41 49 50 am
52 49 76 2
"""
AXIS = [4, 3, 1, 2, 4, 5]
IDS = ["22", "35", "49", "50", "76"]
XYZ = np.array([[i, i + 1, i + 2] for i in range(2, 7)], dtype=float) / 10
CELL = np.array(
    [
        [2.0, 0, 0],
        [3 * np.cos(np.deg2rad(80)), 3 * np.sin(np.deg2rad(80)), 0],
        [0, 0, 4.0],
    ]
)
BONDS = {
    (0, 1): ("Aromatic", None),
    (1, 2): ("Single", 1),
    (2, 3): ("Amide", None),
    (2, 4): ("Double", 2),
}


@pytest.fixture
def source(tmp_path):
    pytest.importorskip("parmed")
    path = tmp_path / "sparse.mol2"
    path.write_text(RECORD)
    yield path
    assert path.read_text() == RECORD
    assert not list(tmp_path.glob(".molsysmt-new-*"))


def _provider(target):
    if target != PDB:
        pytest.importorskip(target.split(".")[0])


def _check_inventory(item, target):
    assert msm.get_form(item) == target
    top = getattr(item, "topology", item)
    if target.startswith("mdtraj"):
        atoms = list(top.atoms)
        ids = [a.serial for a in atoms]
        groups = [a.residue.resSeq for a in atoms]
        bonds = list(top.bonds)
    else:
        atoms = list(top.atoms())
        ids = [a.id for a in atoms]
        groups = [a.residue.id for a in atoms]
        bonds = list(top.bonds())
        np.testing.assert_allclose(
            puw.get_value(top.getPeriodicBoxVectors(), to_unit="nm"), CELL, atol=1e-6
        )
    assert ids == IDS and groups == ["7"] * 5
    assert [a.name for a in atoms] == ["C1", "C2", "C3", "N1", "O1"]
    assert [a.element.symbol for a in atoms] == ["C", "C", "C", "N", "O"]
    assert len(bonds) == len(BONDS)
    assert {
        (b.atom1.index, b.atom2.index): (str(b.type), b.order) for b in bonds
    } == BONDS
    if target == MD_TRAJ:
        np.testing.assert_allclose(item.xyz, [XYZ, XYZ], atol=1.0e-7)
        np.testing.assert_allclose(item.unitcell_vectors, [CELL, CELL], atol=1.0e-6)
    if target == OMM_MODEL:
        np.testing.assert_allclose(puw.get_value(item.positions, to_unit="nm"), XYZ)


@pytest.mark.parametrize("public", [False, True])
@pytest.mark.parametrize("target", RESIDENT)
def test_selected_graph_and_pose_match_source_and_native_hub(source, target, public):
    _provider(target)
    rows = [0, 0] if target == MD_TRAJ else "all" if target == MD_TOP else [0]
    out = convert(MOL2, source, target, public, atoms=AXIS, rows=rows)
    _check_inventory(out, target)
    native = msm.convert(source, to_form=NATIVE, selection=AXIS, structure_indices=rows)
    via = msm.convert(native, to_form=target)
    _check_inventory(via, target)
    assert native.topology.atoms.atom_type.tolist() == [
        "C.ar",
        "C.ar",
        "C.2",
        "N.am",
        "O.2",
    ]
    np.testing.assert_allclose(
        np.asarray(native.molecular_mechanics.partial_charge, dtype=float),
        [0.1, 0.1, 0.3, -0.2, -0.18],
    )
    restored = msm.convert(out, to_form=NATIVE)
    assert restored.topology.atoms.atom_id.tolist() == IDS
    bonds = restored.chemical_states.get_bonds()
    assert bonds.is_aromatic.tolist() == [True, False, False, False]
    assert bonds.fractional_bond_order.dropna().tolist() == [1.25]


@pytest.mark.parametrize("public", [False, True])
def test_pdb_selected_columns_reopen_and_no_clobber(source, public, tmp_path):
    dest = tmp_path / "lig.pdb"
    output = convert(MOL2, source, PDB, public, atoms=AXIS, rows=[0], filename=dest)
    assert Path(output) == dest
    lines = dest.read_text().splitlines()
    atoms = [line for line in lines if line.startswith("ATOM")]
    assert [line[76:78].strip() for line in atoms] == ["C", "C", "C", "N", "O"]
    assert [line[6:11].strip() for line in atoms] == list("12345")
    # The five selected atoms fit in one record each, including the branch.
    assert [
        [int(line[start : start + 5]) - 1 for start in range(6, len(line.rstrip()), 5)]
        for line in lines
        if line.startswith("CONECT")
    ] == [[0, 1], [1, 0, 2], [2, 1, 3, 4], [3, 2], [4, 2]]
    native = msm.convert(dest, to_form=NATIVE)
    assert native.topology.atoms.atom_name.tolist() == ["C1", "C2", "C3", "N1", "O1"]
    np.testing.assert_allclose(
        puw.get_value(native.structures.coordinates, to_unit="nm"), [XYZ], atol=1.0e-6
    )
    np.testing.assert_allclose(
        puw.get_value(native.structures.box, to_unit="nm"), [CELL], atol=1.0e-6
    )
    pairs = native.chemical_states.get_bonds()[["atom1_index", "atom2_index"]]
    assert set(map(tuple, pairs.to_numpy())) == set(BONDS)
    before = dest.read_bytes()
    with pytest.raises(FileExistsError):
        convert(MOL2, source, PDB, public, filename=dest)
    assert dest.read_bytes() == before


@pytest.mark.parametrize("target", [*RESIDENT, PDB])
def test_recorded_axes_and_reported_losses(source, target, tmp_path, monkeypatch):
    _provider(target)
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "journal"))
    destination = str(tmp_path / "lig.pdb") if target == PDB else target
    (out, report), view = msm.convert(
        source,
        to_form=destination,
        selection=AXIS,
        return_report=True,
        return_recorda=True,
    )
    assert msm.get_form(out) == target and report.is_lossy
    issues = {issue.attribute for issue in report.issues}
    assert {"atom_type", "partial_charge", "bond_id", "fractional_bond_order"} <= issues
    assert ("bond_order" in issues) == (target == PDB)
    assert ("atom_id" in issues) == (target == PDB)
    assert ("box" in issues) == (target == MD_TOP)
    assert ("coordinates" in issues) == (target in {MD_TOP, OMM_TOP})
    leg = recorda.inspect_operation(view.journal_path, view.operation_id).operations[0][
        "outputs"
    ]["conversion_path"][-1]
    assert leg["parmed_inventory"]["source_atom_indices"] == [1, 2, 3, 4, 5]
    facts = leg["mol2_export"]
    assert facts["target"] == target and facts["n_bonds"] == 4 and facts["n_atoms"] == 5
    assert facts["partial_charges_omitted"] and facts["n_projected_types"] == 5
    assert facts["cell_included"] == (target != MD_TOP)
    assert facts["bonds"] == ("connectivity_only" if target == PDB else "typed")
    if target == PDB:
        assert leg["pdb_connectivity"]["n_bonds"] == len(BONDS)
        assert leg["pdb_connectivity"]["n_records"] == 5


def test_strict_preflight_and_empty_file_selection(source, tmp_path):
    dest = tmp_path / "strict.pdb"
    with pytest.raises(NotCompatibleConversionError):
        msm.convert(source, to_form=str(dest), strict=True)
    with pytest.raises(NotCompatibleConversionError):
        msm.convert(source, to_form=str(dest), selection=[])
    assert not dest.exists()


@pytest.mark.parametrize("target", RESIDENT)
def test_empty_axes_and_single_pose_limits(source, target):
    _provider(target)
    empty = msm.convert(source, to_form=target, selection=[])
    top = getattr(empty, "topology", empty)
    assert (top.n_atoms if target.startswith("mdtraj") else top.getNumAtoms()) == 0
    if target == MD_TRAJ:
        assert empty.xyz.shape == (1, 0, 3)
        assert msm.convert(source, to_form=target, structure_indices=[]).xyz.shape == (
            0,
            6,
            3,
        )
    elif target == MD_TOP:
        with pytest.raises(NotImplementedMethodError):
            msm.convert(source, to_form=target, structure_indices=[0])
    else:
        for rows in [[], [0, 0]]:
            with pytest.raises(ArgumentError):
                msm.convert(source, to_form=target, structure_indices=rows)
    with pytest.raises(ArgumentError):
        msm.convert(source, to_form=target, selection=[6])


@pytest.mark.parametrize("target", RESIDENT)
def test_caffeine_and_explicit_elements(source, target):
    _provider(target)
    caffeine = msm.systems["caffeine"]["caffeine.mol2"]
    out = msm.convert(caffeine, to_form=target)
    top = getattr(out, "topology", out)
    bonds = list(top.bonds if target.startswith("mdtraj") else top.bonds())
    assert len(bonds) == 25 and sum(str(b.type) == "Amide" for b in bonds) == 3
    fragment = msm.convert(source, to_form=target, selection=[0])
    top = getattr(fragment, "topology", fragment)
    atoms = list(top.atoms if target.startswith("mdtraj") else top.atoms())
    assert len(atoms) == 1 and atoms[0].element.symbol == "Cl"


@pytest.mark.parametrize("target", [*RESIDENT, PDB])
def test_reject_malformed_chemistry_and_unassigned_elements(source, target, tmp_path):
    _provider(target)
    invalid = tmp_path / "invalid.mol2"
    out = str(tmp_path / "invalid.pdb") if target == PDB else target
    for data in [
        RECORD + RECORD,
        RECORD.replace("35 ar", "35 du"),
        RECORD.replace("76 O1", "50 O1"),
    ]:
        invalid.write_text(data)
        with pytest.raises(FormatError):
            msm.convert(invalid, to_form=out)
    invalid.write_text(RECORD.replace("Cl 7 LIG", "Du 7 LIG"))
    with pytest.raises(NotCompatibleConversionError):
        msm.convert(invalid, to_form=out)
    assert not (tmp_path / "invalid.pdb").exists()


def test_quadruple_order_and_lowercase_gaff_labels(source, tmp_path):
    pytest.importorskip("mdtraj")
    path = tmp_path / "gaff.mol2"
    path.write_text(
        "@<TRIPOS>MOLECULE\nSMALL\n2 1 1 0 0\nSMALL\nNO_CHARGES\n\n"
        "@<TRIPOS>ATOM\n1 X1 0 0 0 ca 1 LIG\n2 X2 1 0 0 na 1 LIG\n@<TRIPOS>BOND\n1 1 2 1\n"
    )
    native = msm.convert(path, to_form=NATIVE)
    for item in (path, native):
        assert [a.element.symbol for a in msm.convert(item, to_form=MD_TOP).atoms] == [
            "C",
            "N",
        ]
    assert native.topology.atoms.atom_type.tolist() == ["ca", "na"]
    path.write_text(RECORD.replace("10 22 1", "10 22 4"))
    for target in (MD_TOP, MD_TRAJ):
        with pytest.raises(NotCompatibleConversionError, match="order 4"):
            msm.convert(path, to_form=target)
        assert msm.convert(path, to_form=target, selection=[1, 2]) is not None


@pytest.mark.parametrize("public", [False, True])
def test_repeated_pdb_poses_match_explicit_native_route(source, tmp_path, public):
    dest = tmp_path / "poses.pdb"
    convert(MOL2, source, PDB, public, atoms=AXIS, rows=[0, 0], filename=dest)
    native = msm.convert(
        source, to_form=NATIVE, selection=AXIS, structure_indices=[0, 0]
    )
    reference = tmp_path / "reference.pdb"
    msm.convert(native, to_form=str(reference))

    def model_records(path):
        return [
            line
            for line in path.read_text().splitlines()
            if not line.startswith(("HEADER", "REMARK   1 Created on"))
        ]

    assert model_records(dest) == model_records(reference)
    reopened = msm.convert(dest, to_form=NATIVE)
    np.testing.assert_allclose(
        puw.get_value(reopened.structures.coordinates, to_unit="nm"),
        [XYZ, XYZ],
        atol=1.0e-6,
    )


@pytest.mark.parametrize("target", [MD_TOP, OMM_TOP])
def test_untyped_fractional_order_does_not_imply_amide_or_aromaticity(source, target):
    _provider(target)
    native = msm.convert(source, to_form=NATIVE)
    bonds = native.chemical_states._resolve_chemical_state().bonds
    bonds.loc[bonds.fractional_bond_order.notna(), "is_aromatic"] = None
    exported = msm.convert(native, to_form=target)
    edges = list(exported.bonds if target == MD_TOP else exported.bonds())
    assert [(b.type, b.order) for b in edges if b.order is None] == [(None, None)] * 2


def test_cookbook_selected_caffeine_fragment():
    pytest.importorskip("parmed")
    pytest.importorskip("openmm")
    page = (
        Path(__file__).resolve().parents[3]
        / "docs/content/user/cookbook/delivering_coordinates.md"
    )
    section = (
        page.read_text()
        .split("## Checking a MOL2 fragment in OpenMM", 1)[1]
        .split("\n## ", 1)[0]
    )
    [recipe] = re.findall(r"```python\n(.*?)```", section, re.S)
    namespace = {}
    exec(compile(recipe, str(page), "exec"), namespace)
    modeller = namespace["modeller"]
    assert [atom.id for atom in modeller.topology.atoms()] == ["7", "9", "10", "12"]
    assert [str(b.type) for b in modeller.topology.bonds()] == ["Amide"] * 3
    expected = [
        [0.00338, -0.06202, 0.25028],
        [0.00564, -0.16860, 0.33300],
        [0.00693, -0.29392, 0.28440],
        [0.00527, -0.31841, 0.15201],
    ]
    np.testing.assert_allclose(
        puw.get_value(modeller.positions, to_unit="nm"), expected, atol=1e-7
    )
    assert {"partial_charge", "atom_type", "bond_id"} <= namespace["omitted"]


def test_mol2_uses_source_bonds_without_a_second_parmed_assignment(source, monkeypatch):
    from molsysmt.form.parmed_Structure import _chemical_state

    def unwanted_assignment(*args, **kwargs):
        pytest.fail(
            "The explicit MOL2 graph must not depend on ParmEd bond perception."
        )

    monkeypatch.setattr(
        _chemical_state, "bond_table_from_structure", unwanted_assignment
    )
    native = msm.convert(source, to_form=NATIVE, selection=AXIS)
    bonds = native.chemical_states.get_bonds()
    assert bonds.bond_id.tolist() == ["24", "34", "41", "52"]
    assert bonds.fractional_bond_order.dropna().tolist() == [1.5, 1.25]
    assert set(map(tuple, bonds[["atom1_index", "atom2_index"]].to_numpy())) == set(
        BONDS
    )
    assert msm.get(native, element="system", n_components=True) == 1


@pytest.mark.parametrize("target", [NATIVE, *RESIDENT, PDB])
def test_isolated_sodium_site_preserves_an_explicitly_empty_graph(tmp_path, target):
    pytest.importorskip("parmed")
    if target != NATIVE:
        _provider(target)
    source = tmp_path / "isolated.mol2"
    source.write_text(
        "@<TRIPOS>MOLECULE\nION\n1 0 1 0 0\nSMALL\nNO_CHARGES\n\n"
        "@<TRIPOS>ATOM\n7 Na 1 1 1 Na 1 SOD\n"
    )
    dest = str(tmp_path / "isolated.pdb") if target == PDB else target
    result, report = msm.convert(source, to_form=dest, return_report=True)
    assert msm.get_form(result) == target
    if target == NATIVE:
        assert result.topology.atoms.atom_type.tolist() == ["Na"]
        state = result.chemical_states._resolve_chemical_state()
        assert state.bonds.empty and state.connectivity_completeness == "complete"
        return
    issues = {issue.attribute for issue in report.issues}
    assert not {"partial_charge", "bond_id", "bond_evidence", "atom_type"} & issues
    if target == PDB:
        lines = Path(result).read_text().splitlines()
        assert [line[76:78].strip() for line in lines if line.startswith("ATOM")] == [
            "Na"
        ]
        assert not any(line.startswith("CONECT") for line in lines)
        return
    top = getattr(result, "topology", result)
    atoms, bonds = (
        (top.atoms, top.bonds)
        if target.startswith("mdtraj")
        else (top.atoms(), top.bonds())
    )
    assert [atom.element.symbol for atom in atoms] == ["Na"]
    assert not list(bonds)
