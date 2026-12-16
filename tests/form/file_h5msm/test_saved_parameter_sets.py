"""Qualify opt-in mechanics schema 2 independently of the root format."""

import h5py
import numpy as np
import pytest

import molsysmt as msm
from molsysmt.native import MolSys


def test_only_saved_collections_change_the_layer_version(tmp_path):
    source = MolSys(n_atoms=2)
    msm.set(source, forcefield="AMBER14")
    assert msm.get(source, n_parameter_sets=True) == 0
    for count in range(3):
        if count:
            source.save_mechanical_parameters()
        path = tmp_path / f"stored-{count}.h5msm"
        msm.convert(source, to_form=path)
        with h5py.File(path) as file:
            assert file.attrs["version"] == "1.0"
            assert file["molecular_mechanics"].attrs["schema_version"] == (
                2 if count else 1
            )
        for item in (path, source, source.molecular_mechanics, msm.h5msm.read(path)):
            assert msm.get(item, n_parameter_sets=True) == count
    with pytest.raises(msm.ArgumentError):
        msm.set(source, n_parameter_sets=1)
    original = path.read_bytes()
    with pytest.raises(ValueError, match="require H5MSM 1.0"):
        msm.convert(source, to_form=path, format_version="0.6")
    assert path.read_bytes() == original


def test_standalone_recovery_requires_the_original_chemical_inventory(tmp_path):
    source = MolSys(n_atoms=2)
    msm.set(source, formal_charge=[0, 0], partial_charge=[0.5, -0.5])
    source.save_mechanical_parameters()
    msm.set(source, partial_charge=None)
    params = source.molecular_mechanics
    assert msm.get(params, n_atoms=True) == 2
    with pytest.raises(msm.ArgumentError):
        msm.set(params, partial_charge=[0.0])
    path = tmp_path / "parameters.h5msm"
    msm.convert(params, to_form=path)
    saved = msm.convert(path, to_form="molsysmt.MolecularMechanics")
    assert saved.n_parameter_sets == 1 and saved.partial_charge is None
    _, report = msm.convert(
        path, to_form="molsysmt.MolecularMechanicsDict", return_report=True
    )
    assert {issue.attribute for issue in report.issues} == {"parameter_sets"}
    with pytest.raises(msm.NotCompatibleConversionError):
        msm.convert(path, to_form="molsysmt.MolecularMechanicsDict", strict=True)
    parent = MolSys(n_atoms=2)
    msm.set(parent, formal_charge=[1, -1])
    incompatible = msm.convert([parent, saved])
    assert (
        incompatible.get_mechanical_parameters(return_report=True)[1]["status"]
        == "stale"
    )
    msm.set(parent, formal_charge=[0, 0])
    recovered = msm.convert([saved, parent])
    np.testing.assert_array_equal(
        recovered.get_mechanical_parameters().partial_charge, [0.5, -0.5]
    )


def test_changed_saved_data_rejected_on_input_and_before_publication(tmp_path):
    source = MolSys(n_atoms=2)
    msm.set(source, forcefield="AMBER14")
    source.save_mechanical_parameters()
    msm.set(source, forcefield=None)
    path = tmp_path / "parameters.h5msm"
    msm.convert(source, to_form=path)
    with h5py.File(path, "r+") as file:
        tree = file["molecular_mechanics/snapshot/json"]
        data = bytes(tree[()])
        assert data.count(b"AMBER14") == 1
        tree[:] = np.frombuffer(data.replace(b"AMBER14", b"AMBER99"), dtype=np.uint8)
    with pytest.raises(ValueError, match="binding digest"):
        msm.h5msm.read(path)
    source.molecular_mechanics._parameter_sets[0][1].forcefield = "AMBER99"
    invalid, report = source.get_mechanical_parameters(return_report=True)
    assert invalid is None and report["status"] == "invalid"
    target = tmp_path / "unpublished.h5msm"
    with pytest.raises(ValueError, match="binding digest"):
        msm.convert(source, to_form=target)
    assert not target.exists()


def test_duplicate_atom_indices_do_not_define_a_parameter_map(tmp_path):
    source = MolSys(n_atoms=3)
    msm.set(source, forcefield="AMBER14")
    source.save_mechanical_parameters()
    path = tmp_path / "damaged-map.h5msm"
    msm.convert(source, to_form=path)
    with h5py.File(path, "r+") as file:
        arrays = file["molecular_mechanics/snapshot/arrays"]
        (mapping,) = arrays.values()
        np.testing.assert_array_equal(mapping[:], np.arange(3))
        mapping[1] = 0
    with pytest.raises(ValueError, match="bijection"):
        msm.h5msm.read(path)
