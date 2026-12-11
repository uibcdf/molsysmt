"""Template correspondence, rigid geometry and coverage of transferred atoms."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError

pytest.importorskip("Bio")

transfer = msm.build.get_missing_residue_coordinates_from_template


def coordinates(system):
    return puw.get_value(system.structures.get_coordinates(), to_unit="nm")[0]


@pytest.mark.parametrize("units", [["nm", "ps", "radian"], ["pm", "fs", "radian"]])
def test_fit_maps_donor_to_receiver_and_preserves_reported_confidence(tmp_path, units):
    complete = msm.build.build_peptide("AlaGlyValSerThr")
    receiver = msm.extract(complete, selection="group_index!=1")
    original = coordinates(receiver).copy()
    donor = complete.copy()
    rotation = np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1]])
    displaced = coordinates(complete) @ rotation + [0.6, 0.9, -0.3]
    donor.structures.coordinates = puw.quantity(displaced[None], "nm")
    donor_file = tmp_path / "donor.h5msm"
    msm.h5msm.write(donor, donor_file)
    plddt = np.array([80, 81, 82, 83, 84], dtype=float)
    pae = np.arange(25, dtype=float).reshape(5, 5)
    source = {"provider": "AlphaFold DB", "model_version": 4, "model_id": "test-model"}
    gap = {(0, 1): ["GLY"]}
    with puw.context(standard_units=units):
        result = transfer(
            receiver,
            gap,
            donor_file,
            flank_size=1,
            template_source=source,
            template_confidence={"plddt": plddt, "pae": puw.quantity(pae, "angstrom")},
        )
        repaired = msm.build.add_missing_residues(
            receiver, gap, result["residue_coordinates"]
        )

    report = result["report"]
    assert report["status"] == "within_cn_distance_bounds"
    assert report["fit_rmsd"]["value"] < 1e-12
    assert report["geometry"]["cn_distance_within_bounds"].tolist() == [True, True]
    assert report["geometry"]["distance_unit"] == "nm"
    assert report["geometry"]["angle_unit"] == "radian"
    assert report["fit_group_pairs"].tolist() == [[0, 0], [1, 2]]
    assert report["template"]["source"] == source
    assert report["template"]["source"] is not source
    assert report["template"]["form"] == "file:h5msm"
    assert report["template"]["group_indices"] == [1]
    scope = report["template"]["confidence"]
    assert scope["template_group_indices"].tolist() == [0, 1, 2]
    np.testing.assert_array_equal(scope["plddt"], plddt[:3])
    assert scope["pae"]["unit"] == "nm"
    np.testing.assert_allclose(scope["pae"]["values"], pae[:3, :3] * 0.1)
    for name, index in report["template"]["atom_indices"][0].items():
        supplied = result["residue_coordinates"][(0, 1)][0][name]
        np.testing.assert_allclose(
            puw.get_value(supplied, to_unit="nm"),
            coordinates(complete)[index],
            atol=1e-12,
        )
    np.testing.assert_array_equal(coordinates(receiver), original)
    np.testing.assert_array_equal(coordinates(msm.h5msm.read(donor_file)), displaced)
    assert repaired.topology.groups["group_name"].tolist() == [
        "ALA",
        "GLY",
        "VAL",
        "SER",
        "THR",
    ]


def test_1brs_two_junctions_require_adjustment_and_report_incomplete_template():
    path = msm.systems["Barnase-Barstar"]["1brs.bcif.gz"]
    original = msm.convert(path)
    before = coordinates(original).copy()
    gaps, detection = msm.build.get_missing_residues(
        path, selection='chain_id=="E"', return_report=True
    )
    names = ["GLU", "ASN"]
    gap = {key: residues for key, residues in gaps.items() if residues == names}
    result = transfer(
        original, gap, original, template_chain_index=5, detection_report=detection
    )
    report = result["report"]
    assert report["source_chain_index"] == 4
    labels = original.topology.groups["group_id"]
    assert labels.iloc[report["fit_group_pairs"][:, 1]].tolist() == [
        "62",
        "63",
        "66",
        "67",
    ]
    assert labels.iloc[report["template"]["group_indices"]].tolist() == ["64", "65"]
    assert report["status"] == "requires_adjustment"
    assert report["geometry"]["cn_distance_within_bounds"].tolist() == [False, False]
    np.testing.assert_allclose(
        report["geometry"]["cn_distance"], [0.17129, 0.08287], atol=1e-5
    )
    assert [row["side"] for row in report["junctions"]] == ["previous", "next"]
    assert [row["atom_names"] for row in report["template"]["missing_heavy_atoms"]] == [
        ["CG", "CD", "OE1", "OE2"],
        ["CG", "OD1", "ND2"],
    ]
    np.testing.assert_array_equal(coordinates(original), before)


def test_1tcd_terminal_candidate_matches_deposited_gap():
    path = msm.systems["TcTIM"]["1tcd.bcif.gz"]
    original = msm.convert(path)
    gaps, detection = msm.build.get_missing_residues(
        path, selection='chain_id=="A"', return_report=True
    )
    result = transfer(
        original, gaps, original, template_chain_index=1, detection_report=detection
    )
    report = result["report"]
    assert report["status"] == "within_cn_distance_bounds"
    assert report["template"]["missing_heavy_atoms"] == []
    assert len(result["residue_coordinates"][(0, 0)][0]) == 6
    (junction,) = report["junctions"]
    assert junction["side"] == "next"
    labels = original.topology.groups["group_id"]
    assert labels.iat[junction["source_group_index"]] == "4"
    assert labels.iat[junction["template_group_index"]] == "3"
    assert report["geometry"]["cn_distance"][0] == pytest.approx(0.12444, abs=1e-5)
    assert report["geometry"]["adjacent_angles"].shape == (1, 2)


def test_ambiguity_rejects_until_an_alignment_is_declared():
    donor = msm.build.build_peptide("AlaAlaAla")
    receiver = msm.extract(donor, selection="group_index==0")
    gap = {(0, 1): ["ALA"]}
    with pytest.raises(ArgumentError, match="Several optimal alignments"):
        transfer(receiver, gap, donor)
    result = transfer(receiver, gap, donor, alignment_index=0)
    assert result["report"]["alignment_index"] == 0
    assert result["report"]["unique_alignment_required"] is False


def test_template_transfer_uses_regional_agreement_without_choosing_an_alignment():
    complete = msm.build.build_peptide("AlaGlyValSerAlaAlaLeuLys")
    receiver = msm.extract(complete, selection="group_index!=2")
    donor = msm.build.build_peptide("AlaGlyValSerAlaAlaAlaLeuLys")
    gap = {(0, 2): ["VAL"]}
    with pytest.raises(ArgumentError, match="Several optimal alignments"):
        transfer(receiver, gap, donor, flank_size=1)

    unresolved = transfer(receiver, gap, donor, flank_size=1, max_alignments=2)
    assert unresolved["residue_coordinates"] is None
    assert unresolved["report"]["status"] == "alignment_unevaluated"
    assert unresolved["report"]["geometry"] is None

    result = transfer(receiver, gap, donor, flank_size=1, max_alignments=3)
    report = result["report"]
    assert report["alignment_index"] is None
    assert report["alignment_region"]["reference_indices"] == (1, 2, 3)
    assert report["alignment_region"]["examined_alignments"] == 3
    assert report["template"]["group_indices"] == [2]
    assert report["fit_group_pairs"].tolist() == [[1, 1], [2, 3]]
    assert result["residue_coordinates"][(0, 2)]
    assert report["geometry"]["cn_distance_within_bounds"].all()


def test_template_transfer_reports_conflict_before_geometry():
    donor = msm.build.build_peptide("AlaAlaAla")
    receiver = msm.extract(donor, selection="group_index==0")
    result = transfer(receiver, {(0, 1): ["ALA"]}, donor, max_alignments=10)
    assert result["residue_coordinates"] is None
    assert result["report"]["status"] == "alignment_conflicting"
    assert result["report"]["geometry"] is None
    assert len(result["report"]["alignment_region"]["witnesses"]) == 2


def test_missing_side_chain_and_missing_backbone_are_distinct():
    donor = msm.build.build_peptide("AlaGluVal")
    receiver = msm.extract(donor, selection="group_index!=1")
    gap = {(0, 1): ["GLU"]}
    partial = msm.remove(donor, selection='group_index==1 and atom_name=="CD"')
    report = transfer(receiver, gap, partial)["report"]
    assert report["status"] == "incomplete_template"
    assert report["template"]["missing_heavy_atoms"] == [
        {"group_index": 1, "atom_names": ["CD"]}
    ]
    broken = msm.remove(donor, selection='group_index==1 and atom_name=="N"')
    with pytest.raises(StructuralInconsistencyError, match="lacks backbone"):
        transfer(receiver, gap, broken)


def test_confidence_must_match_template_group_axes_and_have_length_units():
    donor = msm.build.build_peptide("AlaGlyVal")
    receiver = msm.extract(donor, selection="group_index!=1")
    gap = {(0, 1): ["GLY"]}
    for confidence in (
        {"plddt": [90, 91]},
        {"plddt": [90, 101, 90]},
        {"pae": puw.quantity(np.ones((2, 2)), "nm")},
        {"pae": np.ones((3, 3))},
    ):
        with pytest.raises(ArgumentError, match="template_confidence"):
            transfer(receiver, gap, donor, template_confidence=confidence)
