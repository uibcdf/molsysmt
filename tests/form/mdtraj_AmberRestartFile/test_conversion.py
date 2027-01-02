"""Compare a literal AMBER restart with both providers' exposed fields."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import ArgumentError, NotImplementedMethodError
from molsysmt.form import _dict_modules, load_converter

FORM = "mdtraj.AmberRestartFile"
TARGETS = (FORM, "molsysmt.Structures", "molsysmt.MolSys")
EDGES = {(FORM, target) for target in TARGETS}
puw = msm.pyunitwizard
XYZ = np.arange(12).reshape(4, 3)
SPEED = (XYZ - 5) / 10
CELL = np.array([[2, 0, 0], [1.5, 1.5 * np.sqrt(3), 0], [0, 0, 4]])


def restart(path, *, with_cell=True, with_time=True):
    def lines(values):
        return "".join(
            "".join(f"{value:12.7f}" for value in row) + "\n"
            for row in values.reshape(-1, 6)
        )

    text = "restart\n    4" + (" 12.50000" if with_time else "") + "\n"
    text += lines(XYZ) + lines(SPEED)
    if with_cell:
        text += lines(np.array([20, 30, 40, 90, 90, 60]))
    path.write_text(text)
    return path


def test_restart_structure_blocks_keep_provider_time_and_repetitions(tmp_path):
    md = pytest.importorskip("mdtraj")
    path = restart(tmp_path / "tiny.inpcrd")
    with md.formats.AmberRestartFile(str(path)) as reader:
        assert msm.get(reader, n_groups=True, structure_id=True) == [None, None]
        with pytest.raises(msm.NotWithThisFormError):
            msm.set(
                reader,
                selection=[0],
                structure_indices=[0],
                coordinates=puw.quantity(XYZ[None, :1], "nm"),
            )
        blocks = list(
            msm.Iterator(
                reader,
                selection=[3, 1, 3],
                structure_indices=[0, 0],
                chunk=1,
                coordinates=True,
                time=True,
                box=True,
                structure_index=True,
                output_type="dictionary",
            )
        )
        assert len(blocks) == 2
        for block in blocks:
            assert block["structure_index"] == [0]
            np.testing.assert_allclose(
                puw.get_value(block["coordinates"], to_unit="nm"),
                XYZ[None, [3, 1, 3]] / 10,
            )
            np.testing.assert_array_equal(
                puw.get_value(block["time"], to_unit="ps"), [12.5]
            )
            np.testing.assert_allclose(
                puw.get_value(block["box"], to_unit="nm"), CELL[None], atol=1e-6
            )
        assert msm.get(reader, n_atoms=True) == 4


@pytest.mark.parametrize("target", TARGETS)
@pytest.mark.parametrize("direct", [True, False])
def test_amber_restart_edge(target, direct, tmp_path, monkeypatch):
    md = pytest.importorskip("mdtraj")
    path = restart(tmp_path / "tiny.inpcrd")
    original = path.read_bytes()
    atoms, rows = [3, 1, 3], [0, 0]
    with md.formats.AmberRestartFile(str(path)) as reader:
        assert msm.get_form(reader) == FORM
        calls = []
        read = reader.read

        def observe(*args, **kwargs):
            calls.append(1)
            return read(*args, **kwargs)

        monkeypatch.setattr(reader, "read", observe)
        if target == FORM:
            options = {"copy_if_all": False}
        else:
            options = {
                "atom_indices" if direct else "selection": atoms,
                "structure_indices": rows,
            }
        if direct:
            module = _dict_modules[FORM]
            result = load_converter(module, module._convert_to[target])(
                reader, **options
            )
        else:
            result = msm.convert(reader, to_form=target, **options)
        assert msm.get_form(result) == target
        if target == FORM:
            assert result is reader and not calls
            with pytest.raises(NotImplementedMethodError, match="cannot be cloned"):
                msm.convert(reader, to_form=FORM)
            with pytest.raises(NotImplementedMethodError, match="complete source"):
                msm.convert(reader, to_form=FORM, selection=[2], copy_if_all=False)
        else:
            assert len(calls) == 1
            if target == "molsysmt.MolSys":
                assert result.topology is None
                result = result.structures
            np.testing.assert_allclose(
                puw.get_value(result.coordinates, to_unit="nm"),
                XYZ[atoms][None, :, :][rows] / 10,
            )
            np.testing.assert_allclose(
                puw.get_value(result.box, to_unit="nm"),
                CELL[None, :, :][rows],
                atol=1e-6,
            )
            np.testing.assert_allclose(
                puw.get_value(result.time, to_unit="ps"), [12.5, 12.5]
            )
            assert result.velocities is None
        np.testing.assert_array_equal(reader.read()[0][0], XYZ)
    assert path.read_bytes() == original


def test_restart_velocity_boundary_and_recorda(tmp_path, monkeypatch):
    md = pytest.importorskip("mdtraj")
    pytest.importorskip("openmm")
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "journal"))
    path = restart(tmp_path / "paired.inpcrd")
    kwargs = dict(
        selection=[3, 1, 3], structure_indices=[0, 0], to_form="molsysmt.Structures"
    )
    with md.formats.AmberRestartFile(str(path)) as reader:
        native, view = msm.convert(reader, return_recorda=True, **kwargs)
    reopened = recorda.inspect_operation(view.journal_path, view.operation_id)
    facts = reopened.operations[0]["outputs"]["conversion_path"][-1]["mdtraj_restart"]
    assert facts == dict(
        velocities="unavailable_from_reader",
        time="provider_value_or_implicit_zero",
        has_box=True,
    )
    via_openmm = msm.convert(str(path), **kwargs)
    np.testing.assert_allclose(
        puw.get_value(native.coordinates, to_unit="nm"),
        puw.get_value(via_openmm.coordinates, to_unit="nm"),
    )
    np.testing.assert_allclose(
        puw.get_value(via_openmm.velocities, to_unit="nm/ps"),
        SPEED[[3, 1, 3]][None, :, :][[0, 0]] * 2.0455,
    )
    assert native.velocities is None
    assert via_openmm.time is None
    # OpenMM may reduce the cell. Require an equivalent, right-handed lattice
    # in each structure while checking MDTraj against the original cell above.
    boxes = puw.get_value(via_openmm.box, to_unit="nm")
    assert boxes.shape == (2, 3, 3)
    basis = boxes @ np.linalg.inv(CELL)
    integer_basis = np.rint(basis)
    np.testing.assert_allclose(basis, integer_basis, atol=1e-6, rtol=0)
    np.testing.assert_allclose(np.linalg.det(integer_basis), [1, 1])


@pytest.mark.parametrize("with_cell", [True, False])
def test_restart_getters_and_empty_axes(tmp_path, with_cell):
    md = pytest.importorskip("mdtraj")
    path = restart(tmp_path / "axis.inpcrd", with_cell=with_cell, with_time=False)
    with md.formats.AmberRestartFile(str(path)) as reader:
        assert msm.has_attribute(reader, "box") is with_cell
        assert msm.has_attribute(reader, "box", include_none=True)
        assert msm.has_attribute(reader, "box_lengths") is with_cell
        np.testing.assert_allclose(
            puw.get_value(msm.get(reader, coordinates=True), to_unit="nm"),
            XYZ[None, :, :] / 10,
        )
        xyz, time, box = msm.get(
            reader, coordinates=True, time=True, box=True, structure_indices=[0, 0]
        )
        assert xyz.shape == (2, 4, 3)
        np.testing.assert_array_equal(puw.get_value(time, to_unit="ps"), [0, 0])
        if with_cell:
            np.testing.assert_allclose(
                puw.get_value(box, to_unit="nm"), CELL[None, :, :][[0, 0]], atol=1e-6
            )
        else:
            assert box is None
        for atoms, rows in (([], [0]), ([3, 1], [])):
            result = msm.convert(
                reader,
                to_form="molsysmt.Structures",
                selection=atoms,
                structure_indices=rows,
            )
            assert result.coordinates.shape == (len(rows), len(atoms), 3)
            assert result.time.shape == (len(rows),)
            if with_cell:
                assert result.box.shape == (len(rows), 3, 3)
            else:
                assert result.box is None
        for options in ({"selection": [4]}, {"structure_indices": [1]}):
            with pytest.raises(ArgumentError):
                msm.convert(reader, to_form="molsysmt.Structures", **options)
