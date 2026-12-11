"""Explicit supplied geometry, residue insertion, and operation correspondence."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import ArgumentError


def test_1tcd_ser3_preserves_partial_measurements_and_h5msm_round_trip(tmp_path):
    source = msm.convert(
        msm.systems["TcTIM"]["1tcd.bcif.gz"], selection='group_type == "amino acid"'
    )
    gaps = {(0, 0): ["SER"]}
    proposal = msm.build.get_missing_residue_coordinates_from_template(
        source,
        gaps,
        source,
        template_chain_index=1,
    )
    original_b_factor = puw.get_value(msm.get(source, b_factor=True), to_unit="nm**2")
    original_occupancy = msm.get(source, occupancy=True)
    original_b_factor[0, :2] = [0.0, np.nan]
    original_occupancy[0, :2] = [0.0, np.nan]
    source.structures.b_factor = puw.quantity(original_b_factor, "nm**2")
    source.structures.occupancy = original_occupancy.copy()

    result = msm.build.add_missing_residues(
        source,
        gaps,
        proposal["residue_coordinates"],
        attribute_policy={"b_factor": "preserve", "occupancy": "preserve"},
        return_report=True,
    )
    inserted, report = result["molecular_system"], result["report"]
    inverse = report["atom_map"]["output_to_source_atom_indices"]
    retained = inverse >= 0
    assert inverse.shape == (3824,)
    assert retained.sum() == 3818
    for name in ("b_factor", "occupancy"):
        assert name not in report["atom_map"]["dropped_attributes"]
        assert report["structural_attributes"][name] == {
            "status": "partial",
            "n_missing_entries": 7,
        }

    path = str(tmp_path / "ser3.h5msm")
    msm.h5msm.write(inserted, path)
    reordered = (
        np.flatnonzero(~retained).tolist() + np.flatnonzero(retained)[:2].tolist()
    )
    selection = sorted(reordered)
    extracted = msm.extract(inserted, selection=selection)
    fields = {"b_factor": True, "occupancy": True}
    for system in (inserted, msm.h5msm.read(path), path):
        b_factor, occupancy = msm.get(system, **fields)
        assert puw.check(b_factor, dimensionality={"[L]": 2})
        arrays = (puw.get_value(b_factor, to_unit="nm**2"), occupancy)
        for values, original in zip(
            arrays, (original_b_factor, original_occupancy), strict=True
        ):
            assert values.shape == (1, 3824)
            np.testing.assert_array_equal(
                values[:, retained], original[:, inverse[retained]]
            )
            assert np.isnan(values[:, ~retained]).all()
            assert values[:, inverse == 0].item() == 0.0
            assert np.isnan(values[:, inverse == 1]).all()

    b_factor, occupancy = msm.get(extracted, **fields)
    np.testing.assert_array_equal(
        puw.get_value(b_factor, to_unit="nm**2"),
        puw.get_value(
            msm.get(inserted, selection=selection, b_factor=True), to_unit="nm**2"
        ),
    )
    np.testing.assert_array_equal(
        occupancy, msm.get(inserted, selection=selection, occupancy=True)
    )


def coordinates(molsys):
    return puw.get_value(molsys.structures.coordinates, to_unit="nm")[0]


def positions(molsys, selection, unit="nm"):
    indices = msm.select(molsys, selection=f'({selection}) and atom_type!="H"')
    names = molsys.topology.atoms["atom_name"]
    return {
        names.iat[index]: puw.convert(
            molsys.structures.coordinates[0, index], to_unit=unit
        )
        for index in indices
    }


def group_atom(molsys, group, name):
    (index,) = msm.select(
        molsys, selection=f'group_index=={group} and atom_name=="{name}"'
    )
    return index


def assert_retained_coordinates(source, output, report):
    forward = report["atom_map"]["source_to_output_atom_indices"]
    kept = np.flatnonzero(forward >= 0)
    np.testing.assert_array_equal(
        coordinates(output)[forward[kept]], coordinates(source)[kept]
    )
    inverse = report["atom_map"]["output_to_source_atom_indices"]
    np.testing.assert_array_equal(inverse[forward[kept]], kept)


def test_two_insertions_use_original_chain_positions(tmp_path):
    reference = msm.build.build_peptide("AlaGlyValSerThr")
    source = msm.extract(reference, selection="group_index in [0, 2, 4]")
    gly = positions(reference, "group_index==1", "angstrom")
    ser = positions(reference, "group_index==3")
    source_path = tmp_path / "incomplete.h5msm"
    msm.h5msm.write(source, source_path)
    outcome = msm.build.add_missing_residues(
        source_path,
        {(0, 2): ["SER"], (0, 1): ["GLY"]},
        {(0, 1): [gly], (0, 2): [ser]},
        return_report=True,
    )
    output, report = outcome["molecular_system"], outcome["report"]
    assert output.topology.groups["group_name"].tolist() == [
        "ALA",
        "GLY",
        "VAL",
        "SER",
        "THR",
    ]
    assert source.topology.groups["group_name"].tolist() == ["ALA", "VAL", "THR"]
    np.testing.assert_array_equal(report["source_to_output_group_indices"], [0, 2, 4])
    np.testing.assert_array_equal(
        report["introduced_group_pairs"], [[0, 1], [1, 2], [2, 3], [3, 4]]
    )
    assert report["geometry"]["cn_distance_within_bounds"].tolist() == [True] * 4
    assert_retained_coordinates(source, output, report)
    bonds = output.chemical_states.get_bonds()
    for left, right in report["introduced_group_pairs"]:
        a, b = group_atom(output, left, "C"), group_atom(output, right, "N")
        assert (
            (bonds.atom1_index == min(a, b)) & (bonds.atom2_index == max(a, b))
        ).any()
    for group, payload in ((1, gly), (3, ser)):
        for name, value in payload.items():
            np.testing.assert_array_equal(
                coordinates(output)[group_atom(output, group, name)],
                puw.get_value(value, to_unit="nm"),
            )
    composed = msm.element.atom.compose_atom_maps([report["atom_map"]])
    np.testing.assert_array_equal(
        composed["source_to_output_atom_indices"],
        report["atom_map"]["source_to_output_atom_indices"],
    )

    path = tmp_path / "inserted.h5msm"
    msm.h5msm.write(output, path)
    recovered = msm.h5msm.read(path).chemical_states.get_preparation_history()[-1][
        "report"
    ]
    assert recovered["schema"] == "molsysmt.residue_insertion@1"
    np.testing.assert_array_equal(
        recovered["introduced_group_pairs"], report["introduced_group_pairs"]
    )


def test_c_terminal_extension_replaces_oxt_without_moving_retained_atoms():
    source = msm.build.build_peptide("AlaGly")
    carbon = group_atom(source, 1, "C")
    oxygen = group_atom(source, 1, "O")
    old_terminal_position = coordinates(source)[carbon] + [0, 0, 0.13]
    source = msm.build.add_terminal_atoms(
        source,
        [{"parent_atom_index": carbon, "atom_type": "O", "atom_name": "OXT"}],
        puw.quantity(old_terminal_position.reshape(1, 1, 3), "nm"),
    )["molecular_system"]
    old_oxt = group_atom(source, 1, "OXT")
    c_o = sorted((carbon, oxygen))
    bonds = source.chemical_states.get_bonds()
    source_bond_index = bonds.index[
        (bonds.atom1_index == c_o[0]) & (bonds.atom2_index == c_o[1])
    ].tolist()
    msm.set(source, element="bond", selection=source_bond_index, bond_order=[1])
    source.interactions = {
        "original": msm.Interactions.from_records(
            [],
            n_atoms=source.get_n_atoms(),
            n_structures=1,
            evaluated_structure_indices=[0],
            method="test",
        )
    }
    source.structures.set_column("score", [3.0], depends_on_geometry=True)
    reference = msm.build.build_peptide("AlaGlyVal")
    valine = positions(reference, "group_index==2")
    valine["OXT"] = valine["C"] + puw.quantity([0, 0, 0.13], "nm")
    outcome = msm.build.add_missing_residues(
        source, {(0, 2): ["VAL"]}, {(0, 2): [valine]}, return_report=True
    )
    output, report = outcome["molecular_system"], outcome["report"]
    assert report["atom_map"]["source_to_output_atom_indices"][old_oxt] == -1
    assert old_oxt in report["removed_atom_indices"]
    assert len(msm.select(output, selection='group_index==1 and atom_name=="OXT"')) == 0
    new_oxt = group_atom(output, 2, "OXT")
    assert new_oxt in report["generated_atom_indices"]
    assert report["cleared_bond_order_source_atom_pairs"].tolist() == [c_o]
    forward = report["atom_map"]["source_to_output_atom_indices"]
    first, second = sorted(forward[c_o])
    bonds = output.chemical_states.get_bonds()
    assert bonds.loc[
        (bonds.atom1_index == first) & (bonds.atom2_index == second), "bond_order"
    ].isna().tolist() == [True]
    assert report["atom_map"]["invalidated_interactions"] == ["original"]
    assert output.interactions["original"].evaluated_structure_indices.tolist() == []
    assert output.interactions["original"].n_atoms == output.get_n_atoms()
    assert source.interactions["original"].evaluated_structure_indices.tolist() == [0]
    assert output.structures.get_column("score")["covered"].tolist() == [True]
    assert output.structures.get_column("score")["current"].tolist() == [False]
    assert source.structures.get_column("score")["current"].tolist() == [True]
    assert_retained_coordinates(source, output, report)


def test_report_applies_selected_gap_to_its_original_chain():
    pytest.importorskip("Bio")
    reference = msm.build.build_peptide("AlaGlyVal")
    coordinates_for_gap = positions(reference, "group_index==1")
    incomplete = msm.extract(reference, selection="group_index!=1")
    source = msm.merge([incomplete, incomplete])
    missing, detection = msm.build.get_missing_residues(
        source, selection="chain_index==1", sequence="AGV", return_report=True
    )
    assert missing == {(0, 1): ["GLY"]}
    assert detection["chains"][0]["source_chain_index"] == 1
    outcome = msm.build.add_missing_residues(
        source,
        missing,
        {(0, 1): [coordinates_for_gap]},
        detection_report=detection,
        return_report=True,
    )
    output, report = outcome["molecular_system"], outcome["report"]
    assert tuple(map(len, output.topology.chain_groups)) == (2, 3)
    assert report["insertions"][0]["source_chain_index"] == 1
    assert_retained_coordinates(source, output, report)
    detection["chains"][0]["selection_covers_source_groups"] = False
    with pytest.raises(ArgumentError, match="detection_report"):
        msm.build.add_missing_residues(
            source, missing, {(0, 1): [coordinates_for_gap]}, detection_report=detection
        )


def test_tctim_inserts_supplied_ser_with_deposited_label_and_exact_source_map():
    path = msm.systems["TcTIM"]["1tcd.bcif.gz"]
    source = msm.convert(path)
    missing, detection = msm.build.get_missing_residues(
        path, selection='chain_id=="A"', return_report=True
    )
    assert missing == {(0, 0): ["SER"]}

    # Translate a coordinate witness from the deposit using the two Lys N positions.
    donor = positions(source, 'chain_id=="B" and group_id=="3"')
    anchor = positions(source, 'chain_id=="A" and group_id=="4"')["N"]
    donor_anchor = positions(source, 'chain_id=="B" and group_id=="4"')["N"]
    candidate = {name: point + anchor - donor_anchor for name, point in donor.items()}
    outcome = msm.build.add_missing_residues(
        source,
        missing,
        {(0, 0): [candidate]},
        detection_report=detection,
        return_report=True,
    )
    output, report = outcome["molecular_system"], outcome["report"]
    assert tuple(map(len, output.topology.chain_groups[:2])) == (249, 249)
    assert report["insertions"][0]["group_ids"] == ["3"]
    assert report["introduced_group_pairs"].tolist() == [[0, 1]]
    assert output.topology.groups["group_name"].iloc[:2].tolist() == ["SER", "LYS"]
    c_n = sorted((group_atom(output, 0, "C"), group_atom(output, 1, "N")))
    bonds = output.chemical_states.get_bonds()
    assert bonds.loc[
        (bonds.atom1_index == c_n[0]) & (bonds.atom2_index == c_n[1]), "bond_order"
    ].tolist() == [1]
    assert_retained_coordinates(source, output, report)
    assert len(report["generated_atom_indices"]) == 6


def test_geometry_tool_measures_declared_pairs_and_excludes_bonds():
    molsys = msm.build.build_peptide("AlaGlyVal")
    first_cb, last_cb = group_atom(molsys, 0, "CB"), group_atom(molsys, 2, "CB")
    molsys.structures.set_coordinates(
        indices=[last_cb],
        value=puw.quantity(coordinates(molsys)[first_cb].reshape(1, 1, 3), "nm"),
    )
    report = msm.build.assess_peptide_junctions(molsys, [(0, 1)], selection="all")
    ((ca, c, n, next_ca),) = report["atom_quartets"]
    assert [molsys.topology.atoms["atom_name"].iat[i] for i in (ca, c, n, next_ca)] == [
        "CA",
        "C",
        "N",
        "CA",
    ]
    assert report["cn_distance"][0] == pytest.approx(
        np.linalg.norm(coordinates(molsys)[c] - coordinates(molsys)[n])
    )
    assert report["adjacent_angles"].shape == (1, 2)
    assert report["omega"].shape == (1,)
    pairs = report["clashes"]["clash_atom_pairs"].tolist()
    assert sorted((c, n)) not in pairs
    pair_index = pairs.index(sorted((first_cb, last_cb)))
    assert report["clashes"]["clash_distances"][pair_index] == 0.0


def test_insertion_rejects_missing_or_unitless_coordinates_before_edit():
    molsys = msm.build.build_peptide("AlaGlyVal")
    untouched = coordinates(molsys).copy()
    with pytest.raises(ArgumentError, match="Supply all heavy atoms"):
        msm.build.add_missing_residues(
            molsys, {(0, 1): ["GLY"]}, {(0, 1): [{"N": [0, 0, 0]}]}
        )
    geometry = positions(molsys, "group_index==1")
    for invalid in ([0, 0, 0], puw.quantity([0, 0, 0], "ps")):
        geometry["N"] = invalid
        with pytest.raises(ArgumentError, match="residue_coordinates"):
            msm.build.add_missing_residues(
                molsys, {(0, 1): ["GLY"]}, {(0, 1): [geometry]}
            )
    np.testing.assert_array_equal(coordinates(molsys), untouched)
