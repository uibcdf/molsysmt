"""Build assemblies from the requested structures, preserving positional order."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt.native import Structures
from tests.native.test_molsys import build_minimal_molsys


def _operation(chains):
    return {
        "chain_indices": chains,
        "rotations": [
            np.eye(3),
            np.array([[0.0, -1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]]),
        ],
        "translations": puw.quantity([[0.0, 0.0, 0.0], [10.0, 20.0, 30.0]], "angstrom"),
    }


@pytest.fixture
def molsys():
    result = build_minimal_molsys(3)
    result.structures = Structures(
        coordinates=result.structures.coordinates,
        time=puw.quantity([5.0, 15.0, 40.0], "ps"),
        structure_id=["label-A", "label-B", "label-C"],
        occupancy=np.arange(1, 13).reshape(3, 4) / 12,
        bioassembly={"1": _operation([0, 1])},
    )
    return result


def _assert_selected_geometry(assembled, indices, atom_indices):
    source = np.arange(36.0).reshape(3, 4, 3)[indices][:, atom_indices]
    rotated = np.stack([-source[:, :, 1], source[:, :, 0], source[:, :, 2]], axis=-1)
    expected = np.concatenate([source, rotated + [1.0, 2.0, 3.0]], axis=1)
    np.testing.assert_allclose(
        puw.get_value(assembled.structures.get_coordinates(), to_unit="nm"),
        expected,
        rtol=0,
        atol=1e-13,
    )
    assert assembled.structures.structure_id.tolist() == [
        ["label-A", "label-B", "label-C"][index] for index in indices
    ]
    np.testing.assert_allclose(
        puw.get_value(assembled.structures.get_time(), to_unit="ps"),
        np.array([5.0, 15.0, 40.0])[indices],
    )
    assert assembled.topology.n_atoms == len(atom_indices) * 2
    occupancy = (np.arange(1, 13).reshape(3, 4) / 12)[indices][:, atom_indices]
    np.testing.assert_array_equal(
        assembled.structures.occupancy, np.concatenate([occupancy, occupancy], axis=1)
    )


@pytest.mark.parametrize(
    "chains,atoms",
    [
        pytest.param([0, 1], [0, 1, 2, 3], id="common-chains"),
        pytest.param([[0, 1], [0, 1]], [0, 1, 2, 3], id="repeated-chains"),
        pytest.param([1], [2, 3], id="common-single-chain"),
        pytest.param([[1], [1]], [2, 3], id="repeated-single-chain"),
    ],
)
@pytest.mark.parametrize(
    "selection,indices",
    [(2, [2]), ([2, 0, 2], [2, 0, 2]), ("all", [0, 1, 2])],
)
def test_explicit_structure_selection_preserves_geometry_and_metadata(
    molsys, chains, atoms, selection, indices
):
    with puw.context(standard_units=["angstrom", "ns", "kcal/mol", "K"]):
        assembled = msm.build.make_bioassembly(
            molsys,
            bioassembly=_operation(chains),
            structure_indices=selection,
        )
    _assert_selected_geometry(assembled, indices, atoms)
    np.testing.assert_array_equal(
        puw.get_value(molsys.structures.get_coordinates(), to_unit="nm"),
        np.arange(36.0).reshape(3, 4, 3),
    )


@pytest.mark.parametrize("assembly", [None, "1"])
def test_stored_assembly_preserves_nonconsecutive_structure_selection(molsys, assembly):
    assembled = msm.build.make_bioassembly(
        molsys,
        bioassembly=assembly,
        structure_indices=[2, 0, 2],
    )
    _assert_selected_geometry(assembled, [2, 0, 2], [0, 1, 2, 3])


def test_default_selection_keeps_first_structure(molsys):
    assembled = msm.build.make_bioassembly(molsys)
    _assert_selected_geometry(assembled, [0], [0, 1, 2, 3])


@pytest.mark.parametrize("to_form", [None, "molsysmt.MolSys"])
def test_h5msm_input_keeps_selected_structure_order(molsys, tmp_path, to_form):
    filename = tmp_path / "source.h5msm"
    msm.h5msm.write(molsys, filename)
    original = filename.read_bytes()
    assembled = msm.build.make_bioassembly(
        filename,
        bioassembly="1",
        structure_indices=[2, 0, 2],
        to_form=to_form,
    )
    assert msm.get_form(assembled) == "molsysmt.MolSys"
    _assert_selected_geometry(assembled, [2, 0, 2], [0, 1, 2, 3])
    assert filename.read_bytes() == original


@pytest.mark.parametrize("chains", [[0, 1], [[0, 1], [0, 1]]])
@pytest.mark.parametrize("indices", [[3], [-1]])
def test_invalid_structure_indices_are_not_silently_ignored(molsys, chains, indices):
    with pytest.raises(msm.ArgumentError):
        msm.build.make_bioassembly(
            molsys,
            bioassembly=_operation(chains),
            structure_indices=indices,
        )


def test_report_maps_a_source_chain_twice_with_its_declared_transforms(molsys):
    assembly = _operation([[1], [1]])
    result = msm.build.make_bioassembly(
        molsys, bioassembly=assembly, structure_indices=[2, 0, 2], return_report=True
    )
    assembled, report = result["molecular_system"], result["report"]
    assert report["assembly_id"] is None
    np.testing.assert_array_equal(report["source_structure_indices"], [2, 0, 2])
    np.testing.assert_array_equal(report["output_structure_indices"], [0, 1, 2])
    copies = report["chain_copies"]
    assert [copy["source_chain_index"] for copy in copies] == [1, 1]
    assert [copy["operation_index"] for copy in copies] == [0, 1]
    assert [copy["output_chain_index"] for copy in copies] == [0, 1]
    assert len({copy["output_chain_id"] for copy in copies}) == 2
    assert [op["is_identity"] for op in report["operations"]] == [True, False]

    xyz = puw.get_value(molsys.structures.coordinates, to_unit="nm")[[2, 0, 2]]
    actual = puw.get_value(assembled.structures.coordinates, to_unit="nm")
    for index, copy in enumerate(copies):
        src_atoms, dst_atoms = copy["atom_correspondence"].T
        np.testing.assert_array_equal(src_atoms, [2, 3])
        np.testing.assert_array_equal(dst_atoms, [2 * index, 2 * index + 1])
        operation = report["operations"][copy["operation_index"]]
        rotation = operation["rotation"]
        translation = puw.get_value(operation["translation"], to_unit="nm")
        np.testing.assert_array_equal(rotation, assembly["rotations"][index])
        np.testing.assert_array_equal(
            translation, puw.get_value(assembly["translations"][index], to_unit="nm")
        )
        np.testing.assert_allclose(
            actual[:, dst_atoms],
            xyz[:, src_atoms] @ rotation.T + translation,
            rtol=0,
            atol=1e-13,
        )


def test_report_refuses_non_native_axes(molsys):
    with pytest.raises(NotImplementedError, match="native MolSys axes"):
        msm.build.make_bioassembly(
            molsys, to_form="molsysmt.Structures", return_report=True
        )


@pytest.mark.parametrize("chains", [[[0], [2]], [[0], []], []])
def test_invalid_late_scope_raises_before_extraction(molsys, chains, monkeypatch):
    monkeypatch.setattr(
        msm.basic, "extract", lambda *a, **k: pytest.fail("Partial assembly")
    )
    with pytest.raises(msm.ArgumentError):
        msm.build.make_bioassembly(molsys, bioassembly=_operation(chains))


def test_variable_scopes_with_repeated_frames_and_interleaved_atoms(
    molsys, tmp_path, monkeypatch
):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    source = msm.permute_atoms(molsys, [2, 0, 3, 1])
    source.topology.chains["chain_id"] = "A"
    operation = _operation([[0], [1, 0]])
    rows = [2, 0, 2]
    xyz = puw.get_value(source.structures.coordinates, to_unit="nm").copy()
    result, view = msm.build.make_bioassembly(
        source,
        bioassembly=operation,
        structure_indices=rows,
        return_report=True,
        return_recorda=True,
    )
    out = result["molecular_system"]
    copies = result["report"]["chain_copies"]
    assert [c["operation_index"] for c in copies] == [0, 1, 1]
    assert [c["source_chain_index"] for c in copies] == [0, 0, 1]
    assert [c["output_chain_id"] for c in copies] == ["A", "B", "C"]
    selected = np.flatnonzero(source.topology.atoms.chain_index == 0)
    expected = np.concatenate(
        [xyz[rows][:, selected], xyz[rows] @ operation["rotations"][1].T + [1, 2, 3]],
        axis=1,
    )
    np.testing.assert_allclose(
        puw.get_value(out.structures.coordinates, to_unit="nm"), expected
    )
    np.testing.assert_array_equal(
        out.structures.occupancy,
        source.structures.occupancy[rows][:, [*selected, 0, 1, 2, 3]],
    )
    np.testing.assert_array_equal(
        puw.get_value(source.structures.coordinates, to_unit="nm"), xyz
    )
    for copy in copies:
        src, dst = copy["atom_correspondence"].T
        np.testing.assert_array_equal(
            src,
            np.flatnonzero(
                source.topology.atoms.chain_index == copy["source_chain_index"]
            ),
        )
        np.testing.assert_array_equal(
            dst,
            np.flatnonzero(
                out.topology.atoms.chain_index == copy["output_chain_index"]
            ),
        )
        np.testing.assert_array_equal(
            dst, np.arange(len(src)) if not copy["operation_index"] else src + 2
        )
    saved = recorda.inspect_operation(view.journal_path, view.operation_id).operations[
        0
    ]["outputs"]
    assert saved["assembly_selection"]["chain_indices"] == [0, 1]
    assert [
        op["source_chain_indices"] for op in saved["bioassembly"]["operations"]
    ] == [[0], [1, 0]]


def test_report_uses_chain_indices_for_interleaved_atoms_with_repeated_labels(molsys):
    source = msm.permute_atoms(molsys, [2, 0, 3, 1])
    source.topology.chains["chain_id"] = "A"
    assembly = msm.build.make_bioassembly(
        source, bioassembly=_operation([0, 1]), return_report=True
    )
    copies = assembly["report"]["chain_copies"]
    assert [copy["source_chain_id"] for copy in copies] == ["A"] * 4
    assert [copy["source_chain_index"] for copy in copies] == [0, 1, 0, 1]
    assert [copy["output_chain_id"] for copy in copies] == ["A", "B", "C", "D"]
    for index, copy in enumerate(copies):
        atoms = msm.select(
            source, selection=f"chain_index=={copy['source_chain_index']}"
        )
        assert np.diff(atoms).tolist() == [2]
        np.testing.assert_array_equal(copy["atom_correspondence"][:, 0], atoms)
        assembled = assembly["molecular_system"]
        expected = msm.select(assembled, selection=f"chain_index=={index}")
        np.testing.assert_array_equal(copy["atom_correspondence"][:, 1], expected)


@pytest.mark.parametrize("label", ["A", "occupancy"])
@pytest.mark.parametrize("report", [False, True])
def test_assembly_moves_alternate_observations_before_resolution(molsys, label, report):
    """A copied observation stays in the coordinate frame of its operator."""
    rows = [2, 0, 2]
    molsys.structures.b_factor = puw.quantity(np.full((3, 4), 0.2), "nm**2")
    sites = [
        {
            atom: dict(
                location_id=["A", "B"][:n],
                atom_id=[str(10 * atom + k) for k in range(n)],
                occupancy=np.array([0.4, 0.6])[:n],
                b_factor=puw.quantity([11.0, 22.0][:n], "angstrom**2"),
                coordinates=puw.quantity(
                    [[atom, 4 + row, 5], [6 + row, 7, 8]][:n], "angstrom"
                ),
            )
            for atom, n in [(0, 1), (2, 2), (3, 1)]
        }
        for row in range(3)
    ]
    molsys.structures.alternate_location = sites
    before = msm.copy(molsys)
    kwargs = dict(bioassembly=_operation([1]), structure_indices=rows)
    with puw.context(standard_units=["angstrom", "ns", "kcal/mol", "K"]):
        result = msm.build.make_bioassembly(molsys, **kwargs, return_report=report)
    if report:
        np.testing.assert_array_equal(
            result["report"]["chain_copies"][1]["atom_correspondence"], [[2, 2], [3, 3]]
        )
        result = result["molecular_system"]
    actual = result.structures.alternate_location
    for row, original in enumerate(rows):
        assert set(actual[row]) == {0, 1, 2, 3}
        for atom in (2, 3):
            src = before.structures.alternate_location[original][atom]
            xyz = puw.get_value(src["coordinates"], to_unit="angstrom")
            np.testing.assert_array_equal(
                puw.get_value(sites[original][atom]["coordinates"], to_unit="angstrom"),
                xyz,
            )
            for target in (atom - 2, atom):
                site = actual[row][target]
                expected = (
                    xyz if target < 2 else xyz[:, [1, 0, 2]] * [-1, 1, 1] + [10, 20, 30]
                )
                np.testing.assert_allclose(
                    puw.get_value(site["coordinates"], to_unit="angstrom"), expected
                )
                for field in ("atom_id", "location_id", "occupancy"):
                    np.testing.assert_array_equal(site[field], src[field])
                np.testing.assert_allclose(
                    puw.get_value(site["b_factor"], to_unit="angstrom**2"),
                    [11, 22][: len(xyz)],
                )
    resolve = msm.build.solve_atoms_with_alternate_location
    resolve(before, location_id=label)
    expected = msm.build.make_bioassembly(before, **kwargs)
    resolve(result, location_id=label)
    for field, unit in (("coordinates", "nm"), ("b_factor", "nm**2")):
        np.testing.assert_allclose(
            puw.get_value(getattr(result.structures, field), to_unit=unit),
            puw.get_value(getattr(expected.structures, field), to_unit=unit),
        )
    np.testing.assert_array_equal(
        result.structures.occupancy, expected.structures.occupancy
    )
    assert msm.get(result, element="atom", atom_id=True) == msm.get(
        expected, element="atom", atom_id=True
    )


@pytest.mark.parametrize("chains, count", [([1], 8), ([[0], [1]], 4)])
def test_alternate_observations_counted_per_structure_and_copy(
    molsys, tmp_path, chains, count
):
    recorda = pytest.importorskip("recorda")
    molsys.structures.alternate_location = [
        {},
        {},
        {
            2: {
                "coordinates": puw.quantity([[0, 0, 0], [1, 2, 3]], "nm"),
                "location_id": ["A", "B"],
            }
        },
    ]
    with recorda.session("assembly", path=tmp_path / "events"):
        _, view = msm.build.make_bioassembly(
            molsys,
            bioassembly=_operation(chains),
            structure_indices=[2, 0, 2],
            return_recorda=True,
        )
    operation = recorda.inspect_operation(
        tmp_path / "events", view.operation_id
    ).operations[0]
    assert (
        operation["outputs"]["bioassembly"]["n_transformed_alternate_positions"]
        == count
    )
