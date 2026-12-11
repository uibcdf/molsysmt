"""Project contacts onto the source group axes without changing geometry."""

import numpy as np
import pandas as pd
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw


@pytest.fixture
def molecular_system():
    builder = msm.build.editable()
    for name in ("ALA", "HOH", "ATP"):
        atoms = [
            builder.add_atom(atom_name=f"O{index}", atom_type="O") for index in (1, 2)
        ]
        builder.add_group(atom_indices=atoms, group_name=name)
    unassigned = builder.add_atom(atom_name="C", atom_type="C")
    coordinates = np.zeros((2, 7, 3))
    coordinates[:, :, 0] = [0.0, 0.04, 0.24, 0.29, 0.1, 0.14, 0.11]
    coordinates[1, 4:6, 0] += 3.0
    builder.set_coordinates(puw.quantity(coordinates, "nm"))
    system = builder.build()
    system.topology.atoms.at[unassigned, "group_index"] = pd.NA
    return system


@pytest.mark.parametrize("cell_list", [False, True])
@pytest.mark.parametrize("output_type", ["pairs", "sorted pairs"])
def test_group_pairs_keep_endpoint_scope_and_requested_structure_order(
    molecular_system, output_type, cell_list
):
    first = [[2, 1], [2, 0], [0, 1], [0, 0]]
    second = [[0, 1], [0, 0]]
    if output_type == "sorted pairs":
        first.sort()
        second.sort()
    actual = msm.structure.get_contacts(
        molecular_system,
        selection=[4, 5, 0, 1, 6],
        selection_2=[2, 3, 0, 1],
        structure_indices=[1, 0, 1],
        threshold="1 nm",
        pbc=False,
        use_gpu=False,
        cell_list=cell_list,
        output_type=output_type,
        output_indices="group",
    )
    assert actual == [second, first, second]


def test_group_pairs_canonicalize_only_implicit_self_contacts(molecular_system):
    common = dict(
        selection=[4, 0, 5, 1],
        structure_indices=[0],
        threshold="1 nm",
        pbc=False,
        use_gpu=False,
        output_type="pairs",
        output_indices="group",
    )
    assert msm.structure.get_contacts(molecular_system, **common) == [
        [[0, 2], [2, 2], [0, 0]]
    ]
    assert msm.structure.get_contacts(
        molecular_system, **common, structure_indices_2=[0]
    ) == [[[2, 2], [2, 0], [0, 2], [0, 0]]]
    assert msm.structure.get_contacts(
        molecular_system, **common, structure_indices_2=[1]
    ) == [[[2, 0], [0, 0]]]


def test_group_pairs_project_explicit_atom_pairs_and_skip_unassigned_atoms(
    molecular_system,
):
    actual = msm.structure.get_contacts(
        molecular_system,
        selection=[[5, 1], [4, 0], [1, 2], [6, 4], [3, 0]],
        pairs=True,
        threshold="1 nm",
        pbc=False,
        use_gpu=False,
        output_type="pairs",
        output_indices="group",
    )
    assert actual == [[[2, 0], [0, 1], [1, 0]], [[0, 1], [1, 0]]]


def test_group_pairs_allow_empty_scopes_and_sources_without_membership(
    molecular_system,
):
    common = dict(
        threshold="1 nm",
        pbc=False,
        use_gpu=False,
        output_indices="group",
        output_type="pairs",
    )
    assert msm.structure.get_contacts(molecular_system, selection=[], **common) == [
        [],
        [],
    ]
    assert msm.structure.get_contacts(molecular_system.structures, **common) == [[], []]


@pytest.mark.parametrize(
    ("options", "message"),
    [
        ({}, "Group indices require pair output"),
        (
            {"output_type": "pairs", "selection": [[0, 1]]},
            "Group indices require atom endpoints",
        ),
    ],
)
def test_group_pair_labels_require_atom_pair_output(molecular_system, options, message):
    with pytest.raises(msm.ArgumentError, match=message):
        msm.structure.get_contacts(molecular_system, output_indices="group", **options)


@pytest.mark.parametrize("atoms_per_group", [1, 160])
def test_group_pair_budget_counts_the_projection_instead_of_all_atom_pairs(
    monkeypatch, atoms_per_group
):
    builder = msm.build.editable()
    atoms = [
        builder.add_atom(atom_name=f"C{index}", atom_type="C") for index in range(160)
    ]
    for start in range(0, len(atoms), atoms_per_group):
        builder.add_group(
            atom_indices=atoms[start : start + atoms_per_group], group_name="LIG"
        )
    builder.set_coordinates(puw.quantity(np.zeros((1, len(atoms), 3)), "nm"))
    molecular_system = builder.build()
    monkeypatch.setattr(msm.configure, "max_ram_usage", 3_000_000)
    common = dict(
        threshold="1 nm", pbc=False, use_gpu=False, cell_list=False, output_type="pairs"
    )
    if atoms_per_group == len(atoms):
        assert msm.structure.get_contacts(
            molecular_system, output_indices="group", **common
        ) == [[[0, 0]]]
    else:
        with pytest.raises(
            msm.MemoryBudgetExceededError, match="Python compatibility output"
        ):
            msm.structure.get_contacts(
                molecular_system, output_indices="group", **common
            )
    with pytest.raises(
        msm.MemoryBudgetExceededError, match="Python compatibility output"
    ):
        msm.structure.get_contacts(molecular_system, output_indices="atom", **common)
