"""Checking MDAnalysis selections against the requested provider geometry."""

import numpy as np
import pytest

import molsysmt as msm


@pytest.fixture
def universe():
    mda = pytest.importorskip("MDAnalysis")
    item = mda.Universe.empty(2)
    item.add_TopologyAttr("ids", [17, 42])
    item.add_TopologyAttr("types", ["C", "C"])
    item.load_new(
        np.array([[[0.5, 0, 0], [9.5, 0, 0]], [[9.5, 0, 0], [0.5, 0, 0]]] * 2),
        dimensions=np.array([[30, 30, 30, 90, 90, 90], [10, 10, 10, 90, 90, 90]] * 2),
    )
    return item


def test_mdanalysis_coordinate_query_reads_requested_structure(universe):
    query = "prop x > 4"
    universe.trajectory[1]
    expected = universe.select_atoms(query).indices.tolist()
    universe.trajectory[0]

    assert expected == [0]
    assert (
        msm.select(universe, query, syntax="MDAnalysis", structure_indices=[1])
        == expected
    )
    assert universe.trajectory.frame == 0
    assert msm.select(universe, query, syntax="MDAnalysis") == [1]


def test_mdanalysis_geometric_query_uses_requested_periodic_cell(universe):
    query = "around 2 index 0"
    universe.trajectory[1]
    assert universe.select_atoms(query, periodic=False).indices.tolist() == []
    expected = universe.select_atoms(query).indices.tolist()
    universe.trajectory[0]
    assert universe.select_atoms(query).indices.tolist() == []

    assert expected == [1]
    assert (
        msm.select(universe, query, syntax="MDAnalysis", structure_indices=1)
        == expected
    )
    np.testing.assert_array_equal(universe.dimensions, [30, 30, 30, 90, 90, 90])


def test_mdanalysis_explicit_structures_require_matching_atom_indices(universe):
    query = "prop x > 4"

    assert msm.select(
        universe, query, syntax="MDAnalysis", structure_indices=[3, 1, 3]
    ) == [0]
    assert universe.trajectory.frame == 0
    with pytest.raises(msm.ArgumentError, match="different atom indices"):
        msm.select(universe, query, syntax="MDAnalysis", structure_indices=[1, 0])
    assert universe.trajectory.frame == 0


def test_mdanalysis_rejects_an_explicit_empty_structure_scope(universe):
    with pytest.raises(msm.ArgumentError, match="at least one available structure"):
        msm.select(universe, "prop x > 4", syntax="MDAnalysis", structure_indices=[])
    assert universe.trajectory.frame == 0


def test_mdanalysis_parser_error_restores_the_source_cursor(universe, monkeypatch):
    from MDAnalysis.exceptions import SelectionError

    provider_select = universe.select_atoms

    def query_at_requested_frame(expression):
        assert universe.trajectory.frame == 1
        return provider_select(expression)

    monkeypatch.setattr(universe, "select_atoms", query_at_requested_frame)
    with pytest.raises(msm.ArgumentError) as error:
        msm.select(
            universe, "unknown_keyword", syntax="MDAnalysis", structure_indices=[1]
        )
    assert isinstance(error.value.__cause__, SelectionError)
    assert universe.trajectory.frame == 0


def test_mdanalysis_atom_group_selection_keeps_source_atom_order(universe):
    reordered = universe.atoms[[1, 0]]

    assert msm.select(
        reordered, "prop x > 4", syntax="MDAnalysis", structure_indices=[1]
    ) == [1]
    assert universe.trajectory.frame == 0


@pytest.mark.parametrize("operation", [msm.extract, msm.convert])
def test_mdanalysis_geometry_keeps_its_structure_scope_in_subset_routes(
    universe, operation
):
    options = {"to_form": "MDAnalysis.Universe"} if operation is msm.convert else {}
    result = operation(
        universe,
        selection="prop x > 4",
        syntax="MDAnalysis",
        structure_indices=[1],
        **options,
    )

    assert result.atoms.ids.tolist() == [17]
    assert result.atoms.positions[0, 0] == 9.5
    assert universe.trajectory.frame == 0


def test_mdanalysis_extraction_records_the_effective_query_scope(
    universe, tmp_path, monkeypatch
):
    recorda = pytest.importorskip("recorda")
    if not hasattr(recorda, "call"):
        pytest.skip("Requires per-call provenance.")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))

    _, receipt = msm.extract(
        universe,
        selection="prop x > 4",
        syntax="MDAnalysis",
        structure_indices=[1],
        return_recorda=True,
    )

    evidence = receipt.operations[0]["outputs"]
    assert evidence["mdanalysis_selection"]["engine"] == "MDAnalysis"
    assert evidence["mdanalysis_selection_axes"] == {
        "structure_indices": [1],
        "atom_indices": [0],
    }
    assert (
        recorda.inspect_operation(receipt.journal_path, receipt.operation_id) == receipt
    )
