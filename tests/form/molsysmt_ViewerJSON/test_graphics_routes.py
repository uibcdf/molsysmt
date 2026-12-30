"""Exercise resident graphics projections and both access axes through the public API."""

import json
import re
from contextlib import ExitStack

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import ArgumentError, FormatError, NotWithThisFormError
from molsysmt.form import _dict_modules, load_converter
from molsysmt.native import ViewerJSON
from tests.form.molsysmt_ViewerJSON.test_label_identity import _labeled_system

JSON = "molsysmt.ViewerJSON"
VIEW = "molsysviewer.View"
NATIVE = "molsysmt.MolSys"
TOPO = "molsysmt.Topology"
STRUCTURES = "molsysmt.Structures"
EDGES = {
    (NATIVE, JSON),
    (NATIVE, VIEW),
    (TOPO, JSON),
    (STRUCTURES, JSON),
    (JSON, JSON),
    (JSON, NATIVE),
    (VIEW, VIEW),
    (VIEW, NATIVE),
}
XYZ = np.arange(54, dtype=float).reshape(3, 6, 3) / 10
TIME = np.array([0.0, 3.0, 7.0])
BOX = np.eye(3)[None] * np.arange(2.0, 5.0)[:, None, None]
ROWS = [2, 0, 2]
ATOMS = [3, 1]
IDS = ["007", "C", "2", "99", "-1", "B"]


@pytest.fixture
def molsys():
    item = msm.convert(_labeled_system(), structure_indices=[0, 0, 0])
    msm.set(
        item,
        coordinates=puw.quantity(XYZ.copy(), "nm"),
        box=puw.quantity(BOX.copy(), "nm"),
        time=puw.quantity(TIME.copy(), "ps"),
    )
    return item


def _source(molsys, form, stack):
    if form == VIEW:
        pytest.importorskip("molsysviewer")
        view = msm.convert(molsys, to_form=VIEW)
        stack.callback(view.close)
        return view
    if form == JSON:
        return msm.convert(molsys, to_form=JSON)
    return {NATIVE: molsys, TOPO: molsys.topology, STRUCTURES: molsys.structures}[form]


def _check_values(data, atoms, rows):
    np.testing.assert_allclose(
        puw.get_value(data["coordinates"], to_unit="nm"), XYZ[rows][:, atoms]
    )
    np.testing.assert_allclose(puw.get_value(data["time"], to_unit="ps"), TIME[rows])
    np.testing.assert_allclose(puw.get_value(data["box"], to_unit="nm"), BOX[rows])


@pytest.mark.parametrize("source,target", sorted(EDGES))
def test_direct_and_public_graphics_axes(molsys, source, target):
    if VIEW in (source, target):
        pytest.importorskip("molsysviewer")
    with ExitStack() as stack:
        item = _source(molsys, source, stack)
        assert msm.get_form(item) == source
        module = _dict_modules[source]
        direct = load_converter(module, module._convert_to[target])
        rows = {} if source == TOPO else dict(structure_indices=ROWS)
        positions = ATOMS if source in {JSON, STRUCTURES} else sorted(ATOMS)
        expected = [str(i) if source == STRUCTURES else IDS[i] for i in positions]
        for public in (False, True):
            if public:
                result, report = msm.convert(
                    item, to_form=target, selection=ATOMS, return_report=True, **rows
                )
                assert (report.from_form, report.to_form) == (source, target)
                if source == target == VIEW:
                    assert not report.is_exhaustive and report.outcome == "equivalent"
            else:
                result = direct(item, atom_indices=ATOMS, **rows)
            if target == VIEW:
                assert result is not item
                stack.callback(result.close)
            assert msm.get_form(result) == target
            if target == JSON:
                data = json.loads(result.dumps())
                assert data["atoms"]["atom_id"] == expected
                assert len(data["structures"]) == (len(ROWS) if rows else 0)
                result = ViewerJSON(data=data)
            assert msm.get(result, element="atom", atom_id=True) == expected
            assert msm.get(result, n_atoms=True) == 2
            if rows:
                _check_values(
                    msm.get(
                        result,
                        coordinates=True,
                        time=True,
                        box=True,
                        output_type="dictionary",
                    ),
                    positions,
                    ROWS,
                )
        assert msm.get(item, n_atoms=True) == 6
        assert msm.get(molsys, element="atom", atom_id=True) == IDS


