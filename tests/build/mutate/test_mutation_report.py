"""Track heavy-atom edits across the original and reconstructed axes."""

from hashlib import sha256

import numpy as np
import pandas as pd
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import (
    NotImplementedMethodError,
    StructuralInconsistencyError,
    UnassessedResidueWarning,
)

puw = msm.pyunitwizard
PRESERVE = dict(occupancy="preserve", b_factor="preserve")


@pytest.fixture
def fixed_val(ace_val_nme_for_proline):
    return msm.extract(ace_val_nme_for_proline, selection='atom_type!="H"')


def _heavy(sequence):
    peptide = msm.build.build_peptide(sequence)
    return msm.extract(peptide, selection='atom_type!="H"')


def _observations(source):
    v = np.arange(source.get_n_atoms(), dtype=float)[None, :]
    v[0, -1] = np.nan
    source.structures.occupancy = v / 100
    source.structures.b_factor = puw.quantity(v, "angstrom**2")


def _verify(source, output, report):
    back = report["output_to_source_atom_indices"]
    forward = report["source_to_output_atom_indices"]
    assert len(forward) == report["n_source_atoms"] == source.get_n_atoms()
    assert len(back) == report["n_output_atoms"] == output.get_n_atoms()
    original = np.flatnonzero(forward >= 0)
    retained = forward[original]
    generated = np.flatnonzero(back < 0)
    np.testing.assert_array_equal(back[retained], original)
    np.testing.assert_array_equal(report["generated_output_atom_indices"], generated)
    np.testing.assert_array_equal(
        report["removed_source_atom_indices"], np.flatnonzero(forward < 0)
    )
    np.testing.assert_array_equal(
        msm.element.atom.compose_atom_maps([report])["source_to_output_atom_indices"],
        forward,
    )
    for attr, unit in (
        ("coordinates", "nm"),
        ("b_factor", "nm**2"),
        ("occupancy", None),
    ):
        first = getattr(source.structures, attr)
        second = getattr(output.structures, attr)
        if unit:
            first = puw.get_value(first, to_unit=unit)
            second = puw.get_value(second, to_unit=unit)
        np.testing.assert_array_equal(first[:, original], second[:, retained])
        if attr != "coordinates":
            assert np.isnan(second[:, generated]).all()


@pytest.mark.parametrize("group_dtype", ["int64", "Int64"])
def test_proline_preserves_observations_without_matching_regenerated_cb(
    tmp_path, monkeypatch, group_dtype, fixed_val
):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    source = fixed_val
    source.topology.atoms["group_index"] = source.topology.atoms["group_index"].astype(
        group_dtype
    )
    _observations(source)
    before = source.copy()
    result, view = msm.build.mutate(
        source,
        {1: "PRO"},
        attribute_policy=PRESERVE,
        return_report=True,
        return_recorda=True,
    )
    output, report = result["molecular_system"], result["report"]
    _verify(source, output, report)
    assert (
        report["schema"] == "molsysmt.atom_map@1"
        and report["method"] == "native_mutation"
    )
    assert report["status"] == "changed" and report["unassessed"] == []
    assert report["substitutions"] == [
        dict(
            source_group_index=1,
            output_group_index=1,
            source_group_name="VAL",
            target_group_name="PRO",
            remaining_missing_heavy_atoms=[],
        )
    ]
    np.testing.assert_array_equal(
        report["source_to_output_atom_indices"],
        [0, 1, 2, 3, 4, -1, -1, -1, 5, 6, 10, 11],
    )
    cb = msm.select(output, 'atom_name=="CB"')
    assert len(cb) == 1 and report["output_to_source_atom_indices"][cb[0]] == -1
    assert report["structural_attributes"] == {
        k: dict(status="partial", n_missing_entries=4) for k in PRESERVE
    }
    pd.testing.assert_frame_equal(source.topology.groups, before.topology.groups)
    pd.testing.assert_frame_equal(
        source.chemical_states.get_bonds(), before.chemical_states.get_bonds()
    )
    assert (
        source.chemical_states.get_preparation_history()
        == before.chemical_states.get_preparation_history()
    )
    for field in ("occupancy", "b_factor", "coordinates"):
        a, b = (getattr(s.structures, field) for s in (source, before))
        if field != "occupancy":
            a, b = puw.get_value(a), puw.get_value(b)
        np.testing.assert_array_equal(a, b)
    reopened = recorda.inspect_operation(view.journal_path, view.operation_id)
    facts = reopened.operations[0]["outputs"]["mutation"]
    assert facts["n_generated"] == facts["n_removed"] == 3
    assert (
        facts["output_to_source_int64_le_sha256"]
        == sha256(
            report["output_to_source_atom_indices"].astype("<i8").tobytes()
        ).hexdigest()
    )
    report["source_to_output_atom_indices"][0] = -1
    path = tmp_path / "mutant.h5msm"
    msm.h5msm.write(output, path)
    saved = msm.h5msm.read(path)
    history = saved.chemical_states.get_preparation_history()
    stored = history[-1]["report"]
    assert stored["source_to_output_atom_indices"][0] == 0
    assert stored["n_source_atoms"] == stored["n_output_atoms"] == 12
    step = history[stored["reconstruction_history_index"]]["report"]
    assert (
        step["method"] == "native_heavy_atom_completion" and step["n_source_atoms"] == 9
    )
    _verify(source, saved, stored)


