from struct import pack

import pytest

import molsysmt as msm
from molsysmt.native.tpr_file_handler import TprFileHandler

EDGES = {("file:tpr", "file:tpr")}


def _text(text):
    return pack(">ii", len(text) + 1, len(text)) + text + bytes(-len(text) % 4)


def test_tpx_116_atom_count_does_not_certify_a_protein_projection(tmp_path):
    """Keep a 2019 header readable while refusing the older inventory layout."""
    path = tmp_path / "compiled.tpr"
    # Synthetic header without a sized body. The topology-present flag
    # describes the simulation, independently of a trajectory selection.
    path.write_bytes(
        _text(b"VERSION 2019.6")
        + pack(">3i", 4, 116, 26)
        + _text(b"release")
        + pack(">3if6i", 2263, 0, 0, 0.0, 1, 1, 1, 1, 0, 0)
    )
    assert msm.get(path, n_atoms=True) == 2263
    assert not msm.has_attribute(path, "atom_name")
    with pytest.raises(OSError, match="version 133 through 140"):
        msm.convert(path, to_form="molsysmt.Topology")


def test_native_tpr_header_and_box(tmp_path):
    from molsysmt.form.file_tpr.to_file_tpr import to_file_tpr

    path = tmp_path / "cubic.tpr"
    vectors = [3.25, 0, 0, 0.125, 2.75, 0, 0, 0.25, 2.5]
    payload = pack(">27d", *vectors, *([0.0] * 18))
    header = (
        _text(b"VERSION 2026.4")
        + pack(">3i", 8, 138, 29)
        + _text(b"release")
        + pack(">3id6iq", 42, 0, 1, 0.125, 1, 1, 1, 1, 0, 1, len(payload))
    )
    path.write_bytes(header + payload)
    result = TprFileHandler(path).read_header()
    assert result["n_atoms"] == 42
    assert result["box_nm"] == [[3.25, 0, 0], [0.125, 2.75, 0], [0, 0.25, 2.5]]
    assert result["version"] == 138 and result["precision_bytes"] == 8
    assert result["has_topology"] and result["fep_state"] == 1
    assert msm.get_form(path) == "file:tpr"
    assert msm.get(path, n_atoms=True) == 42
    output = tmp_path / "copy.tpr"
    direct = tmp_path / "direct.tpr"
    to_file_tpr(path, output_filename=direct)
    msm.convert(path, to_form=output)
    assert output.read_bytes() == direct.read_bytes() == path.read_bytes()
    path.write_bytes(header + payload[:-1])
    with pytest.raises(OSError, match="body length"):
        TprFileHandler(path)
