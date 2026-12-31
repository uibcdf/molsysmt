"""Reported directions stay on the original atom and structure axes."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw


def _build():
    return msm.build.build_peptide("AlaValPro", engine="MolSysMT")


def _heavy():
    return msm.extract(_build(), selection='atom_type!="H"')


def _unit(v):
    return v / np.linalg.norm(v)


def test_observed_and_virtual_are_independent_and_read_only(tmp_path, monkeypatch):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    for m, expected in [(_build(), "observed"), (_heavy(), "virtual")]:
        before = m.copy()
        r, op = msm.structure.get_backbone_nh_directions(
            m, structure_indices=[0, 0], pbc=False, chunk=1, return_recorda=True
        )
        assert r["status"].tolist() == [["unavailable", expected, "unavailable"]] * 2
        site = r["sites"][1]
        xyz = puw.get_value(m.structures.coordinates, to_unit="nm")[0]
        n = xyz[site["N"]]
        if expected == "observed":
            ref = _unit(xyz[site["H"]] - n)
        else:
            ref = -_unit(
                _unit(xyz[site["CA"]] - n) + _unit(xyz[site["previous_C"]] - n)
            )
        np.testing.assert_allclose(r["directions"][:, 1], [ref, ref], atol=1e-10)
        assert np.isnan(r["directions"][:, [0, 2]]).all()
        assert r["reasons"][0, 2] == "substituted_nitrogen"
        assert m.chemical_states._inventory_equals(before.chemical_states)
        np.testing.assert_equal(
            xyz, puw.get_value(before.structures.coordinates, to_unit="nm")[0]
        )
        assert op.operations[0]["outputs"]["backbone_nh"]["outcomes"][expected] == 2
        assert recorda.inspect_operation(op.journal_path, op.operation_id) == op


def test_charged_n_and_missing_anchors():
    m = _heavy()
    fn = msm.structure.get_backbone_nh_directions
    n = fn(m)["sites"][1]["N"]
    msm.set(
        m,
        element="atom",
        selection=[n],
        formal_charge=puw.quantity([1], "elementary_charge"),
    )
    r = fn(m, selection=[n])
    assert r["reasons"].tolist() == [["incompatible_protonation"]]
    assert r["group_indices"].tolist() == [1]
    assert fn(m, selection=[])["directions"].shape == (1, 0, 3)
    m = msm.extract(_heavy(), selection="group_index!=0")
    assert fn(m)["status"][0, 0] == "unavailable"


def test_periodic_geometry_and_degeneracy():
    from molsysmt.native import Structures

    m = _heavy()
    fn = msm.structure.get_backbone_nh_directions
    site = fn(m)["sites"][1]
    xyz = np.zeros((3, len(m.topology.atoms), 3))
    xyz[:, site["previous_C"]] = [-9, 0, 0]
    xyz[0, site["CA"]] = [0, 2, 0]
    xyz[1, site["CA"]] = [-1, 0, 0]
    xyz[2, site["CA"]] = np.nan
    m.structures = Structures()
    m.structures.append(
        coordinates=puw.quantity(xyz, "angstrom"),
        box=puw.quantity(np.repeat(np.eye(3)[None], 3, axis=0), "nm"),
    )
    r = fn(m, selection=[site["N"]], pbc=True, chunk=2)
    np.testing.assert_allclose(r["directions"][0, 0], [-(2**-0.5), -(2**-0.5), 0])
    assert r["status"][:, 0].tolist() == ["virtual", "unavailable", "unavailable"]


def test_indexed_h_with_an_additional_stored_h_is_ambiguous():
    m = _build()
    fn = msm.structure.get_backbone_nh_directions
    n = fn(m)["sites"][1]["N"]
    state = m.chemical_states._states[0]
    state.set_atom_attribute("n_explicit_hydrogens", [1], atom_indices=[n])
    r = fn(m, selection=[n])
    assert r["reasons"].tolist() == [["ambiguous_hydrogen"]]
