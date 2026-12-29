"""Verify real ndarray quantity inputs against literal box lengths and volumes."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import ArgumentError


def test_quantities_constructor_and_client_conversion_preserve_independent_scales():
    pytest.importorskip("quantities")
    # Check the construction in SI before the client interprets any unit.
    lengths = puw.quantity(np.array([2.0, 3.0, 4.0]), "nm", form="quantities")
    np.testing.assert_allclose(lengths.simplified.magnitude, [2e-9, 3e-9, 4e-9], atol=0)
    box = msm.pbc.get_box_from_lengths_and_angles(lengths)
    np.testing.assert_allclose(
        puw.get_value(box, to_unit="nm"), [np.diag([2.0, 3.0, 4.0])]
    )


@pytest.mark.parametrize("standard", ["nm", "pm"])
@pytest.mark.parametrize("unit,factor", [("nm", 1), ("angstrom", 10), ("pm", 1000)])
def test_box_quantities_keep_the_input_scale(standard, unit, factor):
    pq = pytest.importorskip("quantities")
    lengths_nm = np.array([0.2, 0.3, 0.4])
    # Use the provider's own constructor so that a defective upstream
    # conversion cannot cancel an error in the MolSysMT input path.
    lengths = pq.Quantity(factor * lengths_nm, units=unit)
    box = pq.Quantity(np.diag(factor * lengths_nm), units=unit)
    with puw.context(standard_units=[standard, "ps", "radians"]):
        constructed = msm.pbc.get_box_from_lengths_and_angles(lengths)
        measured = msm.pbc.get_lengths_from_box(box)
        sides, angles = msm.pbc.get_lengths_and_angles_from_box(box)
        reduced = msm.pbc.reduce_triclinic_box(box)
        for result in [constructed, reduced]:
            np.testing.assert_allclose(
                puw.get_value(result, to_unit="nm"), [np.diag(lengths_nm)]
            )
        for result in [measured, sides]:
            np.testing.assert_allclose(
                puw.get_value(result, to_unit="nm"), [lengths_nm]
            )
        np.testing.assert_array_equal(
            puw.get_value(angles, to_unit="radians"), np.full((1, 3), 1.570796)
        )
        for result in [
            msm.pbc.get_volume_from_box(box),
            msm.pbc.get_volume_from_lengths_and_angles(lengths, angles),
        ]:
            np.testing.assert_allclose(puw.get_value(result, to_unit="nm**3"), [0.024])
    np.testing.assert_allclose(box.magnitude, np.diag(factor * lengths_nm))
    np.testing.assert_allclose(lengths.magnitude, factor * lengths_nm)


def test_box_rejects_unit_bearing_arrays_with_the_wrong_dimension():
    pq = pytest.importorskip("quantities")
    with pytest.raises(ArgumentError):
        msm.pbc.get_lengths_from_box(np.eye(3) * pq.s)
    with pytest.raises(ArgumentError):
        msm.pbc.get_box_from_lengths_and_angles(np.ones(3) * pq.s)


def test_unitless_memory_mapped_lengths_still_mean_nm(tmp_path):
    values = np.memmap(tmp_path / "lengths", dtype="float64", mode="w+", shape=(3,))
    values[:] = [2.0, 3.0, 4.0]
    box = msm.pbc.get_box_from_lengths_and_angles(values)
    np.testing.assert_array_equal(puw.get_value(box, to_unit="nm"), [np.diag(values)])


def test_unrecognized_unit_metadata_does_not_authorize_a_raw_array():
    class UnregisteredArray(np.ndarray):
        units = "seconds"

    with pytest.raises(ArgumentError):
        msm.pbc.get_lengths_from_box(np.eye(3).view(UnregisteredArray))