@pytest.mark.parametrize("form", [JSON, VIEW])
def test_graphics_getters_and_both_iterators(molsys, form):
    with ExitStack() as stack:
        item = _source(molsys, form, stack)
        with puw.context(standard_units=["pm", "fs"]):
            result = msm.get(
                item,
                element="atom",
                selection=ATOMS,
                structure_indices=ROWS,
                atom_name=True,
                atom_type=True,
                group_index=True,
                chain_index=True,
                entity_index=True,
                coordinates=True,
                time=True,
                box=True,
                output_type="dictionary",
            )
            assert result["atom_type"] == ["H", "O"] and result["atom_name"] == [
                "H2",
                "O1",
            ]
            assert result["group_index"] == result["chain_index"] == [1, 0]
            assert result["entity_index"] == [0, 0]
            _check_values(result, ATOMS, ROWS)
        assert msm.get(item, n_groups=True, n_chains=True, n_entities=True) == [3, 2, 2]
        assert list(msm.get(item, structure_indices=ROWS, structure_index=True)) == ROWS
        assert msm.has_attribute(item, "box")
        inventory = list(
            msm.Iterator(
                item,
                selection=[3, 1, 0],
                atom_name=True,
                atom_id=True,
                chunk=2,
                output_type="dictionary",
            )
        )
        assert [row["atom_name"] for row in inventory] == [["H2", "O1"], ["C1"]]
        assert [row["atom_id"] for row in inventory] == [["99", "C"], ["007"]]
        blocks = list(
            msm.Iterator(
                item,
                selection=ATOMS,
                structure_indices=ROWS,
                coordinates=True,
                time=True,
                box=True,
                chunk=2,
                output_type="dictionary",
            )
        )
        assert len(blocks) == 2
        _check_values(blocks[0], ATOMS, ROWS[:2])
        _check_values(blocks[1], ATOMS, ROWS[2:])
        chunks = list(msm.Iterator(item, structure_indices=ROWS, chunk=2))
        assert [msm.get(chunk, n_structures=True) for chunk in chunks] == [2, 1]
        assert all(msm.get_form(chunk) == NATIVE for chunk in chunks)


def test_partial_charge_system_query_preserves_zero_and_missing_values(molsys):
    item = msm.convert(molsys, to_form=JSON)
    assert not msm.has_attribute(item, "partial_charge")
    charges = [0.0, -0.2, None, 0.2, 0.3, -0.3]
    item.data["atoms"]["partial_charge"] = charges.copy()
    assert msm.has_attribute(item, "partial_charge")
    actual = msm.get(item, partial_charge=True)
    assert actual == charges
    actual[0] = 1.0
    assert msm.get(item, partial_charge=True, n_atoms=True) == [charges, 6]
    assert msm.get(item, selection=[2, 0, 2], partial_charge=True) == [None, 0.0, None]


def test_editing_a_snapshot_cannot_desynchronize_a_live_view(molsys):
    with ExitStack() as stack:
        view = _source(molsys, VIEW, stack)
        assert msm.convert(view, to_form=VIEW) is view
        snapshot = msm.convert(view)
        assert snapshot is not view.molsys
        msm.set(
            snapshot,
            selection=[1],
            atom_name=["edited"],
            coordinates=puw.quantity(np.zeros((3, 1, 3)), "nm"),
        )
        assert msm.get(snapshot, element="atom", atom_name=True)[1] == "edited"
        with pytest.raises(NotWithThisFormError):
            msm.set(view, selection=[1], atom_name=["bad"])
        for source in (molsys, view):
            assert msm.get(source, element="atom", atom_name=True)[1] == "O1"
            _check_values(
                msm.get(
                    source,
                    coordinates=True,
                    time=True,
                    box=True,
                    output_type="dictionary",
                ),
                list(range(6)),
                [0, 1, 2],
            )


def test_view_without_a_system_has_no_molecular_snapshot():
    module = pytest.importorskip("molsysviewer")
    view = module.View()
    try:
        assert not msm.has_attribute(view, "coordinates")
        with pytest.raises(msm.NotCompatibleConversionError):
            msm.convert(view)
    finally:
        view.close()


