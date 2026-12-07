"""Verify source-declared crystal images against an independent brute-force oracle."""

from io import StringIO
from itertools import product
from pathlib import Path

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt.native import PDBFileHandler


@pytest.fixture
def crystal():
    return msm.systems["T4 lysozyme L99A"]["181l.pdb"]


@pytest.mark.parametrize(
    "shell,expected_atoms,expected_images", [(1, 138, 5), (2, 144, 6)]
)
def test_181l_crystal_neighbors_match_explicit_source_and_brute_force(
    crystal, shell, expected_atoms, expected_images
):
    records = Path(crystal).read_text().splitlines()
    operations = {}
    for line in records:
        if line.startswith("REMARK 290   SMTRY"):
            _, _, label, number, *values = line.split()
            operations.setdefault(int(number), {})[int(label[-1]) - 1] = list(
                map(float, values)
            )
    scale = [
        [float(line[start:end]) for start, end in [(10, 20), (20, 30), (30, 40)]]
        for line in records
        if line.startswith("SCALE")
    ]
    unit_cell = np.linalg.solve(scale, np.eye(3)).T
    selection = 'atom_name == "CA"'
    indices = np.asarray(msm.select(crystal, selection=selection))
    xyz = puw.get_value(
        msm.get(crystal, selection=selection, coordinates=True), to_unit="angstrom"
    )[0]
    assert len(indices) == 162

    expected = {}
    for number, rows in operations.items():
        matrix = np.array([rows[0], rows[1], rows[2]])
        for shift in product(range(-shell, shell + 1), repeat=3):
            if number == 1 and shift == (0, 0, 0):
                continue
            displaced = xyz @ matrix[:, :3].T + matrix[:, 3] + shift @ unit_cell
            distances = np.linalg.norm(displaced[:, None] - xyz[None, :], axis=2)
            retained = np.min(distances, axis=1) <= 12.0
            if retained.any():
                expected[number, shift] = indices[retained], displaced[retained]

    symmetry = msm.pbc.get_crystal_symmetry(crystal)
    assert symmetry["space_group"] == "P 32 2 1"
    assert symmetry["box_source"] == "SCALE"
    assert [row["operation_id"] for row in symmetry["operations"]] == list(operations)
    np.testing.assert_allclose(
        puw.get_value(symmetry["box"], to_unit="angstrom"), unit_cell
    )
    images = msm.pbc.get_crystal_neighbors(
        crystal, "12 angstrom", selection, lattice_shell=shell
    )
    assert len(images) == len(expected) == expected_images
    assert sum(len(row["atom_indices"]) for row in images) == expected_atoms
    for image in images:
        assert image["structure_index"] == 0
        indices, coords = expected[image["operation_id"], image["lattice_shift"]]
        np.testing.assert_array_equal(image["atom_indices"], indices)
        np.testing.assert_allclose(
            puw.get_value(image["coordinates"], to_unit="angstrom"), coords
        )


def test_crystal_identity_is_explicit_and_empty_selections_return_no_images(crystal):
    get = msm.pbc.get_crystal_neighbors
    selection = 'atom_name == "CA"'
    without_identity = get(crystal, "12 angstrom", selection, lattice_shell=0)
    with_identity = get(
        crystal, "12 angstrom", selection, lattice_shell=0, include_identity=True
    )
    assert [image["operation_id"] for image in without_identity] == [5]
    assert [image["operation_id"] for image in with_identity] == [1, 5]
    assert len(with_identity[0]["atom_indices"]) == 162
    assert get(crystal, "12 angstrom", selection=[], selection_2=selection) == []
    assert get(crystal, "12 angstrom", selection, selection_2=[]) == []


def test_crystal_operations_do_not_fall_back_to_biomt_and_lattice_needs_a_cell(crystal):
    records = Path(crystal).read_text().splitlines(keepends=True)
    no_symmetry = "".join(
        line for line in records if not line.startswith("REMARK 290   SMTRY")
    )
    assert "BIOMT" in no_symmetry
    with pytest.raises(
        msm.StructuralInconsistencyError, match="no explicit REMARK 290"
    ):
        msm.pbc.get_crystal_symmetry(PDBFileHandler(StringIO(no_symmetry)))

    no_cell = "".join(
        line for line in records if not line.startswith(("SCALE", "CRYST1"))
    )
    handler = PDBFileHandler(StringIO(no_cell))
    assert msm.pbc.get_crystal_symmetry(handler)["box"] is None
    with pytest.raises(
        msm.StructuralInconsistencyError, match="requires PDB SCALE or CRYST1"
    ):
        msm.pbc.get_crystal_neighbors(handler, "0.3 nm")

    first_row = next(line for line in records if line.startswith("REMARK 290   SMTRY1"))
    with pytest.raises(
        msm.StructuralInconsistencyError, match="needs three SMTRY rows"
    ):
        msm.pbc.get_crystal_symmetry(
            PDBFileHandler(StringIO("".join(records).replace(first_row, "", 1)))
        )

    without_scale = "".join(line for line in records if not line.startswith("SCALE"))
    report = msm.pbc.get_crystal_symmetry(PDBFileHandler(StringIO(without_scale)))
    assert report["box_source"] == "CRYST1"
    lengths, angles = msm.pbc.get_lengths_and_angles_from_box(report["box"])
    np.testing.assert_allclose(
        puw.get_value(lengths, to_unit="angstrom"), [[60.9, 60.9, 97.0]]
    )
    np.testing.assert_allclose(
        puw.get_value(angles, to_unit="degrees"), [[90, 90, 120]], atol=1e-5
    )
