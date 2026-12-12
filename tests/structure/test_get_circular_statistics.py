"""Circular summaries of one periodic measurement on the structure axis."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw

summarize = msm.structure.get_circular_statistics


@pytest.mark.parametrize("unit", ["degrees", "radians"])
def test_wrap_and_unit_policy(unit):
    with puw.context(standard_units=["nm", "ps", unit]):
        report = summarize(puw.quantity([179, -179], "degrees"))
        assert puw.get_unit(report["mean_direction"]) == puw.unit(unit)
        assert puw.get_value(
            report["mean_direction"], to_unit="degrees"
        ) == pytest.approx(180)
        assert report["resultant_length"] == pytest.approx(np.cos(np.deg2rad(1)))
        assert report["n_samples"] == report["n_valid"] == report["n_used"] == 2
        assert report["weight_sum"] == 2 and not report["weighted"]
        assert report["status"] == "evaluated"


@pytest.mark.parametrize("angles", [[], [np.nan, np.nan]])
def test_no_observations_have_no_resultant(angles):
    report = summarize(puw.quantity(angles, "radians"))
    assert report["status"] == "no_valid_samples"
    assert report["n_samples"] == report["n_missing"] == len(angles)
    assert report["n_valid"] == report["n_used"] == report["weight_sum"] == 0
    assert report["mean_direction"] is report["resultant_length"] is None


@pytest.mark.parametrize("values", [[0, 180], [90, -90], [0, 120, 240]])
def test_cancellation_preserves_the_denominator(values):
    report = summarize(puw.quantity(values, "degrees"))
    assert report["status"] == "undefined_direction"
    assert report["mean_direction"] is None
    assert 0 <= report["resultant_length"] <= report["zero_tolerance"] == 1e-12
    assert report["weight_sum"] == len(values)


@pytest.mark.parametrize("value", [-np.pi, 0.25, 7.0])
def test_single_direction_is_wrapped_and_has_unit_resultant(value):
    report = summarize(puw.quantity(value, "radian"))
    angle = puw.get_value(report["mean_direction"], to_unit="radian")
    assert -np.pi < angle <= np.pi
    assert np.exp(1j * angle) == pytest.approx(np.exp(1j * value))
    assert report["resultant_length"] == pytest.approx(1)
    assert report["n_used"] == 1


def test_near_cancellation_uses_normalized_length():
    angles = puw.quantity([0, 180], "degrees")
    below = summarize(angles, weights=[1e6, 1e6 - 1e-7])
    above = summarize(angles, weights=[1e6, 1e6 - 1e-3])
    assert 0 < below["resultant_length"] < below["zero_tolerance"]
    assert below["status"] == "undefined_direction" and below["mean_direction"] is None
    assert above["resultant_length"] > above["zero_tolerance"]
    assert above["status"] == "evaluated" and above["mean_direction"] is not None


def test_zero_weight_is_distinct_from_cancellation_and_missing_data():
    report = summarize(puw.quantity([90, np.nan], "degree"), weights=[0, 1])
    assert report["status"] == "zero_weight"
    assert report["mean_direction"] is report["resultant_length"] is None
    assert report["n_valid"] == 1 and report["n_missing"] == 1
    assert report["n_used"] == report["weight_sum"] == 0


@pytest.mark.parametrize("scale", [1e-300, 1.0, 1e300])
def test_missing_and_zero_weight_positions_keep_their_original_alignment(scale):
    angles = np.array([[0.0], [np.nan], [np.pi / 2], [-np.pi / 2]])
    weights = np.array([3, 100, 4, 0]) * scale
    original_angles, original_weights = angles.copy(), weights.copy()
    report = summarize(puw.quantity(angles, "radians"), weights=weights)
    np.testing.assert_array_equal(angles, original_angles)
    np.testing.assert_array_equal(weights, original_weights)
    assert report["n_samples"] == 4 and report["n_valid"] == 3
    assert report["n_used"] == 2 and report["n_missing"] == 1
    assert report["weight_sum"] / scale == pytest.approx(7)
    assert report["weighted"] and report["resultant_length"] == pytest.approx(5 / 7)
    assert puw.get_value(report["mean_direction"], to_unit="radians") == pytest.approx(
        np.arctan2(4, 3)
    )


@pytest.mark.parametrize("unit", ["degree", "radian"])
@pytest.mark.parametrize(
    "pair, expected",
    [((179, -179), 180), ((0, 180), None), ((30, 90), 60), ((-30, -90), -60)],
)
def test_measured_quartet_with_a_degenerate_middle_structure(unit, pair, expected):
    xyz = [
        [[0, 1, 0], [0, 0, 0], [1, 0, 0], [1, np.cos(a), np.sin(a)]]
        for a in np.deg2rad(pair)
    ]
    xyz.insert(1, np.zeros((4, 3)))
    with puw.context(standard_units=["nm", unit]):
        readings = msm.structure.get_dihedral_angles(
            puw.quantity(np.asarray(xyz), "angstrom"),
            dihedral_quartets=[[0, 1, 2, 3]],
            use_gpu=False,
        )
        report = summarize(readings)
    assert report["n_samples"] == 3 and report["n_valid"] == 2
    assert report["resultant_length"] == pytest.approx(
        abs(np.cos(np.deg2rad(pair[0] - pair[1]) / 2))
    )
    if expected is None:
        assert report["mean_direction"] is None
    else:
        assert puw.get_unit(report["mean_direction"]) == puw.unit(unit)
        assert puw.get_value(
            report["mean_direction"], to_unit="degree"
        ) == pytest.approx(expected)


def test_dihedral_column_from_pentalanine():
    system = msm.convert(
        msm.systems["pentalanine"]["traj_pentalanine.h5msm"],
        structure_indices=[0, 7, 14, 21],
    )
    angles = msm.structure.get_dihedral_angles(system, phi=True, use_gpu=False)
    with pytest.raises(msm.ArgumentError):
        summarize(angles)
    report = summarize(angles[:, 1:2])
    reference = np.exp(1j * puw.get_value(angles[:, 1], to_unit="radians")).mean()
    assert report["resultant_length"] == pytest.approx(abs(reference))
    assert puw.get_value(report["mean_direction"], to_unit="radians") == pytest.approx(
        np.angle(reference)
    )


@pytest.mark.parametrize(
    "angles",
    [
        [1.0],
        puw.quantity([0], "dimensionless"),
        puw.quantity([1], "nm"),
        puw.quantity([np.inf], "radians"),
        puw.quantity([True], "radians"),
        puw.quantity(np.ma.array([1, 2], mask=[False, True]), "degrees"),
        puw.quantity([1j], "degrees"),
        puw.quantity([[[0.0]]], "degrees"),
    ],
)
def test_invalid_observations_raise_argument_error(angles):
    with pytest.raises(msm.ArgumentError):
        summarize(angles)


@pytest.mark.parametrize(
    "weights",
    [
        [1],
        [0, -1],
        [1, np.nan],
        [np.inf, 0],
        [1, True],
        [[1], [2]],
        [1e308, 1e308],
        [1j, 0],
        puw.quantity([1, 2], "dalton"),
    ],
)
def test_invalid_weights_raise_argument_error(weights):
    with pytest.raises(msm.ArgumentError):
        summarize(puw.quantity([45, 90], "degree"), weights=weights)


@pytest.mark.parametrize("degrees", [[0, np.nan, 90], [0, np.nan, 180]])
def test_recorda_keeps_direction_units_and_effective_counts(
    tmp_path, monkeypatch, degrees
):
    pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    report, view = summarize(
        puw.quantity(degrees, "degrees"), weights=[2, 5, 2], return_recorda=True
    )
    facts = view.operations[0]["outputs"]["circular_statistics"]
    assert facts["method"] == "mean_unit_vector"
    assert puw.unit(facts["source_unit"]) == puw.unit("degree")
    assert facts["weight_sum"] == 4 and facts["n_used"] == 2
    assert facts["n_missing"] == 1 and facts["weighted"]
    assert facts["status"] == report["status"]
    if report["mean_direction"] is None:
        assert facts["mean_direction"] is None
    else:
        restored = puw.QuantityRecord.from_dict(facts["mean_direction"]).to_quantity(
            field="circular_statistics.mean_direction", unit="radians"
        )
        assert puw.get_value(restored, to_unit="degrees") == pytest.approx(45)
