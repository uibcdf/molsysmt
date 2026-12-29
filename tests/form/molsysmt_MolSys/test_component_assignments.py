"""Keep stable groups and state-local component rows aligned on reads and edits."""

import numpy as np
import pandas as pd
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError
from molsysmt.native import MolSys
from tests.native import test_chemical_domain_separation as fixtures

states = fixtures.states


@pytest.fixture
def sample(states):
    # The second state maps atoms to components 0, 0, 1. Group 1 is vacant.
    system = MolSys(n_atoms=3, n_groups=3)
    system.chemical_states = states
    system.topology.atoms["group_index"] = pd.array([2, 0, 0], dtype="Int64")
    return system


def _read(system, **options):
    return msm.get(system, element="group", chemical_state=1, **options)


def test_project_all_known_components_including_vacancies_and_repetitions(sample):
    fields = dict(
        component_index=True,
        component_name=True,
        component_id=True,
        component_type=True,
        n_components=True,
        output_type="dictionary",
    )
    expected = {
        "component_index": [[0, 1], None, 0],
        "component_name": [["part-0", "part-1"], None, "part-0"],
        "component_id": [["split-0", "split-1"], None, "split-0"],
        "component_type": [
            ["small molecule", "small molecule"],
            None,
            "small molecule",
        ],
        "n_components": [2, 0, 1],
    }
    assert _read(sample, **fields) == expected
    order = [2, 0, 1, 0]
    selected = _read(sample, selection=np.asarray(order), **fields)
    assert selected == {k: [values[i] for i in order] for k, values in expected.items()}
    assert msm.get(sample, element="group", component_index=True) == [0, None, 0]
    assert sample.chemical_states.reference_chemical_state_index == 0


@pytest.mark.parametrize(
    "attribute,value,expected",
    [
        ("component_name", "tail", "tail"),
        ("component_type", "separate", "separate"),
        ("component_id", "001", "001"),
        ("component_id", 78, "78"),
    ],
)
def test_group_scalar_targets_every_component_without_truncation(
    sample, attribute, value, expected
):
    other = sample.chemical_states._states[0].components.copy()
    msm.set(
        sample, element="group", selection=[0], chemical_state=1, **{attribute: value}
    )
    assert _read(sample, **{attribute: True}) == [[expected, expected], None, expected]
    assert (
        msm.get(sample, element="atom", chemical_state=1, **{attribute: True})
        == [expected] * 3
    )
    pd.testing.assert_frame_equal(sample.chemical_states._states[0].components, other)


@pytest.mark.parametrize(
    "attribute", ["component_name", "component_type", "component_id"]
)
@pytest.mark.parametrize(
    "element,selection", [("atom", [1]), ("group", [2]), ("component", [0])]
)
def test_missing_labels_follow_the_native_chemical_owner(
    sample, attribute, element, selection
):
    before = msm.get(sample, element="component", chemical_state=1, **{attribute: True})
    msm.set(
        sample,
        element=element,
        selection=selection,
        chemical_state=1,
        **{attribute: None},
    )
    assert _read(sample, **{attribute: True}) == [[None, before[1]], None, None]
    assert _read(sample, component_index=True) == [[0, 1], None, 0]


@pytest.mark.parametrize(
    "attribute", ["component_name", "component_id", "component_type"]
)
def test_group_edits_stage_every_label_before_publication(sample, attribute):
    state = sample.chemical_states._states[1]
    before = state.components.copy()
    for selected, values, error in [
        ([0, 2], ["head", "tail"], StructuralInconsistencyError),
        ([2, 0], ["head", "tail"], StructuralInconsistencyError),
        ([2, 1], ["head", "tail"], ArgumentError),
        ([0, 0], ["head", "head"], ArgumentError),
        ([0], True, ArgumentError),
        ([0], 1.0, ArgumentError),
    ]:
        with pytest.raises(error):
            msm.set(
                sample,
                element="group",
                selection=selected,
                chemical_state=1,
                **{attribute: values},
            )
        pd.testing.assert_frame_equal(state.components, before)


