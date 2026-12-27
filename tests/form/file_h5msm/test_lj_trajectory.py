"""Verify all structures against the original two-particle demo.

The trusted asset in revision 5be89fb6e had SHA-256
fe2d97eb0fe159930f024c7899e3ee635ed2ed07f98eb9daa54c1998b188fa24.
The hashes below cover the original numbers promoted to little-endian float64.
"""

import hashlib

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw

TRAJECTORY = msm.systems["two LJ particles"]["traj_two_lj_particles.h5msm"]
SERIES = {
    "coordinates": (
        "nm",
        (20000, 2, 3),
        "2e4fbf6c8566d92c39324c31bd624bcceea1b31f7a76619f511f1198a2d17f01",
    ),
    "box": (
        "nm",
        (20000, 3, 3),
        "ff97e8e81452237cf349e7295ec385e68d57254bf991034f9997e1796bd142c5",
    ),
    "time": (
        "ps",
        (20000,),
        "4e0dc2a396bca1363dfb7851f39c3d2aa1fa2b64815059978d3d9d0db8627ae1",
    ),
}


def _check_original_series(path):
    assert msm.get_form(path) == "file:h5msm"
    molsys = msm.convert(path)
    assert molsys.topology is None and molsys.chemical_states is None
    assert msm.get(molsys, structure_id=True) is None
    for name, (unit, shape, digest) in SERIES.items():
        values = puw.get_value(msm.get(molsys, **{name: True}), to_unit=unit)
        assert values.shape == shape
        assert (
            hashlib.sha256(np.asarray(values, dtype="<f8").tobytes()).hexdigest()
            == digest
        )


def test_two_particle_demo_has_only_the_original_series():
    _check_original_series(TRAJECTORY)


@pytest.mark.parametrize("target", ["molsysmt.Structures", "molsysmt.StructuresDict"])
def test_selected_lj_series_survive_another_h5msm_write(tmp_path, target):
    rows = [19999, 2, 2, 0]
    source = msm.convert(TRAJECTORY, to_form="molsysmt.Structures")
    with puw.context(standard_units=["angstrom", "fs", "radians"]):
        subset = msm.convert(
            TRAJECTORY, to_form=target, selection=[1], structure_indices=rows
        )
        out = tmp_path / "subset.h5msm"
        msm.convert(subset, to_form=str(out))
    reopened = msm.convert(out)
    for name, (unit, _, _) in SERIES.items():
        expected = puw.get_value(getattr(source, name), to_unit=unit)[rows]
        if name == "coordinates":
            expected = expected[:, [1]]
        actual = puw.get_value(msm.get(reopened, **{name: True}), to_unit=unit)
        np.testing.assert_allclose(actual, expected, rtol=1e-14)
    assert msm.get(reopened, structure_id=True) is None


def test_legacy_pickle_extension_is_unregistered(tmp_path):
    from molsysmt.form import _dict_modules

    assert "file:trjpk" not in _dict_modules
    assert all("file:trjpk" not in form._convert_to for form in _dict_modules.values())
    old = tmp_path / "old.trjpk"
    old.write_bytes(b"unknown")
    from molsysmt._private.smonitor import NotSupportedFormError

    with pytest.raises(NotSupportedFormError):
        msm.get_form(str(old))


def test_dictionary_bridge_preserves_geometry_and_reports_topology_loss(
    tmp_path, monkeypatch
):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "journal"))
    data, view = msm.convert(
        TRAJECTORY,
        to_form="molsysmt.StructuresDict",
        selection=[1],
        structure_indices=[19999, 0, 19999],
        return_recorda=True,
    )
    assert data["coordinates"].shape == (3, 1, 3)
    receipt = recorda.inspect_operation(view.journal_path, view.operation_id)
    legs = receipt.operations[0]["outputs"]["conversion_path"]
    assert [leg["target_form"] for leg in legs] == [
        "molsysmt.MolSys",
        "molsysmt.Structures",
        "molsysmt.StructuresDict",
    ]
    source = msm.convert(TRAJECTORY)
    _, report = msm.convert(
        source, to_form="molsysmt.StructuresDict", return_report=True, strict=True
    )
    assert report.is_exhaustive and not report.issues
    full = msm.convert(
        msm.systems["pentalanine"]["traj_pentalanine.h5msm"], structure_indices=[0]
    )
    with pytest.raises(msm.NotCompatibleConversionError):
        msm.convert(full, to_form="molsysmt.StructuresDict", strict=True)


def test_lj_identity_conversion_honors_the_requested_destination(tmp_path):
    from pathlib import Path

    destination = tmp_path / "replica.h5msm"
    output = msm.convert(TRAJECTORY, to_form=str(destination))
    assert Path(output) == destination
    # A fresh H5MSM has its own creation timestamp. Verify every scientific value.
    assert not destination.samefile(TRAJECTORY)
    _check_original_series(destination)


def test_lj_file_subset_preserves_both_axes(tmp_path):
    rows = [19999, 1, 1, 0]
    destination = tmp_path / "selection.h5msm"
    msm.convert(
        TRAJECTORY, to_form=str(destination), selection=[1], structure_indices=rows
    )
    selected = msm.convert(destination)
    assert selected.topology is None and selected.chemical_states is None
    assert msm.get(selected, n_atoms=True, n_structures=True) == [1, len(rows)]
    original = msm.convert(TRAJECTORY)
    for name, (unit, _, _) in SERIES.items():
        expected = puw.get_value(msm.get(original, **{name: True}), to_unit=unit)[rows]
        if name == "coordinates":
            expected = expected[:, [1]]
        np.testing.assert_array_equal(
            puw.get_value(msm.get(selected, **{name: True}), to_unit=unit), expected
        )
