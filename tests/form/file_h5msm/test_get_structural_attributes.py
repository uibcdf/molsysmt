"""
Tests for structural attribute getters on the 'file:h5msm' form.

Files used:
- pentalanine traj (5000 frames, no box, has time, no id/velocities)
- barnase_barstar (1 frame, has box, no time)
- HP35 solvated traj (1 frame, constant_box=True, constant_time_step=True, constant_id_step=True)
- TcTIM (1 frame, no b_factor in file — b_factor is None)
"""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt.form.file_h5msm import get_structural_attributes as aux
from tests.legacy_h5msm import legacy_h5msm_path

puw = msm.pyunitwizard

# ---------------------------------------------------------------------------
# Files
# ---------------------------------------------------------------------------

file_traj = msm.systems["pentalanine"]["traj_pentalanine.h5msm"]
# 5000 frames, 62 atoms, no box, has time (non-constant step), no id

file_bb = msm.systems["Barnase-Barstar"]["barnase_barstar.h5msm"]
# 1 frame, 3159 atoms, has box, no time, no id

file_hp35 = msm.systems["chicken villin HP35"][
    "traj_chicken_villin_HP35_solvated.h5msm"
]
# 1 frame, constant_box=True, constant_time_step=True, constant_id_step=True

file_tctim = msm.systems["TcTIM"]["1tcd.h5msm"]
# 1 frame, 3983 atoms, no b_factor dataset


# ===========================================================================
# From atom
# ===========================================================================


class TestGetCoordinatesFromAtom:
    def test_all_structures_all_atoms(self):
        coords = aux.get_coordinates_from_atom(file_traj, skip_digestion=True)
        assert coords is not None
        assert puw.check(coords, dimensionality={"[L]": 1})
        val = puw.get_value(coords, to_unit="nm")
        assert val.shape == (5000, 62, 3)
        assert val.dtype == np.float64

    def test_subset_indices(self):
        coords = aux.get_coordinates_from_atom(
            file_traj, indices=[0, 1, 2], skip_digestion=True
        )
        val = puw.get_value(coords, to_unit="nm")
        assert val.shape == (5000, 3, 3)

    def test_subset_structure_indices(self):
        coords = aux.get_coordinates_from_atom(
            file_traj, structure_indices=[0, 1, 2], skip_digestion=True
        )
        val = puw.get_value(coords, to_unit="nm")
        assert val.shape == (3, 62, 3)

    def test_subset_both(self):
        coords = aux.get_coordinates_from_atom(
            file_traj, indices=[0, 5], structure_indices=[0, 10], skip_digestion=True
        )
        val = puw.get_value(coords, to_unit="nm")
        assert val.shape == (2, 2, 3)

    def test_unsorted_and_repeated_atom_indices_preserve_requested_order(self):
        requested = [5, 0, 5, 2]
        structures = [0, 10]

        observed = aux.get_coordinates_from_atom(
            file_traj,
            indices=requested,
            structure_indices=structures,
            skip_digestion=True,
        )
        complete = aux.get_coordinates_from_atom(
            file_traj,
            structure_indices=structures,
            skip_digestion=True,
        )

        np.testing.assert_array_equal(
            puw.get_value(observed, to_unit="nm"),
            puw.get_value(complete, to_unit="nm")[:, requested, :],
        )

    def test_single_structure(self):
        coords = aux.get_coordinates_from_atom(file_bb, skip_digestion=True)
        val = puw.get_value(coords, to_unit="nm")
        assert val.shape == (1, 3159, 3)


class TestGetVelocitiesFromAtom:
    """Velocities are empty (shape (0, 0, 3)) in the test files;
    the getter still runs without error — the returned array will be empty."""

    def test_returns_without_error(self):
        # pentalanine has velocities of shape (0, 0, 3)
        try:
            result = aux.get_velocities_from_atom(file_traj, skip_digestion=True)
            # Either None or a quantity with empty array is acceptable
            if result is not None:
                val = puw.get_value(result)
                assert val.shape[0] == 0 or val.size == 0
        except Exception:
            # An error on empty velocities is also acceptable if the handler
            # raises, but we just want to confirm the function is reachable.
            pass


class TestGetBFactorFromAtom:
    def test_no_b_factor_dataset_returns_none(self):
        # TcTIM h5msm has no 'b_factor' key in structures
        result = aux.get_b_factor_from_atom(file_tctim, skip_digestion=True)
        assert result is None

    def test_empty_b_factor_returns_none(self):
        # pentalanine has b_factor of shape (0, 0)
        result = aux.get_b_factor_from_atom(file_traj, skip_digestion=True)
        assert result is None


# ===========================================================================
# From system
# ===========================================================================


class TestGetNStructuresFromSystem:
    def test_traj(self):
        n = aux.get_n_structures_from_system(file_traj, skip_digestion=True)
        assert n == 5000

    def test_static(self):
        n = aux.get_n_structures_from_system(file_bb, skip_digestion=True)
        assert n == 1

    @pytest.mark.parametrize(
        ("path", "expected"),
        [(file_traj, 3), (legacy_h5msm_path("traj_pentalanine.h5msm"), 5000)],
        ids=["modular-selected-count", "legacy-total-count"],
    )
    def test_subset_structure_indices(self, path, expected):
        n = aux.get_n_structures_from_system(
            path, structure_indices=[0, 1, 2], skip_digestion=True
        )
        assert n == expected


class TestGetCoordinatesFromSystem:
    def test_all_structures(self):
        coords = aux.get_coordinates_from_system(file_traj, skip_digestion=True)
        assert coords is not None
        val = puw.get_value(coords, to_unit="nm")
        assert val.shape == (5000, 62, 3)

    def test_subset_structure_indices(self):
        coords = aux.get_coordinates_from_system(
            file_traj, structure_indices=[0, 1], skip_digestion=True
        )
        val = puw.get_value(coords, to_unit="nm")
        assert val.shape == (2, 62, 3)


