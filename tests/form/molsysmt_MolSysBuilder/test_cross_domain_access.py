"""Check both directions of the stable inventory and component join."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import NotWithThisFormError
from tests.native import test_chemical_domain_separation as fixtures

states = fixtures.states


def _forbid_build(*args, **kwargs):
    pytest.fail("a field query attempted to finalize the builder")


def test_nonreference_components_use_stable_source_rows(
    molsys_builder_complete, states
):
    system = molsys_builder_complete.build()
    system.chemical_states = states
    for item in (system, msm.MolSysBuilder(system)):
        assert msm.get(
            item,
            element="component",
            chemical_state=1,
            atom_name=True,
            molecule_index=True,
        ) == [[["N", "CA"], ["O"]], [0, 1]]
        assert msm.get(item, element="chain", chemical_state=1, component_id=True) == [
            ["split-0", "split-1"]
        ]
        assert msm.get(item, element="chain", component_id=True) == [["path-0"]]
        assert msm.get(
            item, element="component", atom_name=True, molecule_index=True
        ) == [[["N", "CA", "O"]], [[0, 1]]]


def test_pending_builder_reads_do_not_infer_membership(
    molsys_builder_complete, monkeypatch
):
    builder = molsys_builder_complete
    monkeypatch.setattr(msm.MolSysBuilder, "build", _forbid_build)
    assert msm.get(builder, element="atom", bonded_atoms=True) == [[1], [0], []]
    assert msm.get(builder, bonded_atoms=True) == [0, 1]
    assert msm.get(builder, element="component", atom_name=True, n_proteins=True) == [
        [],
        0,
    ]
    assert msm.get(builder, element="entity", component_index=True) == [[], []]
    assert list(msm.Iterator(builder, element="component", group_name=True)) == []
    assert list(msm.Iterator(builder, element="group", n_components=True, chunk=2)) == [
        [0, 0]
    ]
    snapshots = list(msm.Iterator(builder, coordinates=True, selection=[0, 2]))
    assert len(snapshots) == 1
    np.testing.assert_allclose(
        puw.get_value(snapshots[0], to_unit="nm"), [[[0.0, 0.0, 0.0], [0.2, 0.0, 0.0]]]
    )
    assert msm.get(builder, n_components=True) == 0


@pytest.mark.parametrize("axis", ["group", "molecule", "entity", "chain"])
def test_component_fields_by_parent(molsys_builder_complete, axis):
    builder = msm.MolSysBuilder(molsys_builder_complete.build())
    labels = {
        "component_index": [0, 1],
        "component_id": ["0", "1"],
        "component_name": ["peptide 0", "water"],
        "component_type": ["peptide", "water"],
    }
    expected = {}
    for key, pair in labels.items():
        if axis == "chain":
            expected[key] = [pair]
        elif axis == "group":
            expected[key] = pair
        else:
            expected[key] = [[label] for label in pair]
    expected["n_components"] = [2] if axis == "chain" else [1, 1]
    assert (
        msm.get(
            builder,
            element=axis,
            output_type="dictionary",
            **dict.fromkeys(expected, True),
        )
        == expected
    )


def test_stable_fields_by_component(molsys_builder_complete, monkeypatch):
    builder = msm.MolSysBuilder(molsys_builder_complete.build())
    monkeypatch.setattr(msm.MolSysBuilder, "build", _forbid_build)
    rows = {
        "atom_id": [["0", "1"], ["2"]],
        "atom_name": [["N", "CA"], ["O"]],
        "atom_type": [["N", "C"], ["O"]],
        "group_index": [[0], [1]],
        "group_id": [["0"], ["1"]],
        "group_name": [["ALA"], ["HOH"]],
        "group_type": [["amino acid"], ["water"]],
        "chain_index": [0, 0],
        "chain_id": ["A", "A"],
        "chain_name": ["A", "A"],
        "chain_type": ["system", "system"],
        "molecule_index": [0, 1],
        "molecule_id": ["10", "11"],
        "molecule_name": ["protein 0", "water"],
        "molecule_type": ["protein", "water"],
        "entity_index": [0, 1],
        "entity_id": ["20", "21"],
        "entity_name": ["protein 0", "water"],
        "entity_type": ["protein", "water"],
        "n_chains": [1, 1],
        "n_groups": [1, 1],
        "n_amino_acids": [1, 0],
        "n_waters": [0, 1],
        "n_nucleotides": [0, 0],
        "n_saccharides": [0, 0],
        "n_ions": [0, 0],
        "n_lipids": [0, 0],
        "n_small_molecules": [0, 0],
    }
    totals = {
        "n_entities": 2,
        "n_molecules": 2,
        "n_proteins": 1,
        "n_peptides": 0,
        "n_dnas": 0,
        "n_rnas": 0,
        "n_polysaccharides": 0,
    }
    order = [1, 0, 1]
    expected = {k: [values[i] for i in order] for k, values in rows.items()}
    assert (
        msm.get(
            builder,
            element="component",
            selection=np.array(order),
            output_type="dictionary",
            **dict.fromkeys(rows | totals, True),
        )
        == expected | totals
    )
    assert msm.get(builder, element="component", selection=[1], n_proteins=True) == 0


def test_mixed_and_vacant_component_rows(molsys_builder_complete):
    system = molsys_builder_complete.build()
    # Component zero is empty. Component one spans two stable molecules.
    msm.set(system, element="atom", component_index=[1, None, 1])
    for item in (system, msm.MolSysBuilder(system)):
        assert msm.get(
            item,
            element="component",
            atom_name=True,
            molecule_index=True,
            n_groups=True,
        ) == [[[], ["N", "O"]], [[], [0, 1]], [0, 2]]
        assert msm.get(item, element="component", selection=[0], n_proteins=True) == 0
        assert msm.get(item, element="component", selection=[1], n_proteins=True) == 1
        assert (
            msm.get(item, element="component", selection=[1, 0, 1], n_molecules=True)
            == 2
        )
        assert msm.get(item, element="chain", component_index=True) == [[1]]
        assert msm.get(item, element="chain", component_name=True) == [[None]]


def test_component_iterator_snapshots_stored_labels(molsys_builder_complete):
    builder = msm.MolSysBuilder(molsys_builder_complete.build())
    cursor = msm.Iterator(
        builder,
        element="component",
        selection=[1, 0, 1],
        chunk=2,
        atom_id=True,
        group_name=True,
        output_type="dictionary",
    )
    msm.set(builder, element="atom", selection=[2, 0], atom_id=["O23", "N01"])
    assert msm.get(builder, element="component", atom_id=True) == [
        ["N01", "1"],
        ["O23"],
    ]
    assert list(cursor) == [
        {"atom_id": [["2"], ["0", "1"]], "group_name": [["HOH"], ["ALA"]]},
        {"atom_id": [["2"]], "group_name": [["HOH"]]},
    ]
    with pytest.raises(NotWithThisFormError):
        msm.set(builder, element="group", selection=[0], component_name="label")
    assert msm.get(builder, element="group", component_name=True) == [
        "peptide 0",
        "water",
    ]


@pytest.mark.parametrize(
    "target", ["molsysmt.MolSysBuilder", "molsysmt.MolSysDict", "molsysmt.MolSys"]
)
def test_conversion_selects_both_axes_and_keeps_pending_work(
    molsys_builder_complete, target
):
    source = molsys_builder_complete
    output = msm.convert(
        source, to_form=target, selection=np.array([0, 2]), structure_indices=[0, 0]
    )
    assert msm.get_form(output) == target
    assert msm.get(output, element="atom", atom_name=True) == ["N", "O"]
    np.testing.assert_allclose(
        puw.get_value(msm.get(output, coordinates=True), to_unit="nm"),
        [[[0.0, 0.0, 0.0], [0.2, 0.0, 0.0]]] * 2,
    )
    expected = [0, 1] if target == "molsysmt.MolSys" else [None, None]
    assert msm.get(output, element="atom", component_index=True) == expected
    if target == "molsysmt.MolSysBuilder":
        msm.set(output, element="atom", selection=[0], atom_name="X")
        assert msm.get(output.build(), element="atom", component_index=True) == [0, 1]
    assert msm.get(source, element="atom", atom_name=True) == ["N", "CA", "O"]
    assert msm.get(source, n_structures=True, n_components=True) == [1, 0]


def test_system_iterator_builds_an_independent_result(molsys_builder_complete):
    (system,) = msm.Iterator(molsys_builder_complete)
    assert msm.get_form(system) == "molsysmt.MolSys"
    assert msm.get(system, element="component", atom_name=True) == [["N", "CA"], ["O"]]
    assert msm.get(molsys_builder_complete, n_components=True) == 0


def test_selected_builder_copy_records_consumed_axes(
    molsys_builder_complete, tmp_path, monkeypatch
):
    recorda = pytest.importorskip("recorda")
    if not hasattr(recorda, "call"):
        pytest.skip("Requires Recorda.call")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "private"))
    output, view = msm.convert(
        molsys_builder_complete,
        to_form="molsysmt.MolSysBuilder",
        selection=[0, 2],
        structure_indices=[0, 0],
        return_recorda=True,
    )
    assert msm.get(output, element="atom", atom_name=True) == ["N", "O"]
    assert msm.get(output, n_structures=True, n_components=True) == [2, 0]
    reopened = recorda.inspect_operation(view.journal_path, view.operation_id)
    assert reopened == view
    (entry,) = reopened.operations
    (leg,) = entry["outputs"]["conversion_path"]
    assert leg["source_form"] == leg["target_form"] == "molsysmt.MolSysBuilder"
    assert leg["adapter_indices"] == {
        "atom_indices": [0, 2],
        "structure_indices": [0, 0],
    }


def test_group_free_copy_keeps_atom_molecule_and_entity_axes():
    system = msm.convert("smiles:CCO.COC", to_form="molsysmt.MolSys")
    builder = msm.MolSysBuilder(system)
    selected = msm.convert(builder, to_form="molsysmt.MolSysBuilder", selection=[0, 3])
    for item, length in ((builder, 3), (selected, 1), (selected.build(), 1)):
        assert msm.get(item, n_groups=True) == 0
        parents = [0] * length + [1] * length
        assert msm.get(
            item, element="atom", molecule_index=True, entity_index=True
        ) == [parents, parents]
        for level in ("molecule", "entity"):
            assert msm.get(
                item, element=level, n_atoms=True, group_index=True, n_groups=True
            ) == [[length, length], [[], []], [0, 0]]
        assert msm.get(item, element="chain", n_groups=True) == []


def test_unclassified_groups_and_molecule_type_counts(molsys_builder_complete):
    builder = molsys_builder_complete
    builder.chemical_states.rebuild_components(topology=builder.topology)
    assert msm.get(
        builder, element="component", group_type=True, n_amino_acids=True, n_waters=True
    ) == [[[None], [None]], [0, 0], [0, 0]]
    system = builder.build()
    msm.set(system, element="molecule", molecule_type=["lipid", "small molecule"])
    assert msm.get(
        system, element="component", n_lipids=True, n_small_molecules=True
    ) == [[1, 0], [0, 1]]


def test_vacant_and_repeated_entity_rows(molsys_builder_complete):
    system = molsys_builder_complete.build()
    msm.set(system, element="molecule", selection=[1], entity_index=[0])
    for item in (system, msm.MolSysBuilder(system)):
        assert msm.get(
            item,
            element="entity",
            selection=np.array([1, 0, 1]),
            component_index=True,
            n_components=True,
            component_name=True,
        ) == [[[], [0, 1], []], [0, 2, 0], [[], ["peptide 0", "water"], []]]
