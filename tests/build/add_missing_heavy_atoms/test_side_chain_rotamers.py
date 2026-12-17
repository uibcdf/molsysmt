"""Validate ranked native placement against fixed, independently checked inputs."""

from pathlib import Path

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import (
    StructuralAttributeDropWarning,
    UnassessedResidueWarning,
)


@pytest.fixture(scope="module")
def incomplete_trp():
    complete = msm.build.build_peptide("AlaTrpPro")
    return msm.extract(
        complete,
        selection='atom_type!="H" and (group_index!=1 or atom_name in ["N","CA","C","O"])',
    )


def _repair(source):
    return msm.build.add_missing_heavy_atoms(
        source,
        selection=[1],
        side_chain_method="rotamer",
        return_report=True,
    )


def _attempts(report):
    return report["steps"][0]["coordinate_evidence"][0]["structures"][0]["attempts"]


def _group_atoms(system):
    atoms = system.topology.atoms
    group = atoms.loc[atoms.group_index.eq(1)]
    return dict(zip(group.atom_name, group.index))


def _place_blocker(source, xyz):
    builder = msm.MolSysBuilder()
    atom = builder.add_atom(atom_name="HE", atom_type="He")
    builder.add_group([atom], group_name="HE")
    builder.set_coordinates(puw.quantity(xyz, "nm"))
    return msm.merge([source, builder.build()])


@pytest.mark.parametrize("periodic", [False, True])
def test_crowded_site_tries_lower_frequency_rotamers(incomplete_trp, periodic):
    clear = _repair(incomplete_trp)
    placed = clear["molecular_system"]
    xyz = puw.get_value(
        msm.get(placed, selection='atom_name=="CH2"', coordinates=True), to_unit="nm"
    )
    box_size = 4.0
    if periodic:
        xyz = xyz + [box_size, 0, 0]
    crowded = _place_blocker(incomplete_trp, xyz)
    if periodic:
        crowded.structures.box = puw.quantity(box_size * np.eye(3)[None], "nm")

    outcome = _repair(crowded)
    output = outcome["molecular_system"]
    report = outcome["report"]
    attempts = _attempts(report)
    assert attempts[0]["rotamer"] == _attempts(clear["report"])[0]["rotamer"]
    assert attempts[0]["status"] == "short_contacts"
    assert attempts[0]["environment_close_pairs"] > 0
    assert attempts[-1]["status"] == "chosen"
    assert attempts[0]["frequency_percent"] > attempts[-1]["frequency_percent"]

    blocker = msm.select(output, 'atom_name=="HE"')[0]
    coordinates = puw.get_value(output.structures.coordinates, to_unit="nm")[0]
    relative = coordinates[report["generated_atom_indices"]] - coordinates[blocker]
    if periodic:
        relative -= np.round(relative / box_size) * box_size
    assert np.min(np.linalg.norm(relative, axis=1)) > 0.18
    np.testing.assert_array_equal(
        coordinates[report["source_to_output_atom_indices"]],
        puw.get_value(crowded.structures.coordinates, to_unit="nm")[0],
    )


def test_a_failed_structure_preserves_the_group_in_both_structures(incomplete_trp):
    complete = _repair(incomplete_trp)["molecular_system"]
    cb = puw.get_value(
        msm.get(
            complete,
            selection='group_index==1 and atom_name=="CB"',
            coordinates=True,
        ),
        to_unit="nm",
    )
    repeated = msm.concatenate_structures([incomplete_trp, incomplete_trp])
    crowded = _place_blocker(repeated, np.concatenate((cb + [10, 0, 0], cb)))
    before = puw.get_value(crowded.structures.coordinates, to_unit="nm").copy()
    with pytest.warns(UnassessedResidueWarning, match="structure index 1"):
        outcome = _repair(crowded)
    report = outcome["report"]
    assert report["status"] == "unchanged"
    assert report["generated_atom_indices"].size == 0
    checks = report["unassessed"][0]["coordinate_evidence"]["structures"]
    assert checks[0]["attempts"][-1]["status"] == "chosen"
    assert all(row["status"] == "short_contacts" for row in checks[1]["attempts"])
    np.testing.assert_array_equal(
        puw.get_value(outcome["molecular_system"].structures.coordinates, to_unit="nm"),
        before,
    )


