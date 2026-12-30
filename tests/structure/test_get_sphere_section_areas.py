"""Analytical and independent grid controls for planar sphere sections."""

from itertools import product

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import ArgumentError, MemoryBudgetExceededError
from molsysmt.native import Structures

sections = msm.structure.get_sphere_section_areas


def nm(values):
    return puw.quantity(values, "nm")


def bounds(report):
    return np.stack(
        [
            puw.get_value(report[key], to_unit="nm**2")
            for key in ("lower_bound", "area", "upper_bound")
        ],
        axis=-1,
    )


def test_half_radius_offset_refinement_and_empty_plane():
    origin = nm([[-1, -1, 0], [-1, -1, 3]])
    edges = nm([[2, 0, 0], [0, 2, 0]])
    xyz = nm([[[0, 0, 0.5]]])
    widths = []
    for spacing in ("0.1 nm", "0.2 angstrom"):
        result = sections(xyz, origin, edges, "1 nm", grid_spacing=spacing)
        low, area, high = bounds(result)[0, 0]
        assert low <= 3 * np.pi / 4 <= high
        assert low <= area <= high
        np.testing.assert_array_equal(bounds(result)[0, 1], 0.0)
        widths.append(high - low)
    assert widths[1] < widths[0]
    assert result["grid_shape"].tolist() == [[[100, 100], [100, 100]]]


def test_overlapping_disks_and_clipping_to_the_patch():
    xyz = nm([[[0, 0, 0], [1, 0, 0]]])
    vectors = nm([[4, 0, 0], [0, 4, 0]])
    report = sections(xyz, nm([-1.5, -2, 0]), vectors, "1 nm", grid_spacing="0.02 nm")
    low, area, high = bounds(report)[0, 0]
    # Two unit disks one unit apart share two circular segments.
    expected = 2 * np.pi - (2 * np.pi / 3 - np.sqrt(3) / 2)
    assert low <= expected <= high
    assert abs(area - expected) < 0.005
    half = sections(xyz, nm([0, -2, 0]), vectors, "1 nm", selection=[0])
    assert bounds(half)[0, 0, 0] <= np.pi / 2 <= bounds(half)[0, 0, 2]


def test_periodic_duplicate_across_two_seams_and_rigid_rotation():
    box = np.diag([4.0, 6.0, 8.0])
    atom = np.array([3.97, 5.99, 0.5])
    xyz = np.array([[atom, atom - box[0] - box[1]]])
    args = dict(grid_spacing="0.025 nm", pbc=True)
    single = sections(
        nm(xyz), nm([0, 0, 0]), nm(box[:2]), "1 nm", selection=[0], box=nm(box), **args
    )
    duplicate = sections(
        nm(xyz), nm([0, 0, 0]), nm(box[:2]), "1 nm", box=nm(box), **args
    )
    np.testing.assert_array_equal(bounds(single), bounds(duplicate))
    low, _, high = bounds(single)[0, 0]
    assert low <= 3 * np.pi / 4 <= high
    rotation = np.array([[0.6, 0.8, 0], [-0.48, 0.36, 0.8], [0.64, -0.48, 0.6]])
    shift = np.array([2.0, 3.0, 4.0])
    source = Structures(
        coordinates=nm(xyz @ rotation + shift), box=nm((box @ rotation)[None])
    )
    rotated = sections(source, nm(shift), nm(box[:2] @ rotation), "10 angstrom", **args)
    np.testing.assert_allclose(bounds(duplicate), bounds(rotated), atol=1e-14)
    np.testing.assert_array_equal(rotated["grid_shape"], duplicate["grid_shape"])


def test_oblique_triclinic_patch_against_explicit_periodic_images():
    box = np.array([[2.0, 0.0, 0.0], [0.7, 2.0, 0.0], [0.3, 0.5, 2.0]])
    vectors = np.array([[1.5, 0.5, 0.8], [-0.3, 1.6, 0.3]])
    origin = np.array([1.4, 0.9, 1.6])
    atoms = np.array([[0.05, 0.1, 0.2], [1.9, 1.7, 1.8]])
    radii = np.array([0.63, 0.4])
    result = sections(
        nm(atoms[None]),
        nm(origin),
        nm(vectors),
        nm(radii),
        grid_spacing="0.08 nm",
        pbc=True,
        box=nm(box),
    )
    shape = result["grid_shape"][0, 0]
    edges = vectors / shape[:, None]
    centers = origin + (np.indices(shape).reshape(2, -1).T + 0.5) @ edges
    images = np.array(list(product(range(-2, 3), repeat=3))) @ box
    distances = np.linalg.norm(
        centers[:, None, None] - atoms[None, :, None] - images[None, None, :], axis=-1
    )
    margin = (radii - distances.min(axis=2)).max(axis=1)
    delta = max(
        np.linalg.norm([i, j] @ edges) for i, j in product((-0.5, 0.5), repeat=2)
    )
    expected = np.array(
        [(margin >= t).mean() for t in (delta, 0, -delta)]
    ) * np.linalg.norm(np.cross(*vectors))
    np.testing.assert_allclose(bounds(result)[0, 0], expected, atol=1e-14)


