"""Analytic truth tests for distance reductions and neighborhood relations."""

import numpy as np

import molsysmt as msm
from molsysmt.native import Structures


def _structures(coordinates):
    coordinates = np.asarray(coordinates, dtype=np.float64)
    return Structures(coordinates=coordinates * msm.pyunitwizard.unit("nm"))


def _values(quantity):
    return msm.pyunitwizard.get_value(quantity, to_unit="nm")


def test_minimum_distance_selects_the_closed_form_pair(float64_kernel_atol):
    """Select distance 1 from an explicit two-by-two Cartesian matrix."""

    system = _structures(
        [[[0.0, 0.0, 0.0], [4.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 3.0, 0.0]]]
    )
    pairs, distances = msm.structure.get_minimum_distances(
        system,
        selection=[0, 1],
        selection_2=[2, 3],
        pbc=False,
    )

    np.testing.assert_array_equal(pairs, np.array([[0, 0]]))
    np.testing.assert_allclose(
        _values(distances), np.array([1.0]), rtol=0.0, atol=float64_kernel_atol
    )


def test_maximum_distance_selects_the_closed_form_pair(float64_kernel_atol):
    """Select distance 5 from an explicit two-by-two Cartesian matrix."""

    system = _structures(
        [[[0.0, 0.0, 0.0], [4.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 3.0, 0.0]]]
    )
    pairs, distances = msm.structure.get_maximum_distances(
        system,
        selection=[0, 1],
        selection_2=[2, 3],
        pbc=False,
    )

    np.testing.assert_array_equal(pairs, np.array([[1, 1]]))
    np.testing.assert_allclose(
        _values(distances), np.array([5.0]), rtol=0.0, atol=float64_kernel_atol
    )


def test_contacts_apply_an_inclusive_exact_cutoff():
    """Classify a two-by-two distance matrix at an inclusive 3 nm threshold."""

    system = _structures(
        [[[0.0, 0.0, 0.0], [4.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 3.0, 0.0]]]
    )
    observed = msm.structure.get_contacts(
        system,
        selection=[0, 1],
        selection_2=[2, 3],
        threshold="3 nm",
        pbc=False,
        cell_list=False,
        use_gpu=False,
    )
    expected = np.array([[[True, True], [True, False]]])

    np.testing.assert_array_equal(observed, expected)


def test_neighbors_are_sorted_by_closed_form_distance(float64_kernel_atol):
    """Return the two nearest non-self indices for four collinear points."""

    system = _structures(
        [[[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [3.0, 0.0, 0.0], [10.0, 0.0, 0.0]]]
    )
    neighbors, distances = msm.structure.get_neighbors(
        system,
        selection="all",
        n_neighbors=2,
        pbc=False,
    )
    expected_neighbors = np.array([[[1, 2], [0, 2], [1, 0], [2, 1]]])
    expected_distances = np.array([[[1.0, 3.0], [1.0, 2.0], [2.0, 3.0], [7.0, 9.0]]])

    np.testing.assert_array_equal(neighbors, expected_neighbors)
    np.testing.assert_allclose(
        _values(distances),
        expected_distances,
        rtol=0.0,
        atol=float64_kernel_atol,
    )


def test_neighbor_group_minima_across_the_periodic_boundary(float64_kernel_atol):
    """Separate a three-contact direct pair from a two-contact image pair."""
    builder = msm.build.editable()
    for n in (2, 2, 1):
        atoms = [builder.add_atom(atom_name=f"C{i}", atom_type="C") for i in range(n)]
        builder.add_group(atom_indices=atoms, group_name="LIG")
    xyz = np.zeros((1, 5, 3))
    xyz[0, :, 0] = [0.0, 1.0, 2.0, 3.0, 7.5]
    builder.set_coordinates(msm.pyunitwizard.quantity(xyz, "nm"))
    system = builder.build()
    system.structures.box = msm.pyunitwizard.quantity(np.eye(3)[None] * 8, "nm")
    options = dict(selection=[4, 3, 2], selection_2=[1, 0], threshold="2 nm", pbc=True)

    # Direct distances 1, 2 and 2 nm qualify. Atom 4 images to -0.5 nm.
    pairs, distances = msm.structure.get_neighbors(
        system, **options, output_type="pairs", output_indices="group"
    )
    assert pairs == [[[1, 0], [2, 0]]]
    np.testing.assert_allclose(
        _values(distances[0]), [1.0, 0.5], rtol=0, atol=float64_kernel_atol
    )
    row = msm.structure.get_group_contacts(system, **options, include_atom_pairs=True)[
        "structures"
    ][0]
    np.testing.assert_array_equal(row["group_pairs"], [[1, 0], [2, 0]])
    np.testing.assert_array_equal(row["counts"], [3, 2])
    np.testing.assert_array_equal(row["minimum_atom_pairs"], [[2, 1], [4, 0]])
    np.testing.assert_array_equal(row["atom_pair_offsets"], [0, 3, 5])
    np.testing.assert_array_equal(
        row["atom_pairs"], [[2, 1], [2, 0], [3, 1], [4, 0], [4, 1]]
    )
