"""Verify mmCIF aliases without introducing a second set of form adapters."""

import gzip

import numpy as np
import pytest

import molsysmt as msm
from molsysmt.form import catalogue
from tests.form.file_cif.test_native_structures import _assert_structures, _write_cif
from tests.form.mmcif_PdbxContainers_DataContainer.test_structure_ids import (
    source_with_labels,
)


@pytest.mark.parametrize("compression", ["", ".gz"])
def test_mmcif_alias_uses_the_same_reader_and_structure_axis(tmp_path, compression):
    source = source_with_labels(["2", "009"])
    plain = _write_cif(source, tmp_path / "source.cif").read_bytes()
    path = tmp_path / f"source.mmcif{compression}"
    payload = gzip.compress(plain) if compression else plain
    path.write_bytes(payload)
    form = f"file:cif{compression}"
    assert catalogue.form_of_extension(str(path)) == form
    assert msm.get_form(path) == msm.get_form(str(path)) == form
    expected = msm.convert(
        source, to_form="molsysmt.Structures", structure_indices=[1, 0, 1]
    )
    for block in (None, 0):
        result = msm.convert(
            path,
            to_form="molsysmt.Structures",
            structure_indices=[1, 0, 1],
            cif_block_index=block,
        )
        _assert_structures(result, expected)
    np.testing.assert_array_equal(msm.get(path, structure_id=True), ["2", "009"])
    assert path.read_bytes() == payload