def test_multiple_substitutions_preserve_occurrences_and_permuted_atoms():
    source = _heavy("AceValAlaValNme")
    source = msm.permute_atoms(source, np.arange(source.get_n_atoms())[::-1])
    _observations(source)
    data = msm.build.mutate(
        source,
        {"VAL": "GLY", "ALA": "VAL"},
        keys="group_name",
        attribute_policy=PRESERVE,
        return_report=True,
    )
    output, report = data["molecular_system"], data["report"]
    _verify(source, output, report)
    assert output.topology.groups.group_name.tolist() == [
        "ACE",
        "GLY",
        "VAL",
        "GLY",
        "NME",
    ]
    assert [r["source_group_index"] for r in report["substitutions"]] == [1, 2, 3]
    for direction in (
        "output_to_source_group_indices",
        "source_to_output_group_indices",
    ):
        np.testing.assert_array_equal(report[direction], np.arange(5))


def test_disjoint_request_archives_identity_and_absent_fields_stay_absent(fixed_val):
    source = fixed_val
    data = msm.build.mutate(
        source, {1: "GLY"}, selection=[0], return_report=True, attribute_policy=PRESERVE
    )
    report = data["report"]
    assert data["molecular_system"] is not source and report["status"] == "unchanged"
    assert (
        report["reconstruction_history_index"] is None and not report["substitutions"]
    )
    np.testing.assert_array_equal(
        report["source_to_output_atom_indices"], np.arange(12)
    )
    output = msm.build.mutate(source, {1: "PRO"}, attribute_policy=PRESERVE)
    assert output.structures.occupancy is output.structures.b_factor is None
    assert (
        output.chemical_states.get_preparation_history()[-1]["report"]["method"]
        == "native_mutation"
    )
    _observations(source)
    default = msm.build.mutate(source, {1: "PRO"})
    assert default.structures.occupancy is default.structures.b_factor is None
    assert (
        default.chemical_states.get_preparation_history()[-1]["report"]["method"]
        == "native_heavy_atom_completion"
    )


