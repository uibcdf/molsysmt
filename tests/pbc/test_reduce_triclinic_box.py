"""Check integer basis maps against independent triclinic geometry."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import ArgumentError


def test_basis_maps_preserve_cartesian_points_images_and_volume():
    box = np.array([[2.0, 0.0, 0.0], [5.4, 3.0, 0.0], [8.2, 7.2, 4.0]])
    result = msm.pbc.reduce_triclinic_box(box, return_report=True)
    reduced = puw.get_value(result["box"], to_unit="nm")[0]
    transform = result["report"]["basis_transform"][0]
    inverse = result["report"]["inverse_basis_transform"][0]
    np.testing.assert_array_equal(transform, [[1, 0, 0], [-3, 1, 0], [1, -2, 1]])
    np.testing.assert_array_equal(inverse, [[1, 0, 0], [3, 1, 0], [5, 2, 1]])
    np.testing.assert_array_equal(transform @ inverse, np.eye(3, dtype=int))
    np.testing.assert_allclose(reduced, [[2, 0, 0], [-0.6, 3, 0], [-0.6, 1.2, 4]])
    np.testing.assert_allclose(transform @ box, reduced)
    np.testing.assert_allclose(inverse @ reduced, box)
    assert np.linalg.det(reduced) == pytest.approx(24.0)

    fractions = np.array([[0.37, -0.13, 1.88], [0.3, 0.2, 0.13]])
    images = np.array([[-1, 3, 2], [2, 1, -1]])
    expected_points = fractions @ box
    expected_images = images @ box
    np.testing.assert_allclose((fractions @ inverse) @ reduced, expected_points)
    np.testing.assert_allclose((images @ inverse) @ reduced, expected_images)
    np.testing.assert_array_equal(box[2], [8.2, 7.2, 4.0])


def test_ties_multi_structure_and_picometer_policy():
    values = np.array(
        [[[2, 0, 0], [1, 2, 0], [0, 0, 3]], [[2, 0, 0], [3, 2, 0], [0, 0, 3]]],
        dtype=float,
    )
    native = msm.pbc.reduce_triclinic_box(puw.quantity(values, "nm"))
    with puw.context(standard_units=["pm", "fs", "e"]):
        result = msm.pbc.reduce_triclinic_box(
            puw.quantity(1000 * values, "pm"), return_report=True
        )
        assert puw.has_unit(result["box"], "pm")
        np.testing.assert_array_equal(
            puw.get_value(result["box"], to_unit="nm"),
            puw.get_value(native, to_unit="nm"),
        )
        np.testing.assert_array_equal(
            result["report"]["basis_transform"][:, 1, 0], [0, -2]
        )
        np.testing.assert_array_equal(
            puw.get_value(result["box"], to_unit="nm")[:, 1, 0], [1, -1]
        )

    empty = msm.pbc.reduce_triclinic_box(np.empty((0, 3, 3)), return_report=True)
    assert empty["box"].shape == (0, 3, 3)
    assert empty["report"]["inverse_basis_transform"].shape == (0, 3, 3)


@pytest.mark.parametrize(
    "box",
    [
        None,
        np.ones((3, 2)),
        np.diag([1.0, 0.0, 1.0]),
        np.diag([1.0, 1.0, -1.0]),
        np.diag([1.0, 1.0, 1e-17]),
        np.diag([1.0, np.inf, 1.0]),
        np.array([[1.0, 0.0, 0.0], [2.0**27, 1.0, 0.0], [0.0, 0.0, 1.0]]),
    ],
)
def test_invalid_unreliable_or_unsupported_cells_refuse(box):
    with pytest.raises(ArgumentError, match="box|cell|shear"):
        msm.pbc.reduce_triclinic_box(box)


def test_rotated_cells_require_coordinated_alignment():
    box = np.array([[2.0, 0.0, 0.0], [1.75, 1.0, 0.0], [0, 0, 3]])
    rotation = np.array([[0.0, 1.0, 0.0], [-1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])
    rotated_box = box @ rotation
    with pytest.raises(ArgumentError, match="Rotate the system and box together"):
        msm.pbc.reduce_triclinic_box(rotated_box)

    displacement = np.array([0.12, 0.23, -0.3])
    rotated_vector = (displacement + box[1]) @ rotation
    aligned_vector = rotated_vector @ rotation.T
    aligned_box = puw.get_value(
        msm.pbc.reduce_triclinic_box(rotated_box @ rotation.T), to_unit="nm"
    )[0]
    assert np.linalg.norm(rotated_vector) == pytest.approx(
        np.linalg.norm(aligned_vector)
    )
    np.testing.assert_allclose(aligned_box[1], [-0.25, 1.0, 0.0])
    images = np.array(list(np.ndindex(5, 5, 5))) - 2
    old_distance = np.min(np.linalg.norm(rotated_vector - images @ rotated_box, axis=1))
    new_distance = np.min(np.linalg.norm(aligned_vector - images @ aligned_box, axis=1))
    assert old_distance == pytest.approx(np.linalg.norm(displacement))
    assert new_distance == pytest.approx(old_distance)


def test_openmm_is_credited_as_a_reference():
    ackredit = pytest.importorskip("ackredit")
    with ackredit.session("periodic-box-workflow"):
        with ackredit.capture("box-reduction") as capture:
            result = msm.pbc.reduce_triclinic_box(np.eye(3), return_report=True)
    portable = result["report"]["attribution"]["portable"]
    assert capture.attribution.to_dict()["uses"] == portable["uses"]
    assert portable["uses"][0]["item_id"].startswith("software:openmm:")
    assert portable["uses"][0]["roles"] == ["reference_implementation"]
