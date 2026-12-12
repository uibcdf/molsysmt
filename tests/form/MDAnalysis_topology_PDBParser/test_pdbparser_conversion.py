"""PDB parsers cover a whole source. Topologies retain unique atoms."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import (
    ArgumentError,
    NotImplementedMethodError,
    StructuralInconsistencyError,
)
from tests.form._pdb_projection import ATOMS, LAST, convert, waters

PARSER = "MDAnalysis.topology.PDBParser"
MD = "MDAnalysis.Topology"
NATIVE = "molsysmt.MolSys"
TOPOLOGY = "molsysmt.Topology"
EDGES = {
    ("file:pdb", PARSER),
    *((PARSER, target) for target in (PARSER, MD, NATIVE, TOPOLOGY)),
}


@pytest.fixture
def source(tmp_path):
    pytest.importorskip("MDAnalysis")
    path = waters(tmp_path)
    data = path.read_bytes()
    yield path
    assert path.read_bytes() == data


@pytest.mark.parametrize("public", [False, True])
def test_whole_parser_and_induced_topologies(source, public):
    parser = convert("file:pdb", source, PARSER, public)
    assert msm.get_form(parser) == PARSER
    copied = convert(PARSER, parser, PARSER, public)
    assert copied is not parser and copied.filename == parser.filename
    assert copied.parse().ids.values.tolist() == [10, 11, 12, 20, 21, 22]
    for form, item in [("file:pdb", source), (PARSER, parser)]:
        md = convert(form, item, MD, public, atoms=np.asarray(ATOMS))
        assert md.ids.values.tolist() == [20, 21, 22]
        assert md.names.values.tolist() == ["O", "H1", "H2"]
        assert md.resids.values.tolist() == [8]
        assert set(md.bonds.values) == {(0, 1), (0, 2)}
        for args in [dict(atoms=[1]), dict(rows=[1])]:
            with pytest.raises(NotImplementedMethodError):
                convert(form, item, PARSER, public, **args)
        with pytest.raises(NotImplementedMethodError):
            convert(form, item, MD, public, rows=[1])
    with pytest.raises(NotImplementedMethodError):
        convert(PARSER, parser, TOPOLOGY, public, rows=[1])
    top = convert(PARSER, parser, TOPOLOGY, public, atoms=ATOMS)
    native = convert(PARSER, parser, NATIVE, public, atoms=ATOMS, rows=[2, 0])
    assert msm.get_form(top) == TOPOLOGY and msm.get_form(native) == NATIVE
    for result in [top, native.topology]:
        assert result.atoms.atom_id.tolist() == ["20", "21", "22"]
        assert result.groups.group_id.tolist() == ["8"]
        assert result.atoms.atom_type.tolist() == ["O", "H", "H"]
    assert msm.get(native, n_bonds=True) == 2
    np.testing.assert_allclose(
        puw.get_value(native.structures.coordinates, to_unit="nm"),
        [LAST, LAST - [0.4, 0.2, 0]],
        atol=1e-7,
    )


def test_parser_recorda_and_owned_reader_cleanup(source, monkeypatch, tmp_path):
    recorda = pytest.importorskip("recorda")
    from MDAnalysis.coordinates.PDB import PDBReader

    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "journal"))
    parser = msm.convert(source, to_form=PARSER)
    opened = []
    init = PDBReader.__init__

    def remember(self, *args, **kwargs):
        init(self, *args, **kwargs)
        opened.append(self)

    monkeypatch.setattr(PDBReader, "__init__", remember)
    _, view = msm.convert(
        parser,
        to_form=NATIVE,
        selection=ATOMS,
        structure_indices=[2, 0],
        return_recorda=True,
    )
    leg = recorda.inspect_operation(view.journal_path, view.operation_id).operations[0][
        "outputs"
    ]["conversion_path"][-1]
    assert leg["mdanalysis_inventory"]["source_atom_indices"] == [3, 4, 5]
    assert leg["pdb_projection"]["source_structure_indices"] == [2, 0]
    with pytest.raises(ArgumentError):
        msm.convert(parser, to_form=NATIVE, selection=[100])
    assert len(opened) == 2
    assert all(reader._pdbfile is None or reader._pdbfile.closed for reader in opened)


def test_changed_serial_in_later_model(tmp_path):
    pytest.importorskip("MDAnalysis")
    path = waters(tmp_path, changed=True)
    parser = msm.convert(path, to_form=PARSER)
    for item, target in [(path, "MDAnalysis.Universe"), (parser, NATIVE)]:
        with pytest.raises(StructuralInconsistencyError, match="model index 2"):
            msm.convert(item, to_form=target)