def test_extended_phi_refuses_proline_closure_without_moving_the_backbone():
    source = _heavy("AceValNme")
    source = msm.structure.set_dihedral_angles(
        source,
        dihedral_quartets=msm.chemical_states.get_dihedral_quartets(source, phi=True),
        angles=puw.quantity([-180.0], "degree"),
        pbc=False,
    )
    _observations(source)
    with pytest.warns(UnassessedResidueWarning):
        result = msm.build.mutate(
            source, {1: "PRO"}, attribute_policy=PRESERVE, return_report=True
        )
    output, report = result["molecular_system"], result["report"]
    _verify(source, output, report)
    assert report["status"] == "incomplete"
    assert len(report["generated_output_atom_indices"]) == 0
    assert msm.build.get_missing_heavy_atoms(output) == {1: ["CB", "CD", "CG"]}


def test_degenerate_anchors_remain_unassessed():
    source = _heavy("AlaValPro")
    _observations(source)
    indices = msm.select(source, 'group_index==1 and atom_name in ["N","CA","C"]')
    xyz = puw.get_value(source.structures.coordinates, to_unit="nm").copy()
    xyz[0, indices] = xyz[0, indices[0]]
    source.structures.coordinates = puw.quantity(xyz, "nm")
    with pytest.warns(UnassessedResidueWarning, match="invalid observed anchors"):
        result = msm.build.mutate(
            source, {1: "TRP"}, attribute_policy=PRESERVE, return_report=True
        )
    output, report = result["molecular_system"], result["report"]
    _verify(source, output, report)
    assert (
        report["status"] == "incomplete" and report["unassessed"][0]["group_index"] == 1
    )
    assert (
        report["substitutions"][0]["remaining_missing_heavy_atoms"]
        == msm.build.get_missing_heavy_atoms(output)[1]
    )


def test_crosslinks_and_unmapped_hydrogens_are_never_silently_dropped():
    source = _heavy("CysAlaCys")
    sulfur = msm.select(source, 'atom_name=="SG"')
    source.chemical_states.add_bonds([sulfur])
    with pytest.raises(StructuralInconsistencyError, match="link between groups"):
        msm.build.mutate(
            source, {0: "ALA"}, return_report=True, attribute_policy=PRESERVE
        )
    with pytest.raises(NotImplementedMethodError, match="without hydrogens"):
        msm.build.mutate(
            msm.build.build_peptide("AceValNme"), {1: "PRO"}, return_report=True
        )
    with pytest.raises(NotImplementedMethodError):
        msm.build.mutate(source, {1: "GLY"}, return_report=True, engine="PDBFixer")


def test_nonmonotone_atom_axis_does_not_redirect_a_single_rebuild():
    source = _heavy("AceValAlaValNme")
    source = msm.permute_atoms(source, np.arange(source.get_n_atoms())[::-1])
    _observations(source)
    result = msm.build.mutate(
        source, {1: "ILE"}, return_report=True, attribute_policy=PRESERVE
    )
    output, report = result["molecular_system"], result["report"]
    _verify(source, output, report)
    expected = ["ACE", "ILE", "ALA", "VAL", "NME"]
    assert output.topology.groups.group_name.tolist() == expected
    generated = report["generated_output_atom_indices"]
    assert len(generated) == 4
    assert set(output.topology.atoms.iloc[generated].group_index) == {1}
    ordinary = msm.build.mutate(source, {1: "ILE"})
    assert ordinary.topology.groups.group_name.tolist() == expected
    assert not msm.build.get_missing_heavy_atoms(ordinary, selection=[1])


def test_retained_atom_label_changes_still_rejected(monkeypatch, fixed_val):
    from importlib import import_module

    repair = import_module("molsysmt.build.add_missing_heavy_atoms")
    original = repair.add_missing_heavy_atoms

    def relabel(*args, **kwargs):
        result = original(*args, **kwargs)
        result["molecular_system"].topology.atoms.at[0, "atom_id"] = "changed"
        return result

    monkeypatch.setattr(repair, "add_missing_heavy_atoms", relabel)
    with pytest.raises(StructuralInconsistencyError, match="Retained atom identities"):
        msm.build.mutate(
            fixed_val, {1: "PRO"}, return_report=True, attribute_policy=PRESERVE
        )
