"""Compare coordinate adapters with independent, ordered file and quantity oracles."""

from pathlib import Path

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw

FILES = ("file:xyz", "file:xyznpy")
EDGES = {
    ("XYZ", "XYZ"),
    ("XYZ", "file:xyznpy"),
    ("XYZ", "cupy_ndarray"),
    ("XYZ", "molsysmt.MolSys"),
    ("XYZ", "molsysmt.Structures"),
    ("XYZ", "molsysmt.Topology"),
    ("XYZ", "molsysmt.MolecularMechanics"),
    ("file:xyz", "XYZ"),
    ("file:xyz", "file:xyz"),
    ("file:xyznpy", "XYZ"),
    ("file:xyznpy", "file:xyznpy"),
}
ATOMS = [3, 1, 3]
ROWS = [2, 0, 2, 1]
VALUES = np.arange(36, dtype=float).reshape(3, 4, 3) / 17


def source_item(tmp_path, form):
    if form == "XYZ":
        return puw.quantity(10 * VALUES, "angstrom")
    path = tmp_path / ("source." + form.split(":")[1])
    with path.open("wb") as stream:
        if form == "file:xyz":
            stream.write(b"3 4\n")
            np.savetxt(stream, VALUES.reshape(-1, 3), fmt="%.17g")
        elif form == "file:xyznpy":
            np.save(stream, VALUES.shape)
            np.save(stream, np.asfortranarray(VALUES))
    return path


def assert_file(path, target, expected):
    with path.open("rb") as stream:
        if target == "file:xyz":
            assert stream.readline().split() == [b"4", b"3"]
            np.testing.assert_array_equal(np.loadtxt(stream), expected.reshape(-1, 3))
        elif target == "file:xyznpy":
            np.testing.assert_array_equal(np.load(stream), expected.shape)
            np.testing.assert_allclose(np.load(stream), expected, rtol=1e-14)
        assert not stream.read()


@pytest.mark.parametrize("source,target", sorted(EDGES))
@pytest.mark.parametrize("route", ["adapter", "public"])
def test_selected_coordinate_edge(tmp_path, source, target, route):
    from molsysmt.form import _dict_modules, load_converter

    if target == "cupy_ndarray":
        cp = pytest.importorskip("cupy")
        if not cp.cuda.runtime.getDeviceCount():
            pytest.skip("CuPy requires a visible device")
    item = source_item(tmp_path, source)
    before = item.read_bytes() if source in FILES else None
    kw = {"structure_indices": ROWS}
    if target in FILES:
        out = tmp_path / ("target." + target.split(":")[1])
        kw["output_filename"] = out
    if route == "adapter":
        module = _dict_modules[source]
        converter = load_converter(module, module._convert_to[target])
        result = converter(item, atom_indices=ATOMS, **kw)
    else:
        result = msm.convert(item, to_form=target, selection=ATOMS, **kw)
    if before is not None:
        assert item.read_bytes() == before
    else:
        np.testing.assert_array_equal(puw.get_value(item), VALUES * 10)
    # These conversions historically canonicalize the atom axis.
    canonical = (source == "file:xyz" and target == "XYZ") or (
        source == "XYZ"
        and target in ("molsysmt.MolSys", "molsysmt.Structures", "file:xyznpy")
    )
    expected = VALUES[ROWS][:, sorted(ATOMS) if canonical else ATOMS]
    if target in FILES:
        assert Path(result) == out
        assert_file(out, target, expected)
        return
    assert msm.get_form(result) == target
    if target == "molsysmt.MolecularMechanics":
        assert result.forcefield is None and result.partial_charge is None
        return
    if target == "molsysmt.Topology":
        assert result.n_atoms == len(ATOMS)
        assert result.atoms.atom_name.isna().all()
        return
    if target == "molsysmt.MolSys":
        assert result.topology.n_atoms == len(ATOMS)
        result = result.structures.coordinates
    elif target == "molsysmt.Structures":
        result = result.coordinates
    values = puw.get_value(result, to_unit="nm")
    if target == "cupy_ndarray":
        assert isinstance(values, cp.ndarray)
        values = cp.asnumpy(values)
    np.testing.assert_allclose(values, expected, rtol=1e-14)
