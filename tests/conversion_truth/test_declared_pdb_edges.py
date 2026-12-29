"""Execute declared PDB edges with literal local input and owned resources."""

import gzip
from contextlib import contextmanager
from pathlib import Path

import numpy as np
import pytest

import molsysmt as msm
from devtools.scripts.audit_conversion_execution import (
    declared_edges,
    planned_edges,
    read_plan,
)
from molsysmt._private.smonitor import (
    NotCompatibleConversionError,
    NotImplementedMethodError,
)
from tests.conversion_truth.test_declared_native_edges import (
    DOCKING_FORMS,
    PDB_FORMS,
    SELECTED_ADAPTER_EDGES,
    _execute_direct,
    _water_coordinates,
)
from tests.conversion_truth.test_declared_native_edges import (
    _source as _resident_source,
)

EDGES = sorted(
    (s, t)
    for s, t in planned_edges(declared_edges(), read_plan())
    if {s, t} & PDB_FORMS
    and not ({s, t} & DOCKING_FORMS)
    and (s, t) not in SELECTED_ADAPTER_EDGES
    and (s, t) != ("file:h5", "file:pdb")
)


def _pdb_text():
    # Fixed-column PDB coordinates are in angstroms, independent of any writer.
    atoms = (
        "ATOM      1  O   HOH A   1       0.000   0.000   0.000  1.00  0.00           O  \n"
        "ATOM      2  H1  HOH A   1       0.950   0.000   0.000  1.00  0.00           H  \n"
        "ATOM      3  H2  HOH A   1      -0.240   0.920   0.000  1.00  0.00           H  \n"
    )
    second = (
        "ATOM      1  O   HOH A   1       1.000   2.000   3.000  1.00  0.00           O  \n"
        "ATOM      2  H1  HOH A   1       1.950   2.000   3.000  1.00  0.00           H  \n"
        "ATOM      3  H2  HOH A   1       0.760   2.920   3.000  1.00  0.00           H  \n"
    )
    return (
        "HEADER    LOCAL CONVERSION EXECUTION FIXTURE\n"
        "MODEL        1\n"
        + atoms
        + "ENDMDL\nMODEL        2\n"
        + second
        + "ENDMDL\nCONECT    1    2    3\nEND\n"
    )


@contextmanager
def _source(form, directory, native):
    directory.mkdir()
    if form == "file:pdb":
        filename = directory / "source.pdb"
        filename.write_text(_pdb_text())
        yield str(filename)
    elif form == "file:pdb.gz":
        filename = directory / "source.pdb.gz"
        original = gzip.compress(_pdb_text().encode(), mtime=0)
        filename.write_bytes(original)
        yield str(filename)
        assert filename.read_bytes() == original
    elif form == "mdtraj.PDBTrajectoryFile":
        md = pytest.importorskip("mdtraj")
        filename = directory / "source.pdb"
        filename.write_text(_pdb_text())
        with md.formats.PDBTrajectoryFile(str(filename)) as reader:
            positions = reader.positions.copy()
            yield reader
            np.testing.assert_array_equal(reader.positions, positions)
        assert filename.read_text() == _pdb_text()
    elif form == "string:pdb_text":
        yield _pdb_text()
    elif form == "molsysmt.PDBFileHandler":
        from molsysmt.native import PDBFileHandler

        handler = PDBFileHandler(_pdb_text())
        try:
            yield handler
        finally:
            handler.close()
        assert handler.file.closed
    elif form == "molsysmt.MolSys":
        yield native.copy()
    elif form == "molsysmt.Topology":
        yield native.topology.copy()
    else:
        yield _resident_source(form)


def _arguments(source, target, output, native):
    if source == target == "mdtraj.PDBTrajectoryFile":
        return {"copy_if_all": False}
    kwargs = {"output_filename": str(output)} if target == "file:pdb" else {}
    if source == "molsysmt.Topology":
        kwargs.update(
            coordinates=native.structures.coordinates,
            box=native.structures.box,
        )
    elif source == "parmed.Structure" and target == "file:pdb":
        # The source has a different unit cell in each structure.
        kwargs["structure_indices"] = [1]
    elif source == "openmm.Topology":
        kwargs["coordinates"] = msm.pyunitwizard.quantity(
            _water_coordinates()[:1], "nm"
        )
    return kwargs


