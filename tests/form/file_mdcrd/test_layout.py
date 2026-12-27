"""Check the raw MDCRD file route independently of trajectory layout."""

from pathlib import Path

import pytest

import molsysmt as msm

EDGES = {("file:mdcrd", "file:mdcrd")}


@pytest.mark.parametrize("mode", ["direct", "public"])
def test_copy_mdcrd_without_layout(tmp_path, mode):
    from tests.conversion_truth.test_declared_native_edges import _execute_direct

    source = tmp_path / "source.mdcrd"
    source.write_bytes(b"title\n   0.100   0.200   0.300\n   1.000   2.000   3.000\n")
    output = tmp_path / "copy.mdcrd"
    if mode == "direct":
        result = _execute_direct(
            "file:mdcrd", "file:mdcrd", source, output_filename=str(output)
        )
    else:
        result = msm.convert(source, to_form=output)
    assert Path(result) == output and output.read_bytes() == source.read_bytes()
    assert output.stat().st_ino != source.stat().st_ino
