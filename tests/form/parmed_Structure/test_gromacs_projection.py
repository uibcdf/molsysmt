"""Check the reverse ParmEd bridge on actual parameterized, repeated molecules."""

import numpy as np
import pytest

import molsysmt as msm
from tests.form.parmed_GromacsTopologyFile.test_resident_readers import PM, _reader

PLAIN = "parmed.Structure"
EDGES = {(PLAIN, PM)}
ROWS = [2, 0, 2]
XYZ = np.arange(72, dtype=float).reshape(3, 8, 3)
BOX = np.array([[a, a + 1.0, a + 2.0, 90.0, 90.0, 90.0] for a in [10.0, 20.0, 30.0]])


def _source(form=PLAIN):
    original = _reader(PM)
    item = original if form == PM else msm.convert(original, to_form=PLAIN)
    item.coordinates = XYZ.copy()
    item.box = BOX.copy()
    return item


@pytest.mark.parametrize("api", ["direct", "public"])
@pytest.mark.parametrize(
    "selection,retained",
    [("all", list(range(8))), ([7, 4, 5, 4], [4, 5, 7])],
    ids=["complete", "subset"],
)
def test_structure_to_reader(api, selection, retained):
    from tests.conversion_truth.test_declared_native_edges import _execute_direct

    item = _source()
    if api == "direct":
        result = _execute_direct(
            PLAIN, PM, item, atom_indices=selection, structure_indices=ROWS
        )
    else:
        result, report = msm.convert(
            item,
            to_form=PM,
            selection=selection,
            structure_indices=ROWS,
            return_report=True,
        )
        assert msm.get_form(result) == PM
        assert report.outcome == "equivalent"
    assert result.atoms is not item.atoms
    assert [a.name for a in result.atoms] == [item.atoms[i].name for i in retained]
    assert [a.charge for a in result.atoms] == [item.atoms[i].charge for i in retained]
    assert [(term.atom1.idx, term.atom2.idx) for term in result.adjusts] == (
        [(0, 3), (4, 7)] if selection == "all" else [(0, 2)]
    )
    assert result.adjusts[0].type.chgscale == item.adjusts[0].type.chgscale
    assert result.adjusts[0].type is not item.adjusts[0].type
    assert result.bonds[0].type is not item.bonds[0].type
    np.testing.assert_array_equal(result.get_coordinates("all"), XYZ[ROWS][:, retained])
    np.testing.assert_array_equal(result.get_box("all"), BOX[ROWS])
    result.atoms[0].charge = 0.75
    result.atoms[0].xx = 100.0
    result.box[0] = 999.0
    assert item.atoms[retained[0]].charge == 0.0
    np.testing.assert_array_equal(item.get_coordinates("all"), XYZ)
    np.testing.assert_array_equal(item.get_box("all"), BOX)


@pytest.mark.parametrize("source,target", [(PLAIN, PM), (PM, PLAIN), (PLAIN, PLAIN)])
def test_parmed_cell_only_and_empty_axes(source, target):
    item = _source(source)
    empty = msm.convert(item, to_form=target, structure_indices=[])
    assert empty.coordinates is None and empty.box is None
    assert msm.get(empty, n_atoms=True, n_structures=True) == [8, 0]
    item.coordinates = None
    for selection in ("all", []):
        cells = msm.convert(
            item, to_form=target, selection=selection, structure_indices=ROWS
        )
        assert not msm.has_attribute(cells, "coordinates")
        assert msm.get(cells, n_structures=True) == 3
        np.testing.assert_equal(cells.get_box("all"), BOX[ROWS])
    np.testing.assert_equal(item.get_box("all"), BOX)


def test_parmed_shared_cell_and_unrestricted_conversion():
    item = _source()
    result = msm.convert(item, to_form=PM)
    np.testing.assert_equal(result.get_coordinates("all"), XYZ)
    np.testing.assert_equal(result.get_box("all"), BOX)
    assert item.atoms[0] is not result.atoms[0]
    item.box = BOX[0].copy()
    result = msm.convert(item, to_form=PM, structure_indices=ROWS)
    np.testing.assert_equal(result.get_box("all"), BOX[[0, 0, 0]])
    np.testing.assert_equal(result.get_coordinates("all"), XYZ[ROWS])
    with pytest.raises(msm.ArgumentError):
        msm.convert(item, to_form=PM, structure_indices=[3])
    item.box = BOX[:2].copy()
    with pytest.raises(msm.ArgumentError, match="one row"):
        msm.convert(item, to_form=PM)


def test_reader_source_template_loss_and_recorded_structure_positions(tmp_path):
    recorda = pytest.importorskip("recorda")
    original = _source(PM)
    plain, report = msm.convert(original, to_form=PLAIN, return_report=True)
    assert "molecule_templates" in {issue.attribute for issue in report.issues}
    with pytest.raises(msm.NotCompatibleConversionError, match="molecule_templates"):
        msm.convert(original, to_form=PLAIN, strict=True)
    with recorda.session("parmed_to_gromacs", path=tmp_path / "audit.jsonl"):
        result, view = msm.convert(
            plain,
            to_form=PM,
            selection=[7, 4, 5, 4],
            structure_indices=ROWS,
            return_recorda=True,
        )
    assert recorda.inspect_operation(view.journal_path, view.operation_id) == view
    (leg,) = view.operations[0]["outputs"]["conversion_path"]
    assert leg["parmed_inventory"]["source_atom_indices"] == [4, 5, 7]
    record = leg["gromacs_from_structure"]
    assert record["n_explicit_pair_adjustments"] == 1
    assert record["source_structure_indices"] == ROWS
    assert record["n_structures"] == 3
    assert record["detached"] is True
    assert record["fudge_qq"] == result.defaults.fudgeQQ
    assert record["gen_pairs"] == result.defaults.gen_pairs
    assert not getattr(result, "molecules", None)
