"""Public scalar columns retain coverage and follow native structure operations."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError
from molsysmt.native import MolSys, Structures


def test_column_query_distinguishes_zero_from_missing_and_detaches_metadata():
    structures = Structures(structure_id=[17, 24, 31])
    provenance = {"run": {"id": "ranking"}}
    structures.set_column(
        "rank", np.array([0, 4], dtype=np.int32), [2, 0], source=provenance
    )
    provenance["run"]["id"] = "modified"
    indices = np.array([2, 1, 2, 0])
    result = structures.get_column("rank", indices)
    indices[0] = 0

    assert structures.column_names == ("rank",)
    assert result["structure_indices"].tolist() == [2, 1, 2, 0]
    assert result["values"].tolist() == [0, 0, 0, 4]
    assert result["values"].dtype == np.dtype("int32")
    assert result["covered"].tolist() == [True, False, True, True]
    assert result["current"].tolist() == [True, False, True, True]
    assert result["source"] == {"run": {"id": "ranking"}}
    result["values"][0] = 9
    assert structures.get_column("rank", 2)["values"].tolist() == [0]

    empty = structures.get_column("rank", [])
    assert empty["values"].shape == empty["covered"].shape == (0,)
    assert empty["values"].dtype == np.dtype("int32")


@pytest.mark.parametrize(
    ("values", "selection", "source"),
    [
        ([1, 2], [0, 0], None),
        ([1], [0, 1], None),
        ([[1, 2]], [0], None),
        ([1j], [0], None),
        ([1], [0], {"invalid": float("nan")}),
    ],
)
def test_invalid_column_replacement_keeps_the_previous_values(
    values, selection, source
):
    structures = Structures(structure_id=[0, 1])
    structures.set_column("score", [0.0, -0.5])
    with pytest.raises(ArgumentError):
        structures.set_column("score", values, selection, source=source)
    assert structures.get_column("score")["values"].tolist() == [0.0, -0.5]


def test_geometry_edits_are_local_and_preserve_provenance():
    molsys = MolSys(n_atoms=2)
    molsys.structures = Structures(
        coordinates=puw.quantity(np.zeros((3, 2, 3)), "nm"),
        box=puw.quantity(np.tile(np.eye(3), (3, 1, 1)), "nm"),
    )
    data = molsys.structures
    data.set_column(
        "binding",
        puw.quantity([-0.5, 0.0], "kcal/mol"),
        [0, 2],
        depends_on_geometry=True,
        source={"evaluation": "original"},
    )
    data.set_column("replica", ["A", "B", "A"])
    original = molsys.copy(deep=False)

    with pytest.raises(StructuralInconsistencyError):
        data.coordinates = puw.quantity(np.zeros((2, 2, 3)), "nm")
    assert data.get_column("binding")["current"].tolist() == [True, False, True]

    msm.set(
        molsys,
        structure_indices=[0],
        coordinates=puw.quantity(np.ones((1, 2, 3)), "nm"),
    )
    result = data.get_column("binding")
    assert result["covered"].tolist() == [True, False, True]
    assert result["current"].tolist() == [False, False, True]
    assert result["source"] == {"evaluation": "original"}
    np.testing.assert_array_equal(
        puw.get_value(result["values"], to_unit="kcal/mol"), [-0.5, 0.0, 0.0]
    )

    data.set_box(structure_indices=[2], value=puw.quantity(2 * np.eye(3)[None], "nm"))
    assert data.get_column("binding")["current"].tolist() == [False, False, False]
    assert data.get_column("replica")["current"].tolist() == [True, True, True]
    assert original.structures.get_column("binding")["current"].tolist() == [
        True,
        False,
        True,
    ]

    extracted = original.structures.extract(
        atom_indices=[1], structure_indices=[2, 0, 2]
    )
    assert extracted.get_column("binding")["covered"].tolist() == [True, True, True]
    assert extracted.get_column("binding")["current"].tolist() == [False, False, False]
    extracted.remove_column("binding")
    assert original.structures.column_names == ("binding", "replica")


def test_append_keeps_both_columns_and_marks_uncovered_rows():
    left = Structures(structure_id=[55, 56])
    right = Structures(structure_id=[57, 58])
    left.set_column("score", [-0.3, 0.0])
    right.set_column("score", [-0.5], [1])
    right.set_column("selected", [False, True])

    left.append_structures(right, structure_indices=[1, 0, 1])
    score = left.get_column("score")
    assert score["values"].tolist() == [-0.3, 0.0, -0.5, 0.0, -0.5]
    assert score["covered"].tolist() == [True, True, True, False, True]
    selected = left.get_column("selected")
    assert selected["values"].tolist() == [False, False, True, False, True]
    assert selected["covered"].tolist() == [False, False, True, True, True]

    right.set_column("score", [1.0, 2.0], source={"evaluation": "other"})
    with pytest.raises(StructuralInconsistencyError, match="compatible declarations"):
        left.append_structures(right)
    assert left.n_structures == 5
    assert left.get_column("score")["values"].tolist() == score["values"].tolist()


def test_molsys_append_preserves_source_columns():
    first = MolSys(n_atoms=1)
    first.structures = Structures(coordinates=puw.quantity(np.zeros((1, 1, 3)), "nm"))
    second = first.copy()
    second.structures.set_column("score", [2.0])

    combined = msm.append_structures(first, second)
    assert combined.structures.get_column("score")["values"].tolist() == [0.0, 2.0]
    assert combined.structures.get_column("score")["covered"].tolist() == [False, True]
    assert first.structures.column_names == ()


def test_public_concatenation_preserves_standalone_columns():
    first = Structures(coordinates=puw.quantity(np.zeros((1, 1, 3)), "nm"))
    second = Structures(coordinates=puw.quantity(np.ones((2, 1, 3)), "nm"))
    second.set_column("score", [2, 3])

    combined = msm.concatenate_structures(
        [first, second], structure_indices=["all", [1, 0, 1]]
    )
    result = combined.get_column("score")
    assert result["values"].tolist() == [0, 3, 2, 3]
    assert result["covered"].tolist() == [False, True, True, True]


def test_permuting_the_complete_atom_axis_preserves_column_status():
    molsys = MolSys(n_atoms=2)
    molsys.structures = Structures(coordinates=puw.quantity(np.zeros((2, 2, 3)), "nm"))
    molsys.structures.set_column("score", [0.0], [0], depends_on_geometry=True)

    permuted = msm.permute_atoms(molsys, [1, 0])
    result = permuted.structures.get_column("score")
    assert result["values"].tolist() == [0.0, 0.0]
    assert result["covered"].tolist() == [True, False]
    assert result["current"].tolist() == [True, False]
