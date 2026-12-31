"""Keep native BinaryCIF document projections aligned with deposited evidence."""

from pathlib import Path

import numpy as np
import pytest

import molsysmt as msm
from molsysmt.form.file_cif._structures import read_structures
from molsysmt.native.bcif_file_handler import BinaryCifFileHandler
from tests.form.file_cif.test_native_structures import _assert_structures
from tests.form.mmcif_PdbxContainers_DataContainer.test_primary_occupancy import (
    _as_file,
    _container,
)


@pytest.mark.parametrize(
    "name, structures",
    [
        ("1vii", "all"),
        ("1tcd", [0, 0]),
        ("1brs", [0]),
        ("1l2y", [25, 0, 2, 25]),
        ("2nzt", [0]),
    ],
)
def test_selected_real_structure_columns_agree_with_provider(name, structures):
    path = Path(msm.__file__).parent / "data" / "bcif_gz" / f"{name}.bcif.gz"
    selected = [15, 1, 7]
    expected = msm.convert(
        path,
        to_form="molsysmt.Structures",
        selection=selected,
        structure_indices=structures,
    )
    result = read_structures(path, atom_indices=selected, structure_indices=structures)
    _assert_structures(result, expected)


@pytest.mark.parametrize("suffix", ["bcif", "bcif.gz"])
def test_selected_blocks_and_models_preserve_alternates_and_mask(tmp_path, suffix):
    source = _container(
        [[0.4, 0.6, 1.0], [0.7, 0.3, 1.0], [0.1, 0.9, "?"]], alternatives=True
    )
    sites = source.getObj("atom_site")
    for row, label in enumerate(np.repeat(["009", "2", "51"], 3)):
        sites.setValue(str(label), "pdbx_PDB_model_num", row)
    path = _as_file(source, tmp_path, suffix)
    original = path.read_bytes()
    expected = msm.convert(
        path, to_form="molsysmt.Structures", structure_indices=[2, 0, 2]
    )
    result = read_structures(path, structure_indices=[2, 0, 2])
    _assert_structures(result, expected)
    assert result.structure_id.tolist() == ["51", "2", "51"]
    assert result.alternate_location[0][0]["atom_id"].tolist() == ["7", "8"]
    assert np.isnan(result.occupancy[0, 1])
    document = BinaryCifFileHandler(path).read_document()
    combined = tmp_path / f"combined.{suffix}"
    BinaryCifFileHandler(combined).write_document(
        [
            ("other", [("_entry", 1, [("id", ["ID"], None)])]),
            ("First", document[0][1]),
            ("Second", document[0][1]),
        ]
    )
    collection = read_structures(
        combined, block_index="all", structure_indices=[2, 0, 2], split_models=True
    )
    assert list(collection) == ["First", "Second"]
    for models in collection.values():
        assert [item.structure_id.tolist() for item in models] == [
            ["51"],
            ["2"],
            ["51"],
        ]
        assert models[0] is not models[2]
    _assert_structures(
        read_structures(combined, block_index=2, structure_indices=[2, 0, 2]), expected
    )
    assert path.read_bytes() == original
