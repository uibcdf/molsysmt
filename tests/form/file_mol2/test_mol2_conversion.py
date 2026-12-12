"""Verify MOL2 bytes, indexed values, connectivity and the single-pose boundary."""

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
from tests.form._pdb_projection import ATOMS, LAST, convert, waters

PARMED = "parmed.Structure"
MOL2 = "file:mol2"
NATIVE = "molsysmt.MolSys"
TOPOLOGY = "molsysmt.Topology"
STRUCTURES = "molsysmt.Structures"
EDGES = {
    ("file:pdb", MOL2),
    (PARMED, MOL2),
    *((MOL2, target) for target in (MOL2, PARMED, NATIVE, TOPOLOGY, STRUCTURES)),
}


@pytest.fixture
def source(tmp_path):
    pytest.importorskip("parmed")
    path = waters(tmp_path)
    data = path.read_bytes()
    yield path
    assert path.read_bytes() == data
    assert not list(tmp_path.glob(".molsysmt-new-*"))


@pytest.mark.parametrize("public", [False, True])
@pytest.mark.parametrize("form", ["file:pdb", PARMED])
def test_selected_mol2_roundtrip(source, public, form, tmp_path):
    item = source if form == "file:pdb" else msm.convert(source, to_form=form)
    dst = tmp_path / "water.mol2"
    out = convert(form, item, MOL2, public, atoms=ATOMS, rows=[2], filename=dst)
    assert Path(out) == dst and "NO_CHARGES" in dst.read_text()
    if form == PARMED:
        assert [a.type for a in item.atoms] == [""] * 6
        assert item.get_coordinates("all").shape == (3, 6, 3)
    copy = convert(MOL2, out, MOL2, public, filename=tmp_path / "copy.mol2")
    assert Path(copy) != dst and Path(copy).read_bytes() == dst.read_bytes()
    with pytest.raises(NotImplementedMethodError):
        convert(MOL2, out, MOL2, public, atoms=[0], filename=tmp_path / "subset.mol2")
    with pytest.raises(NotImplementedMethodError):
        convert(MOL2, out, TOPOLOGY, public, rows=[0])
    atoms = [2, 0, 2]
    selected = convert(MOL2, out, PARMED, public, atoms=atoms)
    assert [a.number for a in selected.atoms] == [1, 3]
    assert [(b.atom1.idx, b.atom2.idx) for b in selected.bonds] == [(0, 1)]
    np.testing.assert_allclose(selected.coordinates, LAST[[0, 2]] * 10)
    native = convert(MOL2, out, NATIVE, public, atoms=atoms)
    top = convert(MOL2, out, TOPOLOGY, public, atoms=atoms)
    for t in (native.topology, top):
        assert t.atoms.atom_id.tolist() == ["1", "3"]
        assert t.atoms.atom_type.tolist() == ["O", "H"]
    assert msm.get(native, n_bonds=True) == 1
    assert native.molecular_mechanics.partial_charge is None
    values = convert(MOL2, out, STRUCTURES, public, atoms=atoms, rows=[0, 0])
    for obj, cols, n in [(native.structures, [0, 2], 1), (values, atoms, 2)]:
        np.testing.assert_allclose(
            puw.get_value(obj.coordinates, to_unit="nm"), [LAST[cols]] * n
        )
        np.testing.assert_allclose(
            puw.get_value(obj.box, to_unit="nm"), [np.diag([2, 3, 4])] * n, atol=1e-12
        )


def test_recorda_and_default_structure(source, tmp_path, monkeypatch):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "journal"))
    out, view = msm.convert(
        source, to_form=str(tmp_path / "one.mol2"), selection=ATOMS, return_recorda=True
    )
    leg = recorda.inspect_operation(view.journal_path, view.operation_id).operations[0][
        "outputs"
    ]["conversion_path"][-1]
    assert leg["parmed_inventory"]["source_atom_indices"] == [3, 4, 5]
    assert leg["pdb_projection"]["source_structure_indices"] == [0]
    assert leg["mol2_projection"]["source_structure_index"] == 0
    assert leg["mol2_projection"]["n_element_fallbacks"] == 3
    np.testing.assert_allclose(
        msm.convert(out, to_form=PARMED).coordinates, (LAST - [0.4, 0.2, 0]) * 10
    )


def test_typed_molecule_and_unsupported_order(source, tmp_path):
    obj = msm.convert(msm.systems["caffeine"]["caffeine.mol2"], to_form=PARMED)
    dest = tmp_path / "typed.mol2"
    msm.convert(obj, to_form=str(dest))
    read = msm.convert(str(dest), to_form=PARMED)
    assert [a.type for a in read.atoms] == [a.type for a in obj.atoms]
    np.testing.assert_allclose(
        [a.charge for a in read.atoms], [a.charge for a in obj.atoms], atol=5e-7
    )
    assert [b.order for b in read.bonds] == [b.order for b in obj.bonds]
    obj.bonds[0].order = 1.75
    with pytest.raises(NotCompatibleConversionError):
        msm.convert(obj, to_form=str(tmp_path / "invalid.mol2"))
    assert not (tmp_path / "invalid.mol2").exists()


def test_rejections_and_no_partial_output(source, tmp_path, monkeypatch):
    from parmed.formats.mol2 import Mol2File

    dest = tmp_path / "out.mol2"
    for rows in [[], [1, 2], [1, 1]]:
        with pytest.raises(ArgumentError):
            msm.convert(source, to_form=str(dest), structure_indices=rows)
    (tmp_path / "other").mkdir()
    with pytest.raises(StructuralInconsistencyError):
        msm.convert(waters(tmp_path / "other", changed=True), to_form=str(dest))

    def fail(item, path):
        Path(path).write_text("incomplete")
        raise OSError("write failed")

    monkeypatch.setattr(Mol2File, "write", fail)
    with pytest.raises(OSError, match="write failed"):
        msm.convert(source, to_form=str(dest))
    assert not dest.exists()
    dest.write_text("existing")
    with pytest.raises(FileExistsError):
        msm.convert(source, to_form=str(dest))
    assert dest.read_text() == "existing"
