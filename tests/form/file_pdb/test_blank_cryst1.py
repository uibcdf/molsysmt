"""Blank NMR cell fields must not turn into a periodic lattice or drop bonds."""

import gzip
from contextlib import closing

import numpy as np
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import FileContentError
from tests.form._pdb_projection import LAST, waters

BLANK = f"{'CRYST1':<66}{1:4d}\n"
SCALE = """SCALE1      1.000000  0.000000  0.000000        0.00000
SCALE2      0.000000  1.000000  0.000000        0.00000
SCALE3      0.000000  0.000000  1.000000        0.00000
"""


def _pdb(tmp_path, header):
    path = waters(tmp_path)
    path.write_text(header + path.read_text().split("\n", 1)[1])
    return path


@pytest.mark.parametrize("header", [BLANK + SCALE, "CRYST1\n", ""])
def test_missing_cell_preserves_models_and_deposited_fields(tmp_path, header):
    path = _pdb(tmp_path, header)
    original = path.read_text()
    gz = tmp_path / "waters.pdb.gz"
    gz.write_bytes(gzip.compress(original.encode()))
    with closing(msm.convert(path, to_form="molsysmt.PDBFileHandler")) as reader:
        cell = reader.entry.crystallographic_and_coordinate_transformation.cryst1
        assert reader.content.cryst1 is None
        if header:
            assert cell.a is None and cell.gamma is None
            assert cell.z == (1 if header.startswith(BLANK) else None)
        else:
            assert cell is None
        for source in (str(path), str(gz), original, reader):
            for field in ("box", "box_lengths"):
                assert msm.has_attribute(source, field, include_none=True)
                assert not msm.has_attribute(source, field)
                assert msm.get(source, **{field: True}) is None
            system = msm.convert(
                source, structure_indices=[2, 0], get_missing_bonds=False
            )
            assert system.structures.box is None
            assert msm.get(system, structure_id=True) == ["9", "7"]
            xyz = msm.pyunitwizard.get_value(
                system.structures.coordinates, to_unit="nm"
            )
            assert xyz.shape == (2, 6, 3)
            np.testing.assert_allclose(xyz[0, 3:], LAST)
            np.testing.assert_allclose(xyz[1, 3:], LAST - [0.4, 0.2, 0.0])
    assert path.read_text() == original == gzip.decompress(gz.read_bytes()).decode()


def test_complete_cell_is_still_periodic(tmp_path):
    path = waters(tmp_path)
    assert msm.has_attribute(path, "box")
    box = msm.get(msm.convert(path, get_missing_bonds=False), box=True)
    np.testing.assert_allclose(
        msm.pyunitwizard.get_value(box, to_unit="nm"),
        [np.diag([2, 3, 4])] * 3,
        atol=1e-12,
    )


@pytest.mark.parametrize(
    "field,diagnostic",
    [("", "Incomplete"), ("bad", "Malformed"), ("nan", "Invalid"), ("-3", "Invalid")],
)
def test_cell_diagnostics_are_distinct_from_a_missing_cell(tmp_path, field, diagnostic):
    path = _pdb(
        tmp_path,
        f"CRYST1{field:>9}   30.000   40.000  90.00  90.00  90.00 P 1           1\n",
    )
    gz = tmp_path / "waters.pdb.gz"
    gz.write_bytes(gzip.compress(path.read_bytes()))
    for source in (path, gz):
        with pytest.raises(FileContentError, match=f"{diagnostic} PDB CRYST1"):
            msm.convert(source, get_missing_bonds=False)


def test_identity_scale_does_not_invent_a_box_for_crystal_operations(tmp_path):
    operations = """REMARK 290   SMTRY1   1  1.000000  0.000000  0.000000        0.00000
REMARK 290   SMTRY2   1  0.000000  1.000000  0.000000        0.00000
REMARK 290   SMTRY3   1  0.000000  0.000000  1.000000        0.00000
"""
    symmetry = msm.pbc.get_crystal_symmetry(
        str(_pdb(tmp_path, operations + BLANK + SCALE))
    )
    assert len(symmetry["operations"]) == 1
    assert symmetry["box"] is None and symmetry["box_source"] is None


def test_blank_cell_allows_forced_inference_without_conect(tmp_path):
    pytest.importorskip("openmm")
    path = _pdb(tmp_path, BLANK + SCALE)
    source = path.read_text().split("CONECT", 1)[0] + "END\n"
    path.write_text(source)
    system = msm.convert(path, get_missing_bonds=True, bond_inference_engine="OpenMM")
    assert msm.get(system, n_bonds=True) == 4
    assert system.structures.box is None
    pdb = msm.convert(path, to_form="openmm.PDBFile")
    assert pdb.getNumFrames() == 3
    assert pdb.topology.getPeriodicBoxVectors() is None
    assert path.read_text() == source


def test_blank_cell_reaches_single_pdbfixer_model(tmp_path):
    pytest.importorskip("pdbfixer")
    path = _pdb(tmp_path, BLANK + SCALE)
    fixer = msm.convert(path, to_form="pdbfixer.PDBFixer", structure_indices=[2])
    assert fixer.topology.getPeriodicBoxVectors() is None
    assert fixer.topology.getNumAtoms() == 6


def test_recorda_reopens_the_cell_decision(tmp_path, monkeypatch):
    provider = pytest.importorskip("recorda")
    if not hasattr(provider, "call"):
        pytest.skip("Requires Recorda.call")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "journals"))
    path = _pdb(tmp_path, BLANK + SCALE)
    system, view = msm.convert(path, get_missing_bonds=False, return_recorda=True)
    assert system.structures.box is None
    reopened = provider.inspect_operation(view.journal_path, view.operation_id)
    (leg,) = reopened.operations[0]["outputs"]["conversion_path"]
    assert leg["pdb_cell"] == {
        "record": "CRYST1",
        "status": "blank",
        "scope": "source_models_before_selection",
    }