def test_a_distal_lysine_gap_preserves_the_observed_torsions():
    source = msm.extract(
        msm.build.build_peptide("AlaLysAla"),
        selection='atom_type!="H" and atom_name not in ["CE","NZ"]',
    )
    with pytest.warns(StructuralAttributeDropWarning):
        outcome = _repair(source)
    output, report = outcome["molecular_system"], outcome["report"]
    assert msm.build.get_missing_heavy_atoms(output) == {}
    assert output.get_n_atoms() == source.get_n_atoms() + 2
    assert _attempts(report)[0]["status"] == "observed_torsion_mismatch"
    atom = _group_atoms(output)
    xyz = puw.get_value(output.structures.coordinates, to_unit="nm")[0]
    bonds = output.chemical_states.get_bonds()
    pairs = {frozenset(pair) for pair in bonds[["atom1_index", "atom2_index"]].values}
    for left, right in [(atom["CD"], atom["CE"]), (atom["CE"], atom["NZ"])]:
        assert frozenset((left, right)) in pairs
        assert 0.135 < np.linalg.norm(xyz[left] - xyz[right]) < 0.165
    before = puw.get_value(source.structures.coordinates, to_unit="nm")[0]
    np.testing.assert_array_equal(xyz[report["source_to_output_atom_indices"]], before)

    quartets = [("N", "CA", "CB", "CG"), ("CA", "CB", "CG", "CD")]
    torsions = msm.structure.get_dihedral_angles(
        output, dihedral_quartets=[[atom[name] for name in q] for q in quartets]
    )
    observed = _attempts(report)[-1]["observed_chi_degrees"]
    measured = puw.get_value(torsions, to_unit="degrees")[0]
    np.testing.assert_allclose(measured, observed[:2], atol=1e-10)
    assert observed[2:] == [None, None]


@pytest.mark.parametrize(
    "missing, torsion, pucker",
    [
        (["CG"], None, "Cg_exo"),
        (["CG", "CD"], None, "Cg_exo"),
        (["CG", "CD"], 142.5, "Cg_endo"),
    ],
)
def test_partially_observed_proline_preserves_its_retained_ring_atoms(
    missing, torsion, pucker
):
    source = msm.extract(
        msm.build.build_peptide("AlaProAla"),
        selection=f'atom_type!="H" and (group_index!=1 or atom_name not in {missing})',
    )
    if torsion is not None:
        # The missing CG and CD open the ring. Specify the retained anchor
        # geometry that rules out the first pucker independently of construction.
        previous = msm.select(source, 'group_index==0 and atom_name=="C"')[0]
        atom = _group_atoms(source)
        source = msm.structure.set_dihedral_angles(
            source,
            dihedral_quartets=[[previous, atom["N"], atom["CA"], atom["CB"]]],
            angles=puw.quantity([torsion], "degree"),
            pbc=False,
        )
    with pytest.warns(StructuralAttributeDropWarning):
        outcome = _repair(source)
    output, report = outcome["molecular_system"], outcome["report"]
    assert msm.build.get_missing_heavy_atoms(output) == {}
    generated = output.topology.atoms.iloc[report["generated_atom_indices"]]
    assert set(generated.atom_name) == set(missing)
    attempts = _attempts(report)
    if pucker == "Cg_endo":
        assert attempts[0]["rotamer"] == "Cg_exo"
        assert attempts[0]["status"] == "ring_geometry_rejected"
    assert attempts[-1]["rotamer"] == pucker
    assert attempts[-1]["status"] == "chosen"
    atoms = _group_atoms(output)
    xyz = puw.get_value(output.structures.coordinates, to_unit="nm")[0]
    before = puw.get_value(source.structures.coordinates, to_unit="nm")[0]
    np.testing.assert_array_equal(xyz[report["source_to_output_atom_indices"]], before)
    gamma = xyz[atoms["CG"]]
    for neighbor in ("CB", "CD"):
        assert 0.135 < np.linalg.norm(gamma - xyz[atoms[neighbor]]) < 0.165


