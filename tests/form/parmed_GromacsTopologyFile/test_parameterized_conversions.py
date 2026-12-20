"""Preserve parameterized inventory and distinguish structural projections."""

from pathlib import Path

import numpy as np
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import NotImplementedMethodError
from molsysmt.form.file_top.to_parmed_GromacsTopologyFile import (
    to_parmed_GromacsTopologyFile,
)
from molsysmt.form.parmed_GromacsTopologyFile.to_file_top import to_file_top
from molsysmt.form.parmed_GromacsTopologyFile.to_parmed_Structure import (
    to_parmed_Structure,
)

SOURCE = Path(__file__).with_name("data") / "two_copies.top"
SELECTION = [7, 4, 5, 4]
RETAINED = [4, 5, 7]
EDGES = {
    ("file:top", "parmed.GromacsTopologyFile"),
    ("parmed.GromacsTopologyFile", "file:top"),
    ("parmed.GromacsTopologyFile", "parmed.Structure"),
}


@pytest.fixture
def source():
    parmed = pytest.importorskip("parmed")
    return parmed.load_file(str(SOURCE))


def _pair_adjustments(item):
    return [
        (
            term.atom1.idx,
            term.atom2.idx,
            term.type.rmin,
            term.type.epsilon,
            term.type.chgscale,
        )
        for term in item.adjusts
    ]


@pytest.mark.parametrize("selection", [[], SELECTION, list(range(7, -1, -1))])
def test_parameterized_targets_refuse_atom_projection(source, tmp_path, selection):
    destination = tmp_path / "existing.top"
    before = b"existing output"
    destination.write_bytes(before)
    for convert in (
        lambda: to_parmed_GromacsTopologyFile(SOURCE, atom_indices=selection),
        lambda: msm.convert(
            SOURCE, to_form="parmed.GromacsTopologyFile", selection=selection
        ),
        lambda: to_file_top(
            source, atom_indices=selection, output_filename=destination
        ),
        lambda: msm.convert(source, to_form=destination, selection=selection),
    ):
        with pytest.raises(NotImplementedMethodError, match="complete atom inventory"):
            convert()
        assert destination.read_bytes() == before


def test_parameterized_targets_refuse_structure_selection(source, tmp_path):
    output = tmp_path / "unwritten.top"
    for convert in (
        lambda: to_parmed_GromacsTopologyFile(SOURCE, structure_indices=[]),
        lambda: msm.convert(
            SOURCE, to_form="parmed.GromacsTopologyFile", structure_indices=[]
        ),
        lambda: to_file_top(source, output_filename=output, structure_indices=[]),
        lambda: msm.convert(source, to_form=output, structure_indices=[]),
    ):
        with pytest.raises(NotImplementedMethodError, match="no structure axis"):
            convert()
        assert not output.exists()


@pytest.mark.parametrize("indices", [None, [-1], [8]])
def test_parameterized_adapters_validate_source_indices(source, tmp_path, indices):
    with pytest.raises(msm.ArgumentError, match="atom_indices"):
        to_parmed_GromacsTopologyFile(SOURCE, atom_indices=indices)
    destination = tmp_path / "unwritten.top"
    with pytest.raises(msm.ArgumentError, match="atom_indices"):
        to_file_top(source, atom_indices=indices, output_filename=destination)
    assert not destination.exists()


def test_complete_topology_read_and_write_retains_parameters(source, tmp_path):
    parmed = pytest.importorskip("parmed")
    recorda = pytest.importorskip("recorda")
    positions = list(range(8))
    with recorda.session("gromacs_whole_topology", path=tmp_path / "audit.jsonl"):
        loaded, read = msm.convert(
            SOURCE,
            to_form="parmed.GromacsTopologyFile",
            selection=positions,
            return_recorda=True,
        )
        destination, written = msm.convert(
            loaded,
            to_form=tmp_path / "copy.top",
            selection=positions,
            return_recorda=True,
        )
    direct = to_parmed_GromacsTopologyFile(SOURCE, atom_indices=positions)
    assert msm.get_form(direct) == msm.get_form(loaded) == "parmed.GromacsTopologyFile"
    direct_file = to_file_top(
        direct, atom_indices=positions, output_filename=tmp_path / "direct.top"
    )
    for path in (destination, direct_file):
        reopened = parmed.load_file(str(path))
        assert len(reopened.atoms) == len(source.atoms) == 8
        assert [a.charge for a in reopened.atoms] == [a.charge for a in source.atoms]
        assert [a.type for a in reopened.atoms] == [a.type for a in source.atoms]
        np.testing.assert_allclose(
            _pair_adjustments(reopened), _pair_adjustments(source), rtol=1e-6
        )
        assert reopened.defaults.comb_rule == source.defaults.comb_rule
    for view in (read, written):
        assert recorda.inspect_operation(view.journal_path, view.operation_id) == view
        (leg,) = view.operations[0]["outputs"]["conversion_path"]
        assert leg["gromacs_parameter_inventory"]["n_atoms"] == 8
        assert leg["gromacs_parameter_inventory"]["n_explicit_pair_adjustments"] == 2


@pytest.mark.parametrize(
    "selection,retained", [("all", list(range(8))), (SELECTION, RETAINED)]
)
def test_plain_structure_keeps_selected_force_terms(source, selection, retained):
    parmed = pytest.importorskip("parmed")
    source.nrexcl = 2
    source.unknown_functional = True
    selected = [source.atoms[i] for i in retained]
    source_to_output = {position: i for i, position in enumerate(retained)}
    expected = [
        (source_to_output[left], source_to_output[right], radius, well, scale)
        for left, right, radius, well, scale in _pair_adjustments(source)
        if left in source_to_output and right in source_to_output
    ]
    for output in (
        to_parmed_Structure(source, atom_indices=selection, copy_if_all=False),
        msm.convert(
            source, to_form="parmed.Structure", selection=selection, copy_if_all=False
        ),
    ):
        assert type(output) is parmed.Structure
        assert msm.get_form(output) == "parmed.Structure"
        assert [atom.name for atom in output.atoms] == [atom.name for atom in selected]
        assert [atom.charge for atom in output.atoms] == [
            atom.charge for atom in selected
        ]
        assert output.nrexcl == source.nrexcl and output.unknown_functional
        assert output.combining_rule == source.combining_rule
        assert _pair_adjustments(output) == expected
        output.atoms[0].charge = 2.0
        assert selected[0].charge == 0
    assert len(source.atoms) == 8 and len(source.adjusts) == 2


def test_plain_structure_keeps_selected_structures_and_source_axes(source):
    xyz = np.arange(48).reshape(2, 8, 3) * 0.1
    source.coordinates = xyz
    output = msm.convert(
        source,
        to_form="parmed.Structure",
        selection=SELECTION,
        structure_indices=[1, 0, 1],
    )
    np.testing.assert_array_equal(
        output.get_coordinates("all"), xyz[[1, 0, 1]][:, RETAINED]
    )
    np.testing.assert_array_equal(source.get_coordinates("all"), xyz)


def test_native_projection_reports_the_removed_parameter_terms(source):
    subset, report = msm.convert(
        source, to_form="molsysmt.MolSys", selection=SELECTION, return_report=True
    )
    values = msm.get(subset, element="atom", partial_charge=True)
    np.testing.assert_array_equal(values, [0.0, 0.25, 0.0])
    assert "exceptions" in {issue.attribute for issue in report.issues}
    assert "molecular_mechanics" in report.audited_scopes
    with pytest.raises(msm.NotCompatibleConversionError, match="exceptions"):
        msm.convert(source, to_form="molsysmt.MolSys", selection=SELECTION, strict=True)
