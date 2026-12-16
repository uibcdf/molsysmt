"""Protect the v1 byte encodings independently of the producer and verifier."""

import subprocess
import sys
from hashlib import sha256
from struct import pack

import numpy as np
import pytest

import molsysmt as msm
from molsysmt._private.mechanical_identity import (
    chemistry_sha256,
    coordinates_nm_sha256,
    json_sha256,
)


def test_prepared_chemistry_and_coordinates_from_3685b7072():
    source = msm.convert(
        msm.systems["alanine dipeptide"]["alanine_dipeptide.h5msm"], structure_indices=0
    )
    order = np.r_[
        msm.select(source, 'atom_type != "H"'), msm.select(source, 'atom_type == "H"')
    ]
    source = msm.permute_atoms(source, order)
    xyz = msm.pyunitwizard.get_value(source.structures.coordinates, to_unit="nm")
    assert chemistry_sha256(source, 0) == (
        "10577678b45042ad79a93310fd99778352563eb7be0aba911ced74cf99f8547a"
    )
    assert coordinates_nm_sha256(xyz) == (
        "2e483f3bb9925a28f062c4930857d4303eb9023c89fd98c134cc4273d39c2094"
    )


def test_coordinate_encoding_preserves_signed_zero_and_cartesian_order():
    # A non-contiguous big-endian view must give the same C-ordered stream.
    xyz = np.array([[1, -0.0, 3], [4, 5, 6]], dtype=">f4")[::-1]
    expected = sha256(pack("<6d", 4, 5, 6, 1, -0.0, 3)).hexdigest()
    assert coordinates_nm_sha256(xyz) == coordinates_nm_sha256(xyz[None]) == expected
    assert coordinates_nm_sha256(xyz[::-1]) != expected


def test_compact_json_identity_handles_numpy_values_and_escapes_labels():
    fields = {"z": np.int64(1), "alpha": np.array(["Å", "β"], dtype=object)}
    expected = sha256(rb'{"alpha":["\u00c5","\u03b2"],"z":1}').hexdigest()
    assert json_sha256(fields) == expected
    with pytest.raises(ValueError):
        json_sha256(dict(fields, n=float("nan")))
    with pytest.raises(TypeError):
        json_sha256(np.ma.array([1.0, 2.0], mask=[False, True]))


def test_openmm_bridge_import_is_independent_of_amber_and_optional_engines():
    code = """
import importlib.abc
import sys

class Absent(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split(".")[0] in {"openmm", "parmed", "openff"}:
            raise ModuleNotFoundError(fullname)

sys.meta_path.insert(0, Absent())
from molsysmt.third_party.openmm import build_parameterized_system, verify_parameterized_system
import molsysmt as msm
assert callable(build_parameterized_system) and callable(verify_parameterized_system)
assert "amber" in dir(msm.third_party.openmm)
assert not any(name.startswith(("molsysmt.molecular_mechanics._amber",
                                "molsysmt.third_party.openmm.amber")) for name in sys.modules)
amber = msm.third_party.openmm.amber
for name in ("import_amber_model", "compare_amber_parameter_inheritance",
             "derive_amber_partner_models", "get_amber_polar_model", "export_amber_coordinates",
             "build_solvated_amber_model", "verify_solvated_amber_model"):
    assert callable(getattr(amber, name))
    assert getattr(msm.molecular_mechanics, name) is getattr(amber, name)
assert not {"openmm", "parmed", "openff"}.intersection(sys.modules)
"""
    run = subprocess.run(
        [sys.executable, "-c", code], text=True, capture_output=True, timeout=45
    )
    assert run.returncode == 0, run.stderr