def test_incompatible_observed_proline_anchors_are_left_unchanged():
    source = msm.extract(
        msm.build.build_peptide("AlaProAla"),
        selection='atom_type!="H" and (group_index!=1 or atom_name!="CG")',
    )
    atoms = _group_atoms(source)
    before = puw.get_value(source.structures.coordinates, to_unit="nm").copy()
    before[0, atoms["CD"]] = before[0, atoms["CB"]] + [0.4, 0.0, 0.0]
    source.structures.coordinates = puw.quantity(before, "nm")

    with pytest.warns(UnassessedResidueWarning, match="no rotamer passed the screen"):
        outcome = _repair(source)
    output, report = outcome["molecular_system"], outcome["report"]
    assert report["generated_atom_indices"].size == 0
    assert msm.build.get_missing_heavy_atoms(output) == {1: ["CG"]}
    assert report["status"] == "unchanged"
    unassessed = report["unassessed"][0]["coordinate_evidence"]
    attempts = unassessed["structures"][0]["attempts"]
    assert attempts and all(
        row["status"] == "ring_geometry_rejected" for row in attempts
    )
    np.testing.assert_array_equal(
        puw.get_value(output.structures.coordinates, to_unit="nm"), before
    )


def test_repair_real_lysine_gaps_preserves_observations_and_round_trips(tmp_path):
    path = (
        Path(__file__).resolve().parents[2]
        / "physchem/data/chemical_templates/1qku.cif.gz"
    )
    receptor = msm.extract(
        msm.convert(path), selection='molecule_type=="protein" and chain_id=="A"'
    )
    source = msm.convert(receptor, to_form="molsysmt.MolSysDict")
    xyz = puw.get_value(receptor.structures.coordinates, to_unit="nm")
    with puw.context(standard_units=["pm", "fs"]):
        with pytest.warns(StructuralAttributeDropWarning):
            outcome = msm.build.add_missing_heavy_atoms(
                source,
                selection=[1, 2],
                side_chain_method="rotamer",
                return_report=True,
            )
        completed = outcome["molecular_system"]
        report = outcome["report"]
        mapping = report["source_to_output_atom_indices"]
        positions = puw.get_value(completed.structures.coordinates, to_unit="nm")
        np.testing.assert_allclose(positions[:, mapping], xyz, atol=2e-15, rtol=0)
        assert completed.get_n_atoms() == receptor.get_n_atoms() + 8
        assert msm.build.get_missing_heavy_atoms(completed) == {0: ["OG"]}
        bonds = completed.chemical_states.get_bonds()
        pairs = {frozenset(row) for row in bonds[["atom1_index", "atom2_index"]].values}
        for group in (1, 2):
            atoms = completed.topology.atoms
            atoms = atoms.loc[atoms.group_index.eq(group)]
            indices = dict(zip(atoms.atom_name, atoms.index))
            names = ["CB", "CG", "CD", "CE", "NZ"]
            for a, b in zip(names, names[1:]):
                assert frozenset((indices[a], indices[b])) in pairs
                distance = np.linalg.norm(
                    positions[0, indices[a]] - positions[0, indices[b]]
                )
                assert 0.135 < distance < 0.165
        filename = str(tmp_path / "rotamer-repair.h5msm")
        msm.convert(completed, to_form=filename)
        restored = msm.convert(filename)
    stored = restored.chemical_states.get_preparation_history()[-1]["report"]
    assert (
        stored["steps"][0]["coordinate_evidence"]
        == report["steps"][0]["coordinate_evidence"]
    )
    np.testing.assert_array_equal(stored["source_to_output_atom_indices"], mapping)
    assert stored["references"] == report["references"]
