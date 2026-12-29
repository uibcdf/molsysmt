"""Check stored chemistry without requiring stable inventory or coordinates."""

from functools import partial

import pytest

import molsysmt as msm
from molsysmt._private.smonitor import ArgumentError, NotWithThisFormError
from molsysmt.attribute import attributes
from molsysmt.form import _dict_modules, load_converter
from molsysmt.native import Topology
from tests.native import test_chemical_domain_separation as records

FORMS = ("molsysmt.ChemicalStates", "molsysmt.ChemicalStatesDict")
states = records.states
system = records.system


@pytest.fixture(params=FORMS)
def source(states, request):
    wire = msm.convert(states, to_form=FORMS[1])
    # One edge stays inside component 0, one crosses to 2 and 1 has no members.
    first = records._record("cross", [(0, 1), (1, 2)], [0, 0, 2], [0, 0, 0])
    first["component_completeness"] = "partial"
    first["bonds"]["columns"]["bond_order"]["null_mask"][1] = True
    first["bonds"]["columns"]["bond_type"]["null_mask"][0] = True
    wire.data["states"][0] = first
    return msm.convert(wire, to_form=request.param)


@pytest.fixture(params=["method", "public"])
def query(source, request, monkeypatch):
    from molsysmt.native import chemical_states_dict as codec

    def forbidden(*args, **kwargs):
        pytest.fail("A chemical query must stay on its own stored axes")

    monkeypatch.setattr(codec, "_decode_chemical_states", forbidden)
    monkeypatch.setattr(Topology, "__init__", forbidden)
    return source.get if request.param == "method" else partial(msm.get, source)


def test_incidence_respects_membership_order_and_nulls(query):
    expected = {
        "atom_index": [[2], [0, 1], [], [2]],
        "bond_index": [[1], [0, 1], [], [1]],
        "n_bonds": [1, 2, 0, 1],
        "bond_type": [["covalent"], [None, "covalent"], [], ["covalent"]],
        "bond_order": [[None], [1, None], [], [None]],
        "bonded_atoms": [[1, 2], [0, 1, 2], [], [1, 2]],
        "bonded_atom_pairs": [[[1, 2]], [[0, 1], [1, 2]], [], [[1, 2]]],
        "inner_bonded_atom_pairs": [[], [[0, 1]], [], []],
    }
    rows = partial(query, element="component", selection=[2, 0, 1, 2])
    assert rows(output_type="dictionary", **dict.fromkeys(expected, True)) == expected
    for name, values in expected.items():
        assert rows(**{name: True}) == values
    assert query(
        element="component", selection=[], bond_index=True, bond_type=True
    ) == [[], []]


def test_neighbors_keep_external_partners_and_selected_state(query):
    atoms = partial(query, element="atom", selection=[2, 1, 2], bonded_atoms=True)
    assert atoms() == [[1], [0, 2], [1]]
    assert atoms(chemical_state=1) == [[], [0], []]
    assert query(element="system", bonded_atoms=True, chemical_state=1) == [0, 1]
    assert query(element="system", bonded_atoms=True) == [0, 1, 2]
    assert query(
        element="component", chemical_state=1, mask=[1], bonded_atoms=True
    ) == [[]]
    with pytest.raises(ArgumentError):
        query(element="component", selection=[2], chemical_state=1, bond_order=True)
    assert query(reference_chemical_state_index=True) == 0


def test_chemical_forms_own_only_their_declared_axes(source, system):
    adapter = _dict_modules[msm.get_form(source)]
    chemical_axes = {"atom", "bond", "component", "system"}
    for field, definition in attributes.items():
        if adapter.attributes.get(field):
            for element in chemical_axes.intersection(definition["get_from"]):
                assert callable(getattr(adapter, f"get_{field}_from_{element}"))
            for element in set(definition["get_from"]) - chemical_axes:
                with pytest.raises(
                    NotWithThisFormError, match=f"get_{field}_from_{element}"
                ):
                    msm.get(source, element=element, **{field: True})
    combined = msm.convert([system.topology, source], to_form="molsysmt.MolSys")
    assert combined.get(element="component", atom_name=True) == [
        ["C0", "C1"],
        [],
        ["C2"],
    ]


@pytest.mark.parametrize("destination", FORMS)
@pytest.mark.parametrize("direct", [True, False])
def test_conversion_and_state_scoped_writes(source, destination, direct):
    if direct:
        adapter = _dict_modules[msm.get_form(source)]
        convert = load_converter(adapter, adapter._convert_to[destination])
        with pytest.raises(ValueError, match="requires all atom"):
            convert(source, atom_indices=[1])
        copy = convert(source)
    else:
        with pytest.raises(ValueError, match="requires all atom"):
            msm.convert(source, to_form=destination, selection=[1])
        copy = msm.convert(source, to_form=destination)
    assert msm.get_form(copy) == destination
    assert copy is not source
    assert copy.get(element="component", bond_order=True) == [[1, None], [], [None]]
    msm.set(copy, element="bond", chemical_state=1, bond_order=3)
    assert copy.get(element="component", chemical_state=1, bond_order=True) == [[3], []]
    assert source.get(element="bond", chemical_state=1, bond_order=True) == [1]
    with pytest.raises(ArgumentError):
        msm.set(copy, element="bond", bond_order=[2, 256])
    assert copy.get(element="bond", bond_order=True) == [1, None]
    assert copy.get(reference_chemical_state_index=True) == 0