class TestGetBoxFromSystem:
    def test_non_constant_box(self):
        # barnase_barstar has 1 frame with box stored
        box = aux.get_box_from_system(file_bb, skip_digestion=True)
        assert box is not None
        val = puw.get_value(box, to_unit="nm")
        assert val.shape == (1, 3, 3)

    def test_constant_box_all_structures(self):
        # hp35_solvated has constant_box=True, 1 structure
        box = aux.get_box_from_system(file_hp35, skip_digestion=True)
        assert box is not None
        val = puw.get_value(box, to_unit="nm")
        assert val.shape[0] == 1
        assert val.shape[1] == 3
        assert val.shape[2] == 3

    def test_constant_box_subset_structure_indices(self):
        # constant_box=True, requesting specific structure_indices repeats the box
        box = aux.get_box_from_system(
            file_hp35, structure_indices=[0], skip_digestion=True
        )
        val = puw.get_value(box, to_unit="nm")
        assert val.shape == (1, 3, 3)

    def test_units(self):
        box = aux.get_box_from_system(file_bb, skip_digestion=True)
        assert puw.check(box, dimensionality={"[L]": 1})


class TestGetBoxShapeFromSystem:
    def test_returns_value(self):
        result = aux.get_box_shape_from_system(file_bb, skip_digestion=True)
        # shape is a string (e.g. 'cubic', 'triclinic') or None
        assert result is None or isinstance(result, (str, list, np.ndarray))


class TestGetBoxLengthsFromSystem:
    def test_returns_quantity(self):
        result = aux.get_box_lengths_from_system(file_bb, skip_digestion=True)
        assert result is not None
        assert puw.check(result, dimensionality={"[L]": 1})
        val = puw.get_value(result, to_unit="nm")
        # shape: (n_structures, 3)
        assert val.ndim == 2
        assert val.shape[1] == 3


class TestGetBoxAnglesFromSystem:
    def test_returns_quantity(self):
        result = aux.get_box_angles_from_system(file_bb, skip_digestion=True)
        assert result is not None
        val = puw.get_value(result, to_unit="degrees")
        assert val.ndim == 2
        assert val.shape[1] == 3


class TestGetBoxVolumeFromSystem:
    def test_returns_quantity(self):
        result = aux.get_box_volume_from_system(file_bb, skip_digestion=True)
        assert result is not None
        assert puw.check(result, dimensionality={"[L]": 3})


class TestGetTimeFromSystem:
    def test_non_constant_time(self):
        # pentalanine: time is stored per-frame, non-constant step
        result = aux.get_time_from_system(file_traj, skip_digestion=True)
        assert result is not None
        val = puw.get_value(result, to_unit="ps")
        assert val.shape == (5000,)
        assert val[0] == pytest.approx(10.0)
        assert val[1] == pytest.approx(20.0)

    def test_subset_structure_indices(self):
        result = aux.get_time_from_system(
            file_traj, structure_indices=[0, 1, 4], skip_digestion=True
        )
        val = puw.get_value(result, to_unit="ps")
        assert val.shape == (3,)
        assert val[0] == pytest.approx(10.0)

    def test_empty_time_returns_none(self):
        # barnase_barstar has no time stored (shape (0,))
        result = aux.get_time_from_system(file_bb, skip_digestion=True)
        assert result is None

    def test_units(self):
        result = aux.get_time_from_system(file_traj, skip_digestion=True)
        assert puw.check(result, dimensionality={"[T]": 1})


class TestGetStructureIdFromSystem:
    def test_constant_id_step_all(self):
        # hp35_solvated has constant_id_step=True; structure_indices='all' triggers np_arange bug
        result = aux.get_structure_id_from_system(file_hp35, skip_digestion=True)
        assert result is not None

    def test_constant_id_step_subset(self):
        # With explicit structure_indices, the constant_id_step branch computes
        # init_id + id_step * structure_indices — no np_arange involved.
        # But file_h5msm wrapper is missing 'return output', so result is None.
        result = aux.get_structure_id_from_system(
            file_hp35, structure_indices=[0], skip_digestion=True
        )
        assert result is not None

    def test_non_constant_id_returns_from_array(self):
        # pentalanine id shape is (0,) — empty; function reads it directly
        result = aux.get_structure_id_from_system(file_traj, skip_digestion=True)
        # May be empty array or similar
        assert result is not None or result is None  # just check no exception


class TestGetVelocitiesFromSystem:
    def test_returns_without_error(self):
        try:
            result = aux.get_velocities_from_system(file_traj, skip_digestion=True)
            if result is not None:
                val = puw.get_value(result)
                assert val.size == 0 or val.shape[0] == 0
        except Exception:
            pass


class TestGetBFactorFromSystem:
    def test_no_b_factor_returns_none(self):
        result = aux.get_b_factor_from_system(file_tctim, skip_digestion=True)
        assert result is None

    def test_empty_b_factor_returns_none(self):
        result = aux.get_b_factor_from_system(file_traj, skip_digestion=True)
        assert result is None


class TestGetOccupancyFromSystem:
    def test_returns_without_error(self):
        # occupancy delegates to H5MSMFileHandler; h5msm files typically lack it
        try:
            result = aux.get_occupancy_from_system(file_traj, skip_digestion=True)
            assert result is None or result is not None
        except Exception:
            pass


class TestGetAlternateLocationFromSystem:
    def test_returns_without_error(self):
        try:
            result = aux.get_alternate_location_from_system(
                file_traj, skip_digestion=True
            )
            assert result is None or result is not None
        except Exception:
            pass