def test_graphics_edit_readback_keeps_unrelated_fields_and_rolls_back(molsys):
    item = msm.convert(molsys, to_form=JSON)
    rows = item.data["frames"] = item.data.pop("structures")
    rows[2]["title"] = "control"
    item.data["color"] = "purple"
    other = item.to_dict()
    values = np.arange(12, dtype=float).reshape(2, 2, 3) + 1.0
    msm.set(
        item,
        selection=ATOMS,
        structure_indices=[2, 0],
        atom_id=["011", 8],
        atom_name=["Z", "X"],
        coordinates=puw.quantity(values, "angstrom"),
        time=puw.quantity([500.0, 0.0], "fs"),
        box=puw.quantity(BOX[[1, 2]] * 10, "angstrom"),
    )
    assert (
        item.data["color"] == "purple" and item.data["frames"][2]["title"] == "control"
    )
    assert item.data["frames"][1] == other["frames"][1]
    assert item.data["bonds"] == other["bonds"]
    reopened = ViewerJSON(data=json.loads(item.dumps()))
    for source in (reopened, msm.convert(reopened)):
        assert msm.get(source, element="atom", atom_name=True) == [
            "C1",
            "X",
            "O2",
            "Z",
            "N1",
            "H1",
        ]
        assert msm.get(source, element="atom", atom_id=True) == [
            "007",
            "8",
            "2",
            "011",
            "-1",
            "B",
        ]
        xyz = XYZ.copy()
        xyz[np.ix_([2, 0], ATOMS)] = values / 10
        np.testing.assert_allclose(
            puw.get_value(msm.get(source, coordinates=True), to_unit="nm"), xyz
        )
        np.testing.assert_allclose(
            puw.get_value(msm.get(source, time=True), to_unit="ps"), [0, 3, 0.5]
        )
        np.testing.assert_allclose(
            puw.get_value(msm.get(source, box=True), to_unit="nm"), BOX[[2, 1, 1]]
        )
    before = item.to_dict()
    with pytest.raises(ArgumentError):
        msm.set(
            item,
            selection=[0],
            atom_name="before",
            time=puw.quantity([1.0, np.nan, 1.0], "ps"),
        )
    assert item.data == before
    with pytest.raises(ArgumentError):
        msm.set(item, selection=[0, 0], atom_name="repeated")
    assert item.data == before


def test_optional_columns_are_absent_until_declared():
    item = msm.convert(_labeled_system().structures, to_form=JSON)
    assert list(item.data["structures"][0]) == ["coordinates"]
    for name in ("box", "time", "atom_name", "partial_charge", "formal_charge"):
        assert not msm.has_attribute(item, name)
    recovered = msm.convert(item)
    assert recovered.structures.time is None and recovered.structures.box is None
    assert msm.get(item, time=True) is None
    msm.set(item, time=puw.quantity([0.0], "ps"), box=puw.quantity(BOX[:1], "nm"))
    assert msm.has_attribute(item, "time") and msm.has_attribute(item, "box")
    assert puw.get_value(msm.get(item, time=True), to_unit="ps").tolist() == [0.0]
    msm.set(item, time=None, box=None)
    assert list(item.data["structures"][0]) == ["coordinates"]


@pytest.mark.parametrize(
    "damaged", ["atom_name", "coordinates", "missing_row", "box", "time", "box_shape"]
)
def test_incomplete_axes_never_pad_truncate_or_drop_rows(molsys, damaged):
    item = msm.convert(molsys, to_form=JSON)
    rows = item.data["structures"]
    if damaged == "atom_name":
        item.data["atoms"]["atom_name"].pop()
    elif damaged == "missing_row":
        rows[0].pop("coordinates")
    elif damaged == "box_shape":
        rows[1]["box"]["v2"].pop()
    elif damaged == "coordinates":
        rows[0][damaged].append([0.0, 0.0, 0.0])
    else:
        rows[1].pop(damaged)
    before = item.to_dict()
    with pytest.raises(FormatError):
        msm.convert(item)
    assert item.data == before