@pytest.mark.parametrize(
    "element,selected,expected",
    [("atom", [2], [0, 0, None]), ("group", [0], [0, None, None])],
)
def test_missing_membership_is_excluded_from_counts_and_blocks_label_edits(
    sample, element, selected, expected
):
    msm.set(
        sample,
        element=element,
        selection=selected,
        chemical_state=1,
        component_index=None,
    )
    assert (
        msm.get(sample, element="atom", chemical_state=1, component_index=True)
        == expected
    )
    known = expected[1]
    assert _read(sample, component_index=True) == [known, None, 0]
    assert _read(sample, n_components=True) == [int(known is not None), 0, 1]
    state = sample.chemical_states._states[1]
    before = state.components.copy()
    with pytest.raises(
        StructuralInconsistencyError, match="known component membership"
    ):
        msm.set(
            sample,
            element="group",
            selection=[2, 0],
            chemical_state=1,
            component_name="changed",
        )
    pd.testing.assert_frame_equal(state.components, before)
    with pytest.raises(ArgumentError):
        msm.set(
            sample,
            element="component",
            selection=[0],
            chemical_state=1,
            component_index=None,
        )


def test_inventory_cursors_read_reference_chemistry_and_freeze_selected_values(sample):
    wire = msm.convert(sample.chemical_states, to_form="molsysmt.ChemicalStatesDict")
    wire.data["reference_chemical_state_index"] = 1
    sample.chemical_states = msm.convert(wire, to_form="molsysmt.ChemicalStates")
    rows = msm.Iterator(
        sample,
        element="group",
        selection=[2, 0, 1, 0],
        chunk=2,
        component_index=True,
        component_name=True,
        n_components=True,
        output_type="dictionary",
    )
    labels = msm.Iterator(
        sample, element="component", selection=[1, 0, 1], chunk=2, component_id=True
    )
    atoms = msm.Iterator(
        sample, element="atom", selection=[2, 0, 1], chunk=2, component_type=True
    )
    msm.set(
        sample,
        element="group",
        selection=[0],
        component_name="changed",
        component_type="newtype",
        component_id=50,
    )
    assert list(rows) == [
        {
            "component_index": [0, [0, 1]],
            "component_name": ["part-0", ["part-0", "part-1"]],
            "n_components": [1, 2],
        },
        {
            "component_index": [None, [0, 1]],
            "component_name": [None, ["part-0", "part-1"]],
            "n_components": [0, 2],
        },
    ]
    assert list(labels) == [["split-1", "split-0"], ["split-1"]]
    assert list(atoms) == [["small molecule", "small molecule"], ["small molecule"]]
    assert list(
        msm.Iterator(sample, element="component", component_id=True, chunk=2)
    ) == [["50", "50"]]


def test_component_label_capture_reports_group_atom_and_component_axes(
    sample, tmp_path, monkeypatch
):
    recorda = pytest.importorskip("recorda")
    if not hasattr(recorda, "call"):
        pytest.skip("Requires Recorda.call")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "private"))
    result, view = msm.set(
        sample,
        element="group",
        selection=[0],
        chemical_state=1,
        component_name="tail",
        return_recorda=True,
    )
    assert result is None
    assert _read(sample, component_name=True) == [["tail", "tail"], None, "tail"]
    reopened = recorda.inspect_operation(view.journal_path, view.operation_id)
    assert reopened.status == "succeeded"
    (operation,) = reopened.operations
    out = operation["outputs"]
    assert out["selected_elements"] == {"group": [0]}
    assert out["component_group_atoms"] == {"atom_indices": [1, 2]}
    assert out["component_name_targets"] == {"component_indices": [0, 1]}
    assert out["assignments"]["chemical_state"] == 1
