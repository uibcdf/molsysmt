"""Join aligned observable series through the generic form boundary (#780)."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import ArgumentError, StructuralAttributeDropWarning
from molsysmt.native import Structures

UNITS = {"temperature": "K", "potential_energy": "kJ/mol", "kinetic_energy": "kJ/mol"}
TARGETS = ["molsysmt.Structures", "molsysmt.StructuresDict", "molsysmt.MolSys"]


def endpoint(values, **series):
    return Structures(
        coordinates=puw.quantity(
            np.broadcast_to(
                np.asarray(values, dtype=float)[:, None, None], (len(values), 2, 3)
            ).copy(),
            "nm",
        ),
        **series,
    )


def values(item, key, unit):
    return puw.get_value(msm.get(item, **{key: True}), to_unit=unit)


@pytest.mark.parametrize("key,unit", UNITS.items())
@pytest.mark.parametrize("form", TARGETS)
def test_one_structure_observable_matches_native_append(form, key, unit):
    a = endpoint([0], **{key: puw.quantity([1.0], unit)})
    b = endpoint([1], **{key: puw.quantity([2.0], unit)})
    first = msm.convert(a, to_form=form)
    output = msm.concatenate_structures([first, b])
    expected = a.copy()
    expected.append_structures(b, attribute_policy="strict")
    assert msm.get_form(output) == form
    np.testing.assert_array_equal(values(output, key, unit), [1.0, 2.0])
    np.testing.assert_array_equal(
        values(output, key, unit), values(expected, key, unit)
    )
    np.testing.assert_array_equal(
        values(output, "coordinates", "nm"), values(expected, "coordinates", "nm")
    )
    np.testing.assert_array_equal(values(first, key, unit), [1.0])
    np.testing.assert_array_equal(values(b, key, unit), [2.0])
    assert msm.get(first, n_structures=True) == msm.get(b, n_structures=True) == 1


def test_selected_series_retain_order_and_dimensions():
    a = endpoint(
        [1],
        temperature=puw.quantity([302], "K"),
        potential_energy=puw.quantity([-2], "kJ/mol"),
        kinetic_energy=puw.quantity([2.5], "kJ/mol"),
    )
    b = endpoint(
        [0, 2, 1],
        temperature=puw.quantity([303000.0, 304000.0, 305000.0], "mK"),
        potential_energy=puw.quantity([-3.0, -4.0, -5.0], "kcal/mol"),
        kinetic_energy=puw.quantity([1.0, 2.0, 3.0], "kJ/mol"),
    )
    result = msm.concatenate_structures(
        [a, b], structure_indices=[[0], [2, 0, 2]], attribute_policy="strict"
    )
    np.testing.assert_allclose(values(result, "temperature", "K"), [302, 305, 303, 305])
    np.testing.assert_allclose(
        values(result, "potential_energy", "kJ/mol"),
        [-2, -5 * 4.184, -3 * 4.184, -5 * 4.184],
    )
    np.testing.assert_allclose(
        values(result, "kinetic_energy", "kJ/mol"), [2.5, 3.0, 1.0, 3.0]
    )


@pytest.mark.parametrize("form", TARGETS)
@pytest.mark.parametrize("key,unit", UNITS.items())
def test_adapter_refuses_misaligned_rank_without_writing(form, key, unit):
    from molsysmt.form import _dict_modules

    first = msm.convert(endpoint([0], **{key: puw.quantity([1.0], unit)}), to_form=form)
    with pytest.raises(ArgumentError, match=key):
        _dict_modules[form].append_structures(
            first,
            coordinates=puw.quantity(np.zeros((1, 2, 3)), "nm"),
            **{key: puw.quantity([[1.0]], unit)},
        )
    np.testing.assert_array_equal(values(first, key, unit), [1.0])
    assert msm.get(first, n_structures=True) == 1


@pytest.mark.parametrize("form", TARGETS)
def test_recorda_distinguishes_selected_and_retained_observables(form, tmp_path):
    recorda = pytest.importorskip("recorda")
    a = msm.convert(
        endpoint([0], potential_energy=puw.quantity([1.0], "kJ/mol")), to_form=form
    )
    b = endpoint(
        [1, 2],
        potential_energy=puw.quantity([2.0, 3.0], "kJ/mol"),
        temperature=puw.quantity([290.0, 295.0], "K"),
    )
    with (
        recorda.session("series", path=tmp_path / "series.jsonl"),
        pytest.warns(StructuralAttributeDropWarning, match="temperature"),
    ):
        result, record = msm.concatenate_structures(
            [a, b],
            structure_indices=[[0], [1, 0, 1]],
            return_recorda=True,
        )
    np.testing.assert_array_equal(
        values(result, "potential_energy", "kJ/mol"), [1.0, 3.0, 2.0, 3.0]
    )
    assert msm.get(result, temperature=True) is None
    reopened = recorda.inspect_operation(record.journal_path, record.operation_id)
    assert reopened == record
    by_name = {op["name"]: op["outputs"] for op in reopened.operations}
    parent = by_name["molsysmt.concatenate_structures"]["structure_join"]
    assert parent["n_inputs"] == 2 and parent["attribute_policy"] == "intersection"
    assert parent["targets"] == [
        {"form": form, "n_structures": 4, "observables": ["potential_energy"]}
    ]
    append = by_name["molsysmt.append_structures"]
    assert append["source_axis"]["structure_indices"] == [1, 0, 1]
    assert append["structure_join"]["source_observables"] == [
        "temperature",
        "potential_energy",
    ]
    assert append["structure_join"]["targets"] == parent["targets"]


def test_recorda_in_place_append_result_and_policy(tmp_path):
    recorda = pytest.importorskip("recorda")
    a = endpoint([0], kinetic_energy=puw.quantity([1.0], "kJ/mol"))
    b = endpoint([1], kinetic_energy=puw.quantity([2.0], "kJ/mol"))
    with recorda.session("addition", path=tmp_path / "addition.jsonl"):
        result, record = msm.append_structures(
            a,
            b,
            in_place=True,
            attribute_policy="strict",
            return_recorda=True,
        )
    assert result is None
    np.testing.assert_array_equal(values(a, "kinetic_energy", "kJ/mol"), [1.0, 2.0])
    reopened = recorda.inspect_operation(record.journal_path, record.operation_id)
    output = reopened.operations[0]["outputs"]["structure_join"]
    assert output["in_place"] and output["attribute_policy"] == "strict"
    assert output["targets"][0]["observables"] == ["kinetic_energy"]