@pytest.mark.parametrize("source,target", sorted(EDGES))
def test_invalid_graphics_index_rejected_before_conversion(molsys, source, target):
    if VIEW in (source, target):
        pytest.importorskip("molsysviewer")
    with ExitStack() as stack:
        item = _source(molsys, source, stack)
        module = _dict_modules[source]
        direct = load_converter(module, module._convert_to[target])
        for atoms in ([True], [6]):
            with pytest.raises(ArgumentError):
                direct(item, atom_indices=atoms)
            with pytest.raises(ArgumentError):
                msm.convert(item, to_form=target, selection=atoms)


def test_native_graphics_losses_and_bounded_receipts(molsys, tmp_path):
    recorda = pytest.importorskip("recorda")
    msm.set(
        molsys,
        occupancy=np.ones((3, 6)),
        b_factor=puw.quantity(np.ones((3, 6)), "nm**2"),
    )
    path = tmp_path / "graphics"
    with recorda.session("graphics", path=path):
        (item, report), view = msm.convert(
            molsys,
            to_form=JSON,
            selection=ATOMS,
            structure_indices=ROWS,
            return_report=True,
            return_recorda=True,
        )
        with pytest.raises(msm.NotCompatibleConversionError) as strict:
            msm.convert(
                molsys.structures, to_form=JSON, strict=True, return_recorda=True
            )
    assert report.is_lossy and not report.is_exhaustive
    fields = {issue.attribute for issue in report.issues}
    assert {"occupancy", "b_factor", "molecule_index"} <= fields
    assert not fields.intersection({"atom_name", "atom_id", "time", "box", "atom_type"})
    assert msm.get(item, n_atoms=True) == 2
    out = recorda.inspect_operation(path, view.operation_id).operations[0]["outputs"]
    assert out["graphics_preflight"]["fields"] == sorted(fields)
    assert out["conversion_path"][-1]["graphics_projection"] == dict(
        n_atoms=2, n_bonds=0, n_structures=3
    )
    oid = re.search(r"operation_id=([0-9a-f-]+)", str(strict.value.__notes__))[1]
    refused = recorda.inspect_operation(path, oid).operations[0]["outputs"]["rejection"]
    assert refused["reason"] == "strict_loss" and refused["fields"] == [
        "b_factor",
        "occupancy",
    ]


def test_real_caffeine_bonds_follow_the_selected_graph():
    molsys = msm.convert(msm.systems["caffeine"]["caffeine.sdf"])
    assert msm.get(molsys, n_atoms=True, n_bonds=True) == [24, 25]
    for source in (molsys, molsys.topology, molsys.structures):
        result = msm.convert(source, to_form=JSON, selection=[1, 0])
        assert msm.get(result, n_atoms=True) == 2
        if source is molsys:
            assert result.data["bonds"]["atom_pairs"] == [[0, 1]]
            assert msm.get(msm.convert(result), n_bonds=True) == 1
        else:
            assert result.data["bonds"]["atom_pairs"] == []


def test_row_getters_distinguish_an_empty_request_from_absent_storage(molsys):
    item = msm.convert(molsys, to_form=JSON)
    for name, shape in [("time", (0,)), ("box", (0, 3, 3)), ("coordinates", (0, 6, 3))]:
        actual = msm.get(item, structure_indices=[], **{name: True})
        assert actual.shape == shape
    assert msm.get(
        item, selection=[], structure_indices=[0, 2], coordinates=True
    ).shape == (2, 0, 3)
    selected = msm.get(
        item, element="atom", selection=ATOMS, structure_indices=ROWS, coordinates=True
    )
    np.testing.assert_allclose(
        puw.get_value(selected, to_unit="nm"), XYZ[ROWS][:, ATOMS]
    )
    row = item.data["structures"][1]
    row["box"] = {
        "length_v0": 2.0,
        "length_v1": 3.0,
        "length_v2": 4.0,
        "angle_v1_v2": np.pi / 2,
        "angle_v0_v2": np.pi / 2,
        "angle_v0_v1": np.pi / 2,
    }
    for source in (item, msm.convert(item)):
        received = msm.get(source, structure_indices=[1], box=True)
        np.testing.assert_allclose(
            puw.get_value(received, to_unit="nm"), np.diag([2.0, 3.0, 4.0])[None]
        )