def test_nonzero_reference_and_missing_membership(states):
    wire = msm.convert(states, to_form=FORMS[1])
    wire.data["reference_chemical_state_index"] = 1
    msm.set(wire, selection=[1], component_index=None)
    for item in (wire, msm.convert(wire, to_form=FORMS[0])):
        assert list(msm.Iterator(item, element="bond", bond_index=True)) == [[0]]
        assert item.get(element="atom", component_index=True) == [0, None, 1]
        assert item.get(
            element="component",
            bond_index=True,
            n_bonds=True,
            inner_bonded_atom_pairs=True,
        ) == [[[0], []], [1, 0], [[], []]]
        assert item.get(element="component", n_bonds=True) == [1, 0]
        assert item.get(chemical_state=0, element="system", n_bonds=True) == 2
        assert item.get(reference_chemical_state_index=True) == 1


@pytest.mark.parametrize("form", FORMS)
def test_empty_graph_has_zero_bonds_and_one_empty_list_per_atom(form):
    states = msm.ChemicalStates(n_atoms=3)
    states.append_state()
    item = msm.convert(states, to_form=form)
    assert item.get(element="system", bonded_atoms=True) == []
    assert item.get(element="atom", bonded_atoms=True) == [[], [], []]
    assert list(msm.Iterator(item, element="bond", bond_index=True)) == []


@pytest.mark.parametrize("direct", [True, False])
def test_component_chunks_keep_empty_rows_and_do_not_decode(
    source, direct, monkeypatch
):
    from molsysmt.native import chemical_states_dict as codec

    def forbidden(*args, **kwargs):
        pytest.fail("A chemical cursor must not rebuild its input")

    factory = (
        _dict_modules[msm.get_form(source)].TopologyIterator if direct else msm.Iterator
    )
    monkeypatch.setattr(codec, "_decode_chemical_states", forbidden)
    monkeypatch.setattr(Topology, "__init__", forbidden)
    selected = {"indices" if direct else "selection": [2, 0, 0, 1, 0, 2]}
    iterator = factory(
        source,
        element="component",
        start=1,
        step=2,
        chunk=2,
        component_index=True,
        bond_index=True,
        inner_bonded_atom_pairs=True,
        output_type="dictionary",
        **selected,
    )
    assert list(iterator) == [
        {
            "component_index": [0, 1],
            "bond_index": [[0, 1], []],
            "inner_bonded_atom_pairs": [[[0, 1]], []],
        },
        {"component_index": [2], "bond_index": [[1]], "inner_bonded_atom_pairs": [[]]},
    ]


def test_atom_and_bond_cursors_are_snapshots(source):
    assert list(
        msm.Iterator(
            source,
            selection=[2, 1, 2],
            atom_index=True,
            bonded_atoms=True,
            chunk=2,
        )
    ) == [[[2, 1], [[1], [0, 2]]], [[2], [[1]]]]
    cursor = msm.Iterator(
        source,
        element="bond",
        selection=[1, 0, 1],
        chunk=2,
        index=True,
        bonded_atom_pairs=True,
        bond_order=True,
        output_type="dictionary",
    )
    msm.set(source, element="bond", selection=[1], bond_order=2)
    assert list(cursor) == [
        {
            "bond_index": [1, 0],
            "bonded_atom_pairs": [[1, 2], [0, 1]],
            "bond_order": [None, 1],
        },
        {"bond_index": [1], "bonded_atom_pairs": [[1, 2]], "bond_order": [None]},
    ]
    assert list(msm.Iterator(source, element="bond", bond_order=True, chunk=2)) == [
        [1, 2]
    ]
    assert list(msm.Iterator(source, selection=[], bonded_atoms=True)) == []


def test_molsys_has_the_same_bond_axis(system):
    assert list(
        msm.Iterator(
            system,
            element="bond",
            selection=[1, 0],
            bond_index=True,
            bonded_atom_pairs=True,
            chunk=2,
        )
    ) == [[[1, 0], [[1, 2], [0, 1]]]]


@pytest.mark.parametrize(
    "element,flags",
    [
        ("atom", {"selection": [0, 1], "bonded_atom_pairs": True}),
        ("atom", {"inner_bonded_atom_pairs": True}),
        ("bond", {"bonded_atoms": True}),
        ("bond", {"chemical_state_id": True}),
        ("component", {"n_components": True}),
        ("atom", {"atom_index": True, "structure_indices": [0]}),
        ("component", {"atom_index": True, "coordinates": True}),
    ],
)
def test_aggregate_or_foreign_axis_cannot_supply_rows(source, element, flags):
    with pytest.raises(NotWithThisFormError):
        msm.Iterator(source, element=element, **flags)


def test_iterator_flags_and_positions_remain_validated(source):
    with pytest.raises(ArgumentError):
        msm.Iterator(source, element="bond", bond_order=2)
    with pytest.raises(ArgumentError):
        msm.Iterator(source, element="bond", selection=[2], bond_index=True)
