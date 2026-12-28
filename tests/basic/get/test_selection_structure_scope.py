"""Check the structure axis of public queries, selections and masks."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import ArgumentError
from molsysmt.native import MolSys, Structures


@pytest.mark.parametrize("argument", ["selection", "mask"])
def test_spatial_scope_uses_requested_structure(argument):
    molsys = MolSys(n_atoms=3)
    coordinates = np.zeros((2, 3, 3))
    coordinates[:, :, 0] = [[0, 0.1, 2], [0, 2, 0.1]]
    molsys.structures = Structures(
        coordinates=msm.pyunitwizard.quantity(coordinates, "nm")
    )
    scope = {argument: "atom_index != 0 within 0.3 nm of atom_index == 0"}
    first = msm.get(
        molsys, element="atom", structure_indices=0, atom_index=True, **scope
    )
    second = msm.get(
        molsys, element="atom", structure_indices=1, atom_index=True, **scope
    )
    assert first == [1]
    assert second == [2]


@pytest.fixture(
    params=[
        "molsysmt.MolSys",
        "molsysmt.MolSysDict",
        "molsysmt.MolSysBuilder",
        "string:pdb_text",
    ]
)
def two_structures(request, builder_trajectory_molsys):
    source = msm.extract(builder_trajectory_molsys, structure_indices=[0, 1])
    return msm.convert(source, to_form=request.param)


@pytest.mark.parametrize(
    "selection, rows",
    [("all", [0, 1]), (1, [1]), ([], []), ([1, 0], [1, 0]), ([1, 0, 1], [1, 0, 1])],
)
def test_structure_count_agrees_with_requested_rows(two_structures, selection, rows):
    count = msm.get(two_structures, structure_indices=selection, n_structures=True)
    assert count == len(rows)
    result = msm.get(
        two_structures,
        structure_indices=selection,
        n_structures=True,
        structure_index=True,
        coordinates=True,
        output_type="dictionary",
    )
    assert result["n_structures"] == count
    assert list(result["structure_index"]) == rows
    coordinates = msm.pyunitwizard.get_value(result["coordinates"], to_unit="nm")
    assert coordinates.shape == (count, 4, 3)
    np.testing.assert_allclose(coordinates[:, 0, 1], np.array(rows) * 0.1)


def test_structure_count_checks_source_bounds(two_structures):
    with pytest.raises(ArgumentError, match="structure_indices"):
        msm.get(two_structures, structure_indices=[2], n_structures=True)


def test_structure_ids_on_composed_gromacs_trajectory():
    files = msm.systems["187L GROMACS"]
    system = msm.convert([files["187l.tpr"], files["187l.trr"]])
    labels = ["0", "10", "20"]
    assert msm.get(system, structure_id=True) == labels

    for rows in ([2, 0, 2], [2, 0], [0], []):
        requested = msm.get(
            system,
            structure_indices=rows,
            structure_index=True,
            structure_id=True,
            output_type="dictionary",
        )
        assert list(requested["structure_index"]) == rows
        assert requested["structure_id"] == [labels[i] for i in rows]

    selected = msm.extract(system, structure_indices=[2, 0, 2])
    assert msm.get(selected, structure_id=True) == ["20", "0", "20"]
    assert msm.get(system, structure_id=True) == labels


@pytest.mark.parametrize("container", [list, tuple, np.asarray])
def test_native_structure_id_selection_preserves_labels(container):
    source = Structures()
    source.structure_id = container(["003", "model", "003"])
    rows = [1, 2, 1]
    expected = ["model", "003", "model"]
    selected = source.get_structure_id(structure_indices=rows)
    assert list(selected) == expected
    if not isinstance(selected, tuple):
        selected[0] = "edit"
    assert msm.get(source, structure_indices=rows, structure_id=True) == expected
    assert list(source.extract(structure_indices=rows).structure_id) == expected
    assert list(source.get_structure_id(structure_indices=[])) == []
    assert source.get_structure_id(structure_indices=None) is None
    assert list(source.get_structure_id()) == ["003", "model", "003"]


def test_missing_native_ids_stay_absent(builder_trajectory_molsys):
    source = builder_trajectory_molsys.structures
    source.structure_id = None
    assert source.get_structure_id() is None
    assert source.get_structure_id(structure_indices=[2, 0, 2]) is None
    assert source.extract(structure_indices=[2, 0, 2]).structure_id is None


def test_native_count_follows_structure_indices(builder_trajectory_molsys):
    rows = [2, 0, 2, 1]
    count, indices = builder_trajectory_molsys.get(
        structure_indices=rows, n_structures=True, structure_index=True
    )
    assert count == len(rows)
    assert list(indices) == rows


def test_native_count_without_requesting_structure_data(builder_trajectory_molsys):
    assert builder_trajectory_molsys.get(structure_indices=None, n_structures=True) == 3
    assert MolSys(n_atoms=2).get(n_structures=True) == 0
    topology_only = MolSys._from_partial_domains(
        topology=builder_trajectory_molsys.topology.copy()
    )
    assert topology_only.get(n_structures=True) is None


@pytest.mark.parametrize(
    "form", ["molsysmt.Structures", "molsysmt.MolSysBuilder", "string:pdb_text"]
)
def test_suppressed_structure_query_is_consistent(builder_trajectory_molsys, form):
    source = msm.convert(builder_trajectory_molsys, to_form=form)
    assert msm.get(source, structure_indices=None, n_structures=True) is None
    assert msm.get(
        source, structure_indices=None, n_structures=True, coordinates=True
    ) == [None, None]


def test_builder_selects_all_structural_fields_in_the_same_order(
    builder_trajectory_molsys,
):
    builder = msm.convert(builder_trajectory_molsys, to_form="molsysmt.MolSysBuilder")
    rows = [2, 0, 2, 1]
    result = msm.get(
        builder,
        structure_indices=rows,
        structure_id=True,
        time=True,
        box=True,
        output_type="dictionary",
    )
    assert result["structure_id"] == ["2", "0", "2", "1"]
    np.testing.assert_array_equal(
        msm.pyunitwizard.get_value(result["time"], to_unit="ps"), rows
    )
    assert result["box"].shape == (len(rows), 3, 3)


def test_native_system_adapter_projects_occupancy(builder_trajectory_molsys):
    from molsysmt.form import molsysmt_MolSys

    occupancy = np.arange(12, dtype=float).reshape(3, 4) / 12
    msm.set(builder_trajectory_molsys, element="atom", occupancy=occupancy)
    rows = [2, 0, 2, 1]
    result = molsysmt_MolSys.get_occupancy_from_system(
        builder_trajectory_molsys, structure_indices=rows
    )
    np.testing.assert_array_equal(result, occupancy[rows])