def test_graphics_inventory_does_not_decode_unrelated_bond_sets(molsys):
    item = msm.convert(molsys, to_form=JSON)
    item.data["bonds"] = {"sets": [{"atom_pairs": [[0, 1]]}, {"atom_pairs": [[1, 2]]}]}
    assert msm.get(
        item,
        element="atom",
        selection=[0, 2],
        atom_name=True,
        atom_id=True,
        atom_type=True,
        output_type="dictionary",
    ) == dict(atom_name=["C1", "O2"], atom_id=["007", "2"], atom_type=["C", "O"])
    with pytest.raises(FormatError):
        msm.convert(item)


def test_disabled_axes_cannot_return_a_whole_graph(molsys):
    for source in (molsys, molsys.structures, msm.convert(molsys, to_form=JSON)):
        for options in (dict(selection=None), dict(structure_indices=None)):
            with pytest.raises(ArgumentError):
                msm.convert(source, to_form=JSON, **options)


def test_coordinate_only_and_sparse_atom_columns_supply_the_axis():
    item = ViewerJSON(data={"structures": [dict(coordinates=XYZ[0].tolist())]})
    assert msm.get(item, n_atoms=True) == 6
    assert msm.get(msm.convert(item), n_atoms=True) == 6
    item.data["atoms"] = {
        "atom_id": [],
        "element_symbol": ["C", "O", "O", "H", "N", "H"],
    }
    assert (
        msm.get(item, element="atom", atom_type=True)
        == item.data["atoms"]["element_symbol"]
    )


@pytest.mark.parametrize("target", [JSON, VIEW])
def test_state_inventory_and_selected_charges_have_distinct_owners(molsys, target):
    if target == VIEW:
        pytest.importorskip("molsysviewer")
    msm.set(
        molsys,
        partial_charge=puw.quantity(np.array([0.2, 0.3, -0.1, -0.2, -0.3, 0.1]), "e"),
    )
    msm.set(molsys, formal_charge=[1, -1, 0, 0, 0, 0])
    molsys.chemical_states.append_state()
    result, report = msm.convert(
        molsys, to_form=target, selection=ATOMS, return_report=True
    )
    with ExitStack() as stack:
        if target == VIEW:
            stack.callback(result.close)
        fields = {issue.attribute for issue in report.issues}
        assert "partial_charge" not in fields and "formal_charge" not in fields
        assert ("chemical_state_index" in fields) == (target == JSON)
        read = msm.get(
            result,
            element="atom",
            partial_charge=True,
            formal_charge=True,
            output_type="dictionary",
        )
        np.testing.assert_allclose(read["partial_charge"], [0.3, -0.2])
        assert read["formal_charge"] == [-1, 0]
        assert msm.convert(result).chemical_states.n_chemical_states == (
            1 if target == JSON else 2
        )
    assert molsys.chemical_states.n_chemical_states == 2


def test_graphics_iterator_snapshot_survives_subsequent_edits(molsys):
    item = msm.convert(molsys, to_form=JSON)
    labels = msm.Iterator(item, selection=[1, 3], atom_name=True, chunk=2)
    positions = msm.Iterator(item, structure_indices=[2, 0], coordinates=True, chunk=2)
    msm.set(
        item,
        selection=[1],
        atom_name=["later"],
        coordinates=puw.quantity(np.zeros((3, 1, 3)), "nm"),
    )
    assert next(labels) == ["O1", "H2"]
    np.testing.assert_allclose(
        puw.get_value(next(positions), to_unit="nm"), XYZ[[2, 0]]
    )
    assert msm.get(item, element="atom", atom_name=True)[1] == "later"


def test_recorda_identifies_the_edited_graphics_owner(molsys, tmp_path, monkeypatch):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    original = msm.get(molsys, element="atom", atom_name=True)
    payload = msm.convert(molsys, to_form=JSON)
    result, view = msm.set(
        payload, selection=[1], atom_name=["ZZ"], return_recorda=True
    )
    assert result is None
    assert msm.get(payload, element="atom", atom_name=True)[1] == "ZZ"
    assert msm.get(molsys, element="atom", atom_name=True) == original
    saved = recorda.inspect_operation(view.journal_path, view.operation_id)
    assert saved.status == "succeeded"
    (edit,) = [op for op in saved.operations if op["name"] == "molsysmt.set"]
    assert edit["outputs"]["selected_elements"] == {"atom": [1]}
    assert edit["outputs"]["assignments"]["fields"] == {
        "atom_name": {"form": JSON, "element": "atom"}
    }
