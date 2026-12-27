"""Check the OpenMM inventory at the provider and after native import."""

import numpy as np
import pytest

import molsysmt as msm

app = pytest.importorskip("openmm.app")


def _topology(names=("POT", "CLA"), atoms=("K", "CL"), symbols=("K", "Cl")):
    source = app.Topology()
    chain = source.addChain("S")
    for i, (name, atom, symbol) in enumerate(zip(names, atoms, symbols, strict=True)):
        group = source.addResidue(name, chain, id=f"g{i}")
        element = app.element.get_by_symbol(symbol) if symbol else None
        source.addAtom(atom, element, group, id=f"a{i}")
    return source


@pytest.mark.parametrize("names", [("POT", "CLA"), ("K", "CL")])
@pytest.mark.parametrize("atoms", [("POT", "CLA"), ("K", "CL")])
def test_ion_inventory_preserves_source_labels_and_elements(names, atoms):
    source = _topology(names, atoms)
    model = msm.convert(source, to_form="molsysmt.MolSys")
    topology = msm.convert(source, to_form="molsysmt.Topology", get_missing_bonds=False)
    for item in (source, topology, model):
        assert msm.get(item, n_ions=True) == 2
        for field, expected in {
            "atom_name": list(atoms),
            "atom_id": ["a0", "a1"],
            "atom_type": ["K", "Cl"],
            "group_name": list(names),
            "group_type": ["ion", "ion"],
            "group_id": ["g0", "g1"],
            "molecule_type": ["ion", "ion"],
        }.items():
            assert msm.get(item, element="atom", **{field: True}) == expected
        assert (
            msm.get(item, element="group", selection=[1, 0, 1], group_type=True)
            == ["ion"] * 3
        )
    assert not msm.has_attribute(model, "formal_charge")
    assert all(getattr(atom, "formalCharge", None) is None for atom in source.atoms())


@pytest.mark.parametrize(
    "variant", ["wrong_element", "unknown_element", "bonded", "multiple"]
)
def test_ion_alias_needs_isolated_matching_atom_before_selection(variant):
    symbols = {"wrong_element": ("Cl", "K"), "unknown_element": (None, None)}.get(
        variant, ("K", "Cl")
    )
    source = _topology(symbols=symbols)
    if variant == "bonded":
        source.addBond(*source.atoms())
    if variant == "multiple":
        source.addAtom("other", app.element.carbon, list(source.residues())[-1])
    atom = 1 if variant == "multiple" else 0
    assert msm.get(source, element="atom", selection=[atom], group_type=True) != ["ion"]
    selected = msm.convert(
        source, selection=[atom], to_form="molsysmt.MolSys", get_missing_bonds=False
    )
    assert msm.get(selected, n_ions=True) == 0
    assert msm.get(selected, element="atom", group_type=True) == msm.get(
        source, element="atom", selection=[atom], group_type=True
    )


def test_ion_recorda_counts_only_retained_aliases(tmp_path, monkeypatch):
    pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    source = _topology()
    list(source.residues())[1].insertionCode = "B"
    model, view = msm.convert(
        source, to_form="molsysmt.MolSys", selection=[1, 1], return_recorda=True
    )
    assert msm.get(model, n_ions=True) == 1
    (leg,) = view.operations[0]["outputs"]["conversion_path"]
    assert leg["openmm_native_inventory"] == {
        "n_groups_with_omitted_insertion_codes": 1,
        "isolated_charmm_ions": {"CLA": 1},
    }


def test_openmm_box_edit_is_independent_of_inventory():
    source = _topology()
    box = 2 * np.eye(3)[None, :, :]
    msm.set(source, box=msm.pyunitwizard.quantity(10 * box, "angstrom"))
    np.testing.assert_allclose(
        msm.pyunitwizard.get_value(msm.get(source, box=True), to_unit="nm"), box
    )
    assert msm.get(source, element="group", group_id=True) == ["g0", "g1"]
    msm.set(source, box=None)
    assert source.getPeriodicBoxVectors() is None


@pytest.mark.parametrize("element", ["atom", "group"])
@pytest.mark.parametrize("selection", [[1, 0, 1], [], "all"])
def test_openmm_inventory_iteration(element, selection):
    source = _topology()
    wanted = [0, 1] if selection == "all" else selection
    fields = {element + "_id": True, "group_type": True, "group_name": True}
    cursor = msm.Iterator(
        source,
        element=element,
        selection=selection,
        chunk=2,
        output_type="dictionary",
        **fields,
    )
    list(source.residues())[1].name = "changed"
    rows = list(cursor)
    assert len(rows) == (len(wanted) + 1) // 2
    assert len({id(row) for row in rows}) == len(rows)
    for key, values in {
        element + "_id": ["a0", "a1"] if element == "atom" else ["g0", "g1"],
        "group_type": ["ion", "ion"],
        "group_name": ["POT", "CLA"],
    }.items():
        assert [x for row in rows for x in row[key]] == [values[i] for i in wanted]


def test_openmm_inventory_window_and_ragged_membership():
    source = _topology()
    source.addAtom("other", app.element.carbon, list(source.residues())[-1])
    cursor = msm.Iterator(
        source,
        element="group",
        selection=[1, 0, 1, 1, 0, 0],
        atom_index=True,
        start=1,
        step=2,
        chunk=2,
    )
    assert list(cursor) == [[[0], [1, 2]], [[0]]]


@pytest.mark.parametrize(
    "element,key,selection",
    [
        ("chain", "chain_id", [0, 0]),
        ("molecule", "molecule_type", [1, 0, 1]),
        ("entity", "entity_type", [1, 0, 1]),
    ],
)
def test_openmm_inventory_upper_axes_match_individual_queries(element, key, selection):
    source = _topology()
    options = {key: True}
    expected = [
        msm.get(source, element=element, selection=[i], **options)[0] for i in selection
    ]
    cursor = msm.Iterator(
        source, element=element, selection=selection, chunk=2, **options
    )
    assert [value for part in cursor for value in part] == expected


def test_openmm_ion_charge_is_not_reassigned():
    source = _topology()
    list(source.atoms())[0].formalCharge = 1
    target = msm.convert(source, to_form="molsysmt.MolSys")
    assert msm.get(target, element="atom", formal_charge=True) == [1, None]