def test_reordered_axes_and_moving_planes_with_detached_results():
    xyz = nm([[[0, 0, 0], [0, 0, 2]], [[0, 0, 0.5], [0, 0, 2]]])
    source = Structures(coordinates=xyz)
    origins = nm([[[-1, -1, 0]], [[-1, -1, 2]], [[-1, -1, 0]]])
    vectors = nm([[2, 0, 0], [0, 2, 0]])
    report = sections(
        source,
        origins,
        vectors,
        nm([0.5, 1.0, 1.0]),
        selection=[1, 0, 0],
        structure_indices=[1, 0, 1],
        grid_spacing="0.05 nm",
    )
    assert report["atom_indices"].tolist() == [1, 0, 0]
    assert report["structure_indices"].tolist() == [1, 0, 1]
    areas = bounds(report)[:, 0]
    expected = np.pi * np.array([0.75, 0.25, 0.75])
    assert np.all(areas[:, 0] <= expected) and np.all(expected <= areas[:, 2])
    np.testing.assert_equal(areas[0], areas[2])
    np.testing.assert_array_equal(
        puw.get_value(report["plane_origins"], to_unit="nm"),
        puw.get_value(origins, to_unit="nm"),
    )
    assert sections(source, origins[0], vectors, "1 nm", structure_indices=[])[
        "area"
    ].shape == (0, 1)
    assert np.all(
        bounds(sections(source, origins[0], vectors, "1 nm", selection=[])) == 0
    )


@pytest.mark.parametrize(
    "field,value",
    [
        ("radii", [-1]),
        ("radii", nm([1, 2])),
        ("radii", nm(0)),
        ("radii", puw.quantity(1, "ps")),
        ("plane_origins", nm([0, 0, np.nan])),
        ("plane_origins", np.zeros(3)),
        ("plane_vectors", nm([[1, 1, 0], [2, 2, 0]])),
        ("plane_vectors", nm([[1, 0, 0]])),
        ("grid_spacing", "0 nm"),
        ("grid_spacing", "0.000001 nm"),
        ("grid_spacing", 0.1),
        ("structure_indices", [False]),
        ("selection", [True, 0]),
        ("box", nm(np.eye(3))),
    ],
)
def test_refuse_invalid_inputs(field, value):
    args = dict(
        plane_origins=nm([0, 0, 0]),
        plane_vectors=nm([[1, 0, 0], [0, 1, 0]]),
        radii="1 nm",
    )
    args[field] = value
    with pytest.raises(ArgumentError):
        sections(nm([[[0, 0, 0]]]), **args)


def test_missing_cell_singular_cell_and_budget(monkeypatch):
    args = (nm([[[0, 0, 0]]]), nm([0, 0, 0]), nm([[1, 0, 0], [0, 1, 0]]), "1 nm")
    with pytest.raises(msm.StructuralInconsistencyError):
        sections(*args, pbc=True)
    with pytest.raises(msm.StructuralInconsistencyError):
        sections(*args, pbc=True, box=nm(np.zeros((3, 3))))
    monkeypatch.setattr(msm.configure, "max_ram_usage", 100)
    with pytest.raises(MemoryBudgetExceededError):
        sections(*args)


def test_streamed_chunks_keep_the_requested_plane_and_cell_axes(monkeypatch):
    from molsysmt._private.execution import ChunkedExecutor

    xyz = np.zeros((80, 2, 3))
    xyz[:, 0, 2] = np.linspace(0, 1, 80)
    xyz[:, 1, 2] = 2
    source = Structures(coordinates=nm(xyz), box=nm(np.tile(4 * np.eye(3), (80, 1, 1))))
    positions = [79, 0, 79, *range(1, 78)]
    args = dict(
        plane_origins=nm(np.tile([-1, -1, 0], (80, 1, 1))),
        plane_vectors=nm([[2, 0, 0], [0, 2, 0]]),
        radii=nm([0.9, 0.2]),
        structure_indices=positions,
        pbc=True,
        grid_spacing="0.25 nm",
    )
    expected = sections(source, **args)
    visited = []
    original = ChunkedExecutor._get_form_iterator

    def observe(self, structure_indices, chunk_size):
        visited.append(chunk_size)
        return original(self, structure_indices, chunk_size)

    monkeypatch.setattr(ChunkedExecutor, "_get_form_iterator", observe)
    monkeypatch.setattr(msm.configure, "max_ram_usage", 90_000)
    streamed = sections(source, **args)
    assert visited and 0 < visited[0] < len(positions)
    np.testing.assert_array_equal(bounds(streamed), bounds(expected))
    np.testing.assert_array_equal(streamed["structure_indices"], positions)


def test_recorda_reopens_the_effective_geometry_and_results(monkeypatch, tmp_path):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    source = nm([[[0, 0, 0], [0, 1, 0]]])
    report, receipt = sections(
        source,
        nm([-1, -1, 0]),
        nm([[2, 0, 0], [0, 2, 0]]),
        puw.quantity([2, 4], "angstrom"),
        selection=[1, 0],
        grid_spacing="1 angstrom",
        return_recorda=True,
    )
    reopened = recorda.inspect_operation(receipt.journal_path, receipt.operation_id)
    outputs = reopened.operations[0]["outputs"]
    assert outputs["section_axes"] == {"atom_indices": [1, 0], "structure_indices": [0]}
    facts = outputs["sphere_sections"]
    assert facts["radii_nm"]["first_values"] == [0.2, 0.4]
    assert facts["grid_shape"]["first_values"] == [20, 20]
    assert facts["requested_spacing_nm"] == 0.1
    np.testing.assert_allclose(
        facts["lower_area_upper_nm2"]["first_values"], bounds(report).ravel()
    )
