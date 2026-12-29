"""Read each PDB snapshot once and retain source positions across public chunks."""

import gzip
from contextlib import closing
from importlib import import_module

import numpy as np
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import NotWithThisFormError
from tests.form._pdb_projection import ATOMS, LAST, waters


@pytest.fixture(params=["pdb", "pdb.gz", "handler"])
def source(tmp_path, request):
    path = waters(tmp_path)
    if request.param == "handler":
        with closing(msm.convert(path, to_form="molsysmt.PDBFileHandler")) as reader:
            yield reader
            assert not reader.file.closed
        return
    if request.param == "pdb.gz":
        compressed = path.with_suffix(".pdb.gz")
        compressed.write_bytes(gzip.compress(path.read_bytes()))
        path = compressed
    yield path


def test_indexed_pdb_iterators_preserve_both_axes_without_inference(
    source, monkeypatch
):
    owner = import_module("molsysmt.form.molsysmt_PDBFileHandler.to_molsysmt_MolSys")

    def unexpected(*args, **kwargs):
        pytest.fail("Index-based label and coordinate queries require no inference")

    monkeypatch.setattr(owner, "_get_bonded_atom_pairs_from_openmm_pdb", unexpected)
    atoms = msm.Iterator(
        source,
        selection=ATOMS,
        chunk=2,
        atom_id=True,
        atom_name=True,
        output_type="dictionary",
    )
    groups = msm.Iterator(
        source,
        element="group",
        selection=[1, 0, 1],
        group_id=True,
        chunk=2,
    )
    series = msm.Iterator(
        source,
        selection=ATOMS,
        structure_indices=[2, 0, 2],
        chunk=2,
        coordinates=True,
        structure_index=True,
        structure_id=True,
        box=True,
        output_type="dictionary",
    )
    if hasattr(source, "write_bytes"):
        source.write_bytes(b"Replaced after opening the iterators")
    else:
        source.file.seek(1)
    assert list(atoms) == [
        {"atom_id": ["22", "20"], "atom_name": ["H2", "O"]},
        {"atom_id": ["21", "22"], "atom_name": ["H1", "H2"]},
    ]
    assert list(groups) == [["8", "7"], ["8"]]
    first, last = series
    assert first is not last
    assert list(first["structure_index"]) == [2, 0]
    assert list(last["structure_index"]) == [2]
    assert list(map(str, first["structure_id"])) == ["9", "7"]
    assert list(map(str, last["structure_id"])) == ["9"]
    expected = np.array([LAST, LAST - [0.4, 0.2, 0], LAST])[:, [2, 0, 1, 2]]
    for block, xyz in ((first, expected[:2]), (last, expected[2:])):
        np.testing.assert_allclose(
            msm.pyunitwizard.get_value(block["coordinates"], to_unit="nm"), xyz
        )
        np.testing.assert_allclose(
            msm.pyunitwizard.get_value(block["box"], to_unit="nm"),
            [np.diag([2.0, 3.0, 4.0])] * len(xyz),
            atol=1e-12,
        )
    if hasattr(source, "file"):
        assert source.file.tell() == 1


def test_pdb_default_blocks_keep_the_complete_inventory(source):
    first, last = msm.Iterator(source, structure_indices=[1, 0, 1], chunk=2)
    assert msm.get(first, structure_id=True) == ["8", "7"]
    assert msm.get(last, structure_id=True) == ["8"]
    for block in (first, last):
        assert msm.get(block, n_atoms=True, n_bonds=True) == [6, 4]
    with pytest.raises(NotWithThisFormError):
        list(msm.Iterator(source, coordinates=True, atom_name=True))
