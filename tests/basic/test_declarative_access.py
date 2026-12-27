"""Verify YAML and dictionary reads, writes and cursor lifetimes independently."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import NotWithThisFormError
from tests.conversion_truth.test_declared_yaml_edges import KINDS, ROWS, XYZ, _original


def _with_observations(name):
    native = _original(name)
    if name != "Topology":
        geometry = native.structures if name == "MolSys" else native
        geometry.velocities = puw.quantity(XYZ + 10, "nm/ps")
        geometry.occupancy = np.arange(12).reshape(3, 4) / 12
        geometry.b_factor = puw.quantity(np.arange(12).reshape(3, 4) / 10, "nm**2")
    return native


@pytest.fixture(params=["document", "dictionary"])
def source(request, tmp_path):
    def make(name):
        native = _with_observations(name)
        if request.param == "document":
            pytest.importorskip("yaml")
            path = tmp_path / f"{name}.yaml"
            msm.convert(
                native, to_form=f"file:{KINDS[name]}_yaml", output_filename=path
            )
            return path
        return msm.convert(native, to_form=f"molsysmt.{name}Dict")

    return make


@pytest.mark.parametrize("name", ["MolSys", "Topology"])
def test_query_and_traverse_inventory(source, name):
    item = source(name)
    fields = dict(
        atom_index=True,
        atom_name=True,
        atom_id=True,
        group_index=True,
        chain_index=True,
    )
    expected = {
        "atom_index": [3, 0, 3],
        "atom_name": ["H", "N", "H"],
        "atom_id": ["3", "0", "3"],
        "chain_index": [1, 0, 1],
        "group_index": [1, 0, 1],
    }
    assert (
        msm.get(
            item,
            element="atom",
            selection=[3, 0, 3],
            output_type="dictionary",
            **fields,
        )
        == expected
    )
    chunks = list(
        msm.Iterator(
            item, selection=[3, 0, 3], chunk=2, output_type="dictionary", **fields
        )
    )
    assert chunks == [
        {k: v[:2] for k, v in expected.items()},
        {k: v[2:] for k, v in expected.items()},
    ]
    assert list(msm.Iterator(item, element="group", group_name=True, chunk=1)) == [
        ["ALA"],
        ["HOH"],
    ]
    if name == "Topology":
        with pytest.raises(NotWithThisFormError):
            msm.Iterator(item, coordinates=True)
        assert not msm.has_attribute(item, "bond_order")
        assert not msm.has_attribute(item, "coordinates")
    else:
        assert msm.get(item, element="bond", bond_type=True) == ["covalent"]
        assert msm.get(item, element="bond", bond_order=True) == [1]


@pytest.mark.parametrize("name", ["MolSys", "Structures"])
def test_queries_and_iteration_preserve_labels_units_and_row_lifetimes(source, name):
    item = source(name)
    options = dict(selection=[3, 1], structure_indices=ROWS, output_type="dictionary")
    fields = dict(
        coordinates=True,
        velocities=True,
        b_factor=True,
        occupancy=True,
        structure_index=True,
        structure_id=True,
        time=True,
        temperature=True,
        potential_energy=True,
        kinetic_energy=True,
        total_energy=True,
    )
    values = msm.get(item, **options, **fields)
    chunks = list(msm.Iterator(item, chunk=3, **options, **fields))
    assert len(chunks) == 2 and chunks[0] is not chunks[1]
    for result, rows in [(values, ROWS), (chunks[0], ROWS[:3]), (chunks[1], ROWS[3:])]:
        assert list(result["structure_id"]) == list(map(str, rows))
        assert list(result["structure_index"]) == rows
        obs = np.arange(12).reshape(3, 4)[rows][:, [3, 1]]
        np.testing.assert_allclose(result["occupancy"], obs / 12)
        for attr, unit, expected in [
            ("coordinates", "nm", XYZ[rows][:, [3, 1]]),
            ("velocities", "nm/ps", XYZ[rows][:, [3, 1]] + 10),
            ("b_factor", "nm**2", obs / 10),
            ("temperature", "K", np.array(rows) + 298),
            ("time", "ps", np.array(rows) * 0.25),
            ("potential_energy", "kJ/mol", np.array(rows) - 12),
            ("kinetic_energy", "kJ/mol", np.array(rows) + 3),
            ("total_energy", "kJ/mol", np.array(rows) * 2 - 9),
        ]:
            np.testing.assert_allclose(
                puw.get_value(result[attr], to_unit=unit), expected, err_msg=attr
            )
    assert list(msm.Iterator(item, structure_indices=[], coordinates=True)) == []
    assert list(msm.Iterator(item, selection=[2, 1, 2], chunk=2, atom_index=True)) == [
        [2, 1],
        [2],
    ]
    assert list(
        msm.Iterator(
            item, structure_indices=ROWS, structure_index=True, start=1, step=2, chunk=3
        )
    ) == [[0, 1]]
    systems = list(
        msm.Iterator(item, selection=[1, 3], structure_indices=ROWS, chunk=3)
    )
    assert [msm.get(sys, n_structures=True) for sys in systems] == [3, 1]
    np.testing.assert_allclose(
        puw.get_value(msm.get(systems[-1], coordinates=True), to_unit="nm"),
        XYZ[[1]][:, [1, 3]],
    )


@pytest.mark.parametrize("name", ["MolSys", "Structures"])
def test_cursor_reads_document_once_and_reopens_replacement(
    tmp_path, name, monkeypatch
):
    yaml = pytest.importorskip("yaml")
    path = tmp_path / "cursor.yaml"
    form = "file:" + KINDS[name] + "_yaml"
    native = _original(name)
    msm.convert(native, to_form=form, output_filename=path)
    load = yaml.safe_load
    calls = []

    def observe(stream):
        calls.append(stream.name)
        return load(stream)

    monkeypatch.setattr(yaml, "safe_load", observe)
    it = msm.Iterator(
        path, structure_indices=ROWS, chunk=2, coordinates=True, time=True
    )
    assert len(calls) == 1
    before = path.read_bytes()
    with pytest.raises(NotWithThisFormError):
        msm.set(
            path,
            selection=[1],
            structure_indices=[0],
            coordinates=puw.quantity(np.zeros((1, 1, 3)), "nm"),
        )
    assert path.read_bytes() == before
    path.write_text("# changed\n")
    chunks = list(it)
    np.testing.assert_array_equal(
        puw.get_value(chunks[0][0], to_unit="nm"), XYZ[ROWS[:2]]
    )
    msm.convert(native, to_form=form, output_filename=path, structure_indices=[1])
    np.testing.assert_array_equal(
        puw.get_value(next(msm.Iterator(path, coordinates=True)), to_unit="nm"),
        XYZ[[1]],
    )


@pytest.mark.parametrize("name", ["Topology", "MolSys"])
def test_typed_dictionary_label_edits_and_failed_batch(name, tmp_path):
    pytest.importorskip("yaml")
    obj = _original(name)
    d = msm.convert(obj, to_form=f"molsysmt.{name}Dict")
    msm.set(
        d, element="atom", selection=[3, 0], atom_id=[123, 456], atom_name=["H1", "N1"]
    )
    assert msm.get(d, element="atom", atom_id=True) == ["456", "1", "2", "123"]
    assert msm.get(obj, element="atom", atom_name=True) == ["N", "CA", "O", "H"]
    before = d.to_dict()
    with pytest.raises(NotWithThisFormError):
        msm.set(
            d, element="atom", selection=[0], atom_name=["changed"], bioassembly=None
        )
    assert d.data == before
    path = tmp_path / "edited.yaml"
    msm.convert(d, to_form="file:" + KINDS[name] + "_yaml", output_filename=path)
    assert msm.get(path, element="atom", atom_name=True) == ["N1", "CA", "O", "H1"]
    before = path.read_bytes()
    with pytest.raises(NotWithThisFormError):
        msm.set(path, element="atom", atom_name=["a"] * 4)
    assert path.read_bytes() == before


def test_explicit_state_dictionary_edit_and_recorda(tmp_path, monkeypatch):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "private"))
    original = _original("MolSys")
    d = msm.convert(original, to_form="molsysmt.MolSysDict")
    result, view = msm.set(
        d, selection=[1], chemical_state=0, formal_charge=[-1], return_recorda=True
    )
    assert result is None
    assert msm.get(d, element="atom", chemical_state=0, formal_charge=True)[1] == -1
    assert msm.get(original, element="atom", formal_charge=True) is None
    reopened = recorda.inspect_operation(view.journal_path, view.operation_id)
    assert reopened.status == "succeeded"
    op = next(op for op in reopened.operations if op["name"] == "molsysmt.set")
    assert op["outputs"]["selected_elements"] == {"atom": [1]}
    assert op["outputs"]["dictionary_edit"]["published"] is True
    assert op["outputs"]["assignments"]["chemical_state"] == 0


@pytest.mark.parametrize("name", ["MolSys", "Structures"])
def test_selected_structural_edits_and_readback(tmp_path, name):
    pytest.importorskip("yaml")
    d = msm.convert(_original(name), to_form=f"molsysmt.{name}Dict")
    msm.set(
        d,
        selection=[3, 0],
        structure_indices=[1],
        coordinates=puw.quantity(np.full((1, 2, 3), 12.0), "angstrom"),
        occupancy=np.array([[0.5, 0.75]]),
        b_factor=puw.quantity(np.array([[10.0, 25.0]]), "angstrom**2"),
    )
    path = tmp_path / "edited.yaml"
    msm.convert(d, to_form=f"file:{KINDS[name]}_yaml", output_filename=path)
    expected = XYZ.copy()
    expected[1, [3, 0]] = 1.2
    np.testing.assert_allclose(
        puw.get_value(msm.get(path, coordinates=True), to_unit="nm"), expected
    )
    np.testing.assert_allclose(
        msm.get(path, occupancy=True)[1], [0.75, np.nan, np.nan, 0.5]
    )
    np.testing.assert_allclose(
        puw.get_value(msm.get(path, b_factor=True), to_unit="nm**2")[1],
        [0.25, np.nan, np.nan, 0.1],
    )


@pytest.mark.parametrize("name", ["MolSys", "Structures"])
def test_box_derivatives_and_whole_atom_axis(source, name):
    item = source(name)
    assert list(msm.Iterator(item, atom_index=True, chunk=3)) == [[0, 1, 2], [3]]
    fields = dict(
        box=True, box_lengths=True, box_angles=True, box_volume=True, box_shape=True
    )
    options = dict(output_type="dictionary", structure_indices=ROWS, **fields)
    full = msm.get(item, **options)
    blocks = list(msm.Iterator(item, chunk=3, **options))
    for data, rows in [(full, ROWS), (blocks[0], ROWS[:3]), (blocks[1], ROWS[3:])]:
        side = np.asarray(rows) + 1
        assert data["box_shape"] == "cubic"
        for field, unit, expected in [
            ("box", "nm", np.eye(3)[None] * side[:, None, None]),
            ("box_lengths", "nm", np.tile(side[:, None], (1, 3))),
            ("box_angles", "radians", np.full((len(rows), 3), round(np.pi / 2, 6))),
            ("box_volume", "nm**3", side**3),
        ]:
            np.testing.assert_allclose(
                puw.get_value(data[field], to_unit=unit), expected
            )


def test_topology_and_structures_can_share_a_cursor(source):
    inputs = [source("Topology"), source("Structures")]
    it = msm.Iterator(
        inputs, selection='atom_name == "H"', structure_indices=[2, 0], coordinates=True
    )
    np.testing.assert_allclose(puw.get_value(next(it), to_unit="nm"), XYZ[[2], 3:4])
    np.testing.assert_allclose(puw.get_value(next(it), to_unit="nm"), XYZ[[0], 3:4])
    with pytest.raises(StopIteration):
        next(it)


def test_direct_dictionary_cursor_does_not_alias_rows():
    from molsysmt._private.smonitor import ArgumentError
    from molsysmt.form.molsysmt_StructuresDict import StructuresIterator

    d = {"coordinates": puw.quantity(XYZ.copy(), "nm")}
    for stride in [{"interval": 2}, {"step": 2}]:
        it = StructuresIterator(
            d,
            atom_indices=[1, 0],
            structure_indices="all",
            coordinates=True,
            output_type="dictionary",
            **stride,
        )
        chunks = list(it)
        assert len(chunks) == 2
        for chunk, i in zip(chunks, [0, 2]):
            np.testing.assert_allclose(
                puw.get_value(chunk["coordinates"], to_unit="nm"), XYZ[[i]][:, [1, 0]]
            )
    with pytest.raises(ArgumentError):
        StructuresIterator(d, interval=2, step=3, coordinates=True)
    with pytest.raises(ArgumentError):
        StructuresIterator(d, interval=0, coordinates=True)


@pytest.mark.parametrize("field", ["velocities", "b_factor", "occupancy"])
def test_coordinates_are_optional_for_atom_and_structure_counts(field):
    d = {
        field: {
            "velocities": puw.quantity(XYZ, "nm/ps"),
            "b_factor": puw.quantity(XYZ[:, :, 0], "nm**2"),
            "occupancy": np.full((3, 4), 0.75),
        }[field],
        "coordinates": None,
    }
    assert not msm.has_attribute(d, "coordinates")
    assert msm.has_attribute(d, "atom_index") and msm.has_attribute(
        d, "structure_index"
    )
    assert msm.get(d, n_atoms=True) == 4
    native = msm.convert(d, to_form="molsysmt.Structures")
    assert msm.has_attribute(native, "atom_index")
    assert msm.get(native, element="atom", atom_index=True) == [0, 1, 2, 3]
    assert msm.get(d, n_structures=True) == 3
    values = list(
        msm.Iterator(
            d, chunk=2, selection=[0, 2], structure_indices=ROWS, **{field: True}
        )
    )
    assert [v.shape[:2] for v in values] == [(2, 2), (2, 2)]


def test_dictionary_structural_setters_preserve_units_and_reject_misalignment():
    from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError

    d = {
        "coordinates": puw.quantity(XYZ.copy(), "nm"),
        "structure_id": ["0", "1", "2"],
        "time": puw.quantity(np.arange(3), "fs"),
        "box": puw.quantity(np.tile(np.eye(3), (3, 1, 1)), "angstrom"),
        "velocities": puw.quantity(np.zeros_like(XYZ, dtype=int), "nm/ps"),
    }
    msm.set(
        d,
        structure_indices=[2, 0],
        structure_id=[900, 100],
        time=puw.quantity([0.0035, 0.025], "ps"),
        box=puw.quantity(np.array([np.eye(3) * 2, np.eye(3) * 3]), "nm"),
    )
    msm.set(
        d,
        selection=[3, 1],
        structure_indices=[0, 1],
        velocities=puw.quantity(np.ones((2, 2, 3)), "angstrom/ps"),
    )
    assert list(msm.get(d, structure_id=True)) == ["100", "1", "900"]
    np.testing.assert_allclose(
        puw.get_value(d["box"]), np.eye(3)[None] * np.array([30, 1, 20])[:, None, None]
    )
    np.testing.assert_allclose(puw.get_value(d["time"]), [25, 1, 3.5])
    expected = np.zeros_like(XYZ)
    expected[:2, [3, 1]] = 0.1
    np.testing.assert_allclose(
        puw.get_value(msm.get(d, velocities=True), to_unit="nm/ps"), expected
    )
    with pytest.raises(StructuralInconsistencyError):
        msm.set(d, coordinates=puw.quantity(XYZ[:, 0:1], "nm"))
    with pytest.raises(ArgumentError):
        msm.set(d, structure_indices=[1], box=None)
    np.testing.assert_array_equal(puw.get_value(d["coordinates"]), XYZ)
    msm.set(d, velocities=None)
    assert not msm.has_attribute(d, "velocities")


@pytest.mark.parametrize("state", [0, "structure"])
def test_file_state_edit_cannot_succeed_on_a_temporary_owner(tmp_path, state):
    from molsysmt._private.smonitor import ArgumentError

    path = tmp_path / "test.h5msm"
    msm.convert(_original("MolSys"), to_form="file:h5msm", output_filename=path)
    before = path.read_bytes()
    with pytest.raises(ArgumentError, match="chemical_state"):
        msm.set(path, chemical_state=state, selection=[0], formal_charge=[1])
    assert before == path.read_bytes()
    in_memory = msm.convert(path, to_form="molsysmt.MolSys")
    msm.set(in_memory, chemical_state=state, selection=[0], formal_charge=[1])
    assert (
        msm.get(in_memory, element="atom", chemical_state=0, formal_charge=True)[0] == 1
    )
    assert before == path.read_bytes()


@pytest.mark.parametrize("name", list(KINDS))
def test_present_getters_match_the_native_domain(source, name):
    """Cover present fields at their natural level, independently of adapter routing."""
    item = source(name)
    reference = _with_observations(name)
    native = set(msm.get_attributes(reference))
    declared = set(msm.get_attributes(item, include_none=True))
    present = set(msm.get_attributes(item))
    assert present == native.intersection(declared)
    required = {"n_atoms", "atom_index"}
    if name != "Topology":
        required.update(
            (
                "coordinates",
                "temperature",
                "b_factor",
                "occupancy",
                "total_energy",
                "box_angles",
            )
        )
    if name != "Structures":
        required.update(
            ("group_id", "chain_index", "molecule_name", "atom_name", "entity_id")
        )
    if name == "MolSys":
        required.update(("bond_order", "bonded_atom_pairs", "component_index"))
    assert required <= present
    groups = {}
    for key in sorted(present):
        prefix, _, field = key.partition("_")
        element = (
            prefix
            if prefix
            in {"atom", "group", "component", "chain", "entity", "molecule", "bond"}
            and field in {"id", "index", "name", "type"}
            else "system"
        )
        groups.setdefault(element, {})[key] = True
    for element, fields in groups.items():
        options = dict(element=element, output_type="dictionary", **fields)
        expected = msm.get(reference, **options)
        observed = msm.get(item, **options)
        assert expected.keys() == observed.keys() == fields.keys()
        for key, value in expected.items():
            if puw.is_quantity(value):
                np.testing.assert_allclose(
                    puw.get_value(observed[key], to_unit=puw.get_unit(value)),
                    puw.get_value(value),
                    equal_nan=True,
                    err_msg=key,
                )
            else:
                np.testing.assert_equal(observed[key], value, err_msg=key)


@pytest.mark.parametrize("factory", [msm.MolSysDict, msm.TopologyDict])
def test_legacy_inventory_can_be_queried_and_refuses_implicit_schema_upgrade(factory):
    atom = {"atom_id": "001", "atom_name": "CA", "atom_type": "C"}
    topology = {"atoms": [atom]}
    source = factory(
        data={"topology": topology} if factory is msm.MolSysDict else topology
    )
    before = source.to_dict()
    assert msm.get(source, element="atom", atom_id=True) == ["001"]
    with pytest.raises(NotWithThisFormError, match="legacy"):
        msm.set(source, element="atom", atom_id=["123"])
    assert source.to_dict() == before


def test_typed_dictionary_rejects_unrepresentable_mechanics_before_publication():
    source = msm.convert(_original("MolSys"), to_form="molsysmt.MolSysDict")
    before = source.to_dict()
    with pytest.raises(NotWithThisFormError, match="partial_charge"):
        msm.set(
            source, element="atom", selection=[2], atom_id=[600], partial_charge=[0.45]
        )
    assert source.to_dict() == before


def test_cursor_detaches_typed_coordinates_from_later_source_changes():
    item = {"coordinates": puw.quantity(XYZ.copy(), "nm")}
    old = msm.Iterator(molecular_system=item, coordinates=True, chunk=2)
    puw.get_value(item["coordinates"])[:] = 0
    np.testing.assert_array_equal(puw.get_value(next(old), to_unit="nm"), XYZ[:2])
    np.testing.assert_array_equal(
        puw.get_value(next(msm.Iterator(item, coordinates=True)), to_unit="nm"), 0.0
    )