@pytest.mark.parametrize("source,target", EDGES, ids=[f"{s}->{t}" for s, t in EDGES])
def test_declared_pdb_edge_executes_directly_and_publicly(
    source, target, rich_molsys, tmp_path
):
    for form in (source, target):
        if form.startswith("mdtraj."):
            pytest.importorskip("mdtraj")
        elif form.startswith("openmm."):
            pytest.importorskip("openmm")
        elif form.startswith("MDAnalysis."):
            pytest.importorskip("MDAnalysis")
        elif form == "parmed.Structure":
            pytest.importorskip("parmed")
    for route in ("direct", "public"):
        with _source(source, tmp_path / route, rich_molsys) as item:
            assert msm.get_form(item) == source
            kwargs = _arguments(
                source, target, tmp_path / f"{route}-result.pdb", rich_molsys
            )
            result = (
                _execute_direct(source, target, item, **kwargs)
                if route == "direct"
                else msm.convert(item, to_form=target, **kwargs)
            )
            try:
                assert msm.get_form(result) == target
                if target == "mdtraj.PDBTrajectoryFile":
                    assert (result is item) == (source == target)
                    np.testing.assert_allclose(
                        result.positions / 10, _water_coordinates(), atol=1e-7
                    )
                    assert result.topology.n_atoms == 3
                elif source == "file:pdb.gz" and target == "string:pdb_text":
                    assert result == _pdb_text()
                elif target == "file:pdb":
                    assert Path(result).is_file()
                    assert any(
                        line.startswith(("ATOM  ", "HETATM"))
                        for line in Path(result).read_text().splitlines()
                    )
                    if source == "parmed.Structure":
                        exported = msm.convert(result, get_missing_bonds=False)
                        np.testing.assert_allclose(
                            msm.pyunitwizard.get_value(
                                exported.structures.coordinates, to_unit="nm"
                            ),
                            _water_coordinates()[[1]],
                            atol=1e-7,
                        )
            finally:
                if target == "mdtraj.PDBTrajectoryFile" and result is not item:
                    result.close()
                if target == "molsysmt.PDBFileHandler" and result is not item:
                    result.close()
                    assert result.file.closed
            if source == "molsysmt.PDBFileHandler":
                assert not item.file.closed


@pytest.mark.parametrize("form", ["file:pdb", "file:pdb.gz", "string:pdb_text"])
def test_pdb_reader_rejects_subsets_and_text_requires_records(form, tmp_path):
    with _source(form, tmp_path / "input", None) as item:
        for option in (dict(selection=[1]), dict(structure_indices=[1])):
            with pytest.raises(NotImplementedMethodError, match="complete source"):
                msm.convert(item, to_form="molsysmt.PDBFileHandler", **option)
        for option in (dict(selection=[]), dict(structure_indices=[])):
            with pytest.raises(NotCompatibleConversionError, match="at least one atom"):
                msm.convert(item, to_form="string:pdb_text", **option)
        text = msm.convert(
            item,
            to_form="string:pdb_text",
            selection=[2, 0],
            structure_indices=[1, 0, 1],
        )
        reopened = msm.convert(text, to_form="molsysmt.MolSys", get_missing_bonds=False)
        assert reopened.topology.atoms.atom_name.tolist() == ["O", "H2"]
        np.testing.assert_allclose(
            msm.pyunitwizard.get_value(reopened.structures.coordinates, to_unit="nm"),
            _water_coordinates()[[1, 0, 1]][:, [0, 2]],
            atol=1e-6,
        )
        assert msm.get(reopened, n_bonds=True) == 1


@pytest.mark.parametrize("route", ["direct", "public"])
def test_pdb_to_mdanalysis_topology_preserves_literal_records(route, tmp_path):
    pytest.importorskip("MDAnalysis")
    source = tmp_path / "water.pdb"
    text = _pdb_text()
    source.write_text(text)

    if route == "direct":
        output = _execute_direct("file:pdb", "MDAnalysis.Topology", str(source))
    else:
        output = msm.convert(str(source), to_form="MDAnalysis.Topology")

    assert output.n_atoms == 3
    assert output.n_residues == 1
    assert output.n_segments == 1
    assert output.ids.values.tolist() == [1, 2, 3]
    assert output.names.values.tolist() == ["O", "H1", "H2"]
    assert output.resnames.values.tolist() == ["HOH"]
    np.testing.assert_array_equal(output.bonds.values, [(0, 1), (0, 2)])
    assert source.read_text() == text
