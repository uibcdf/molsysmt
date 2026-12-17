"""
Tests for mutate(engine='MolSysMT') — no external dependencies required.
"""

import numpy as np
import pandas as pd
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import (
    StructuralAttributeDropWarning,
    StructuralInconsistencyError,
    UnassessedResidueWarning,
)


@pytest.fixture(scope="module")
def ala_val_pro():
    return msm.build.build_peptide("AlaValPro", engine="MolSysMT")


# ── group name changes ────────────────────────────────────────────────────────


def test_mutate_group_name_changes(ala_val_pro):
    mutated = msm.build.mutate(
        ala_val_pro, mutations={1: "GLY"}, keys="group_index", engine="MolSysMT"
    )
    names = msm.get(mutated, element="group", group_name=True)
    assert names[1] == "GLY"


def test_mutate_other_groups_unchanged(ala_val_pro):
    mutated = msm.build.mutate(
        ala_val_pro, mutations={1: "GLY"}, keys="group_index", engine="MolSysMT"
    )
    names = msm.get(mutated, element="group", group_name=True)
    assert names[0] == "ALA"
    assert names[2] == "PRO"


# ── atom counts ───────────────────────────────────────────────────────────────


def test_mutate_val_to_gly_atom_count(ala_val_pro):
    """VAL→GLY: loses CB, CG1, CG2 sidechain (3 heavy + their H's)."""
    mutated = msm.build.mutate(
        ala_val_pro, mutations={1: "GLY"}, keys="group_index", engine="MolSysMT"
    )
    n_after = msm.get(mutated, n_atoms=True)
    n_before = msm.get(ala_val_pro, n_atoms=True)
    assert n_after < n_before


def test_mutate_partial_valine_to_isoleucine_preserves_both_stereocenters(ala_val_pro):
    source = msm.extract(
        ala_val_pro,
        selection='atom_type!="H" and not (group_index==1 and atom_name=="CG2")',
    )
    source.topology.atoms["atom_id"] = [
        f"{i:04d}" for i in range(source.topology.n_atoms)
    ]
    mutated = msm.build.mutate(source, mutations={1: "ILE"})
    observed = source.topology.atoms
    atoms = mutated.topology.atoms
    indices = {
        atom.atom_name: i for i, atom in atoms[atoms.group_index == 1].iterrows()
    }
    assert set(indices) == {"N", "CA", "C", "O", "CB", "CG1", "CG2", "CD1"}
    pairs = mutated.chemical_states.get_bonds()[["atom1_index", "atom2_index"]]
    names = {index: name for name, index in indices.items()}
    local = {
        frozenset((names[a], names[b]))
        for a, b in pairs.itertuples(index=False, name=None)
        if a in names and b in names
    }
    assert local == {
        frozenset(edge)
        for edge in (
            ("N", "CA"),
            ("CA", "C"),
            ("C", "O"),
            ("CA", "CB"),
            ("CB", "CG1"),
            ("CB", "CG2"),
            ("CG1", "CD1"),
        )
    }
    xyz = msm.pyunitwizard.get_value(mutated.structures.coordinates, to_unit="nm")[0]
    input_xyz = msm.pyunitwizard.get_value(source.structures.coordinates, to_unit="nm")[
        0
    ]
    retained = observed[
        (observed.group_index != 1) | observed.atom_name.isin(["N", "CA", "C", "O"])
    ]
    output_rows = {(row.group_index, row.atom_name): i for i, row in atoms.iterrows()}
    for index, row in retained.iterrows():
        output_index = output_rows[row.group_index, row.atom_name]
        assert atoms.at[output_index, "atom_id"] == row.atom_id
        np.testing.assert_array_equal(xyz[output_index], input_xyz[index])

    # 1ATP, ILE E 46, deposited ATOM records 263–269 in angstroms.
    reference = dict(
        N=[4.018, 22.249, 7.811],
        CA=[3.895, 21.762, 9.147],
        C=[5.158, 21.190, 9.770],
        CB=[2.690, 20.850, 9.194],
        CG1=[1.521, 21.660, 8.631],
        CG2=[2.403, 20.441, 10.634],
    )
    for center, neighbors in (("CA", ["N", "C", "CB"]), ("CB", ["CA", "CG1", "CG2"])):
        expected = np.linalg.det(
            (np.asarray([reference[n] for n in neighbors]) - reference[center]) / 10
        )
        measured = np.linalg.det(
            xyz[[indices[n] for n in neighbors]] - xyz[indices[center]]
        )
        assert abs(measured) > 0.001 and np.sign(measured) == np.sign(expected)


def test_mutate_val_to_trp_builds_an_indole_with_retained_backbone(ala_val_pro):
    """Check both ring closures, handedness and exact observed positions."""
    original = ala_val_pro.copy()
    mutated = msm.build.mutate(
        ala_val_pro, mutations={1: "TRP"}, keys="group_index", engine="MolSysMT"
    )
    assert msm.build.get_missing_heavy_atoms(mutated) == {}
    assert msm.get(mutated, element="group", group_name=True) == ["ALA", "TRP", "PRO"]
    indices = msm.select(mutated, 'group_index==1 and atom_type!="H"')
    atoms = dict(zip(msm.get(mutated, selection=indices, atom_name=True), indices))
    assert set(atoms) == {
        "N",
        "CA",
        "C",
        "O",
        "CB",
        "CG",
        "CD1",
        "CD2",
        "CE2",
        "CE3",
        "CZ2",
        "CZ3",
        "CH2",
        "NE1",
    }
    expected_ring = [
        ("CG", "CD1"),
        ("CD1", "NE1"),
        ("NE1", "CE2"),
        ("CE2", "CD2"),
        ("CD2", "CG"),
        ("CD2", "CE3"),
        ("CE3", "CZ3"),
        ("CZ3", "CH2"),
        ("CH2", "CZ2"),
        ("CZ2", "CE2"),
    ]
    bonds = mutated.chemical_states.get_bonds()
    pairs = {frozenset(row) for row in bonds[["atom1_index", "atom2_index"]].values}
    xyz = msm.pyunitwizard.get_value(mutated.structures.coordinates, to_unit="nm")[0]
    for left, right in expected_ring:
        assert frozenset((atoms[left], atoms[right])) in pairs
        assert 0.125 < np.linalg.norm(xyz[atoms[left]] - xyz[atoms[right]]) < 0.160
    ring = xyz[
        [
            atoms[name]
            for name in sorted({name for pair in expected_ring for name in pair})
        ]
    ]
    _, singular_values, _ = np.linalg.svd(ring - ring.mean(axis=0))
    assert singular_values[-1] < 0.015
    n, ca, c, cb = xyz[[atoms[name] for name in ("N", "CA", "C", "CB")]]
    original_indices = msm.select(ala_val_pro, "group_index==1")
    original_atoms = dict(
        zip(
            msm.get(ala_val_pro, selection=original_indices, atom_name=True),
            original_indices,
        )
    )
    original_xyz = msm.pyunitwizard.get_value(
        ala_val_pro.structures.coordinates, to_unit="nm"
    )[0]
    old_n, old_ca, old_c, old_cb = original_xyz[
        [original_atoms[name] for name in ("N", "CA", "C", "CB")]
    ]
    chirality = np.dot(np.cross(n - ca, c - ca), cb - ca)
    original_chirality = np.dot(
        np.cross(old_n - old_ca, old_c - old_ca), old_cb - old_ca
    )
    assert chirality * original_chirality > 1e-8
    record = mutated.chemical_states.get_preparation_history()[-1]["report"]
    checked_rotamer = record["steps"][0]["coordinate_evidence"][0]["structures"][0][
        "attempts"
    ][-1]
    assert checked_rotamer["status"] == "chosen"
    assert (
        checked_rotamer["intragroup_close_pairs"]
        == checked_rotamer["environment_close_pairs"]
        == 0
    )
    torsions = msm.structure.get_dihedral_angles(
        mutated,
        dihedral_quartets=[
            [atoms[name] for name in ("N", "CA", "CB", "CG")],
            [atoms[name] for name in ("CA", "CB", "CG", "CD1")],
        ],
    )
    measured = msm.pyunitwizard.get_value(torsions, to_unit="degrees")[0]
    error = (measured - checked_rotamer["chi_degrees"] + 180) % 360 - 180
    np.testing.assert_allclose(error, 0, atol=1e-8)
    for group_index in (0, 2):
        before = msm.get(
            original, selection=f"group_index=={group_index}", coordinates=True
        )
        after = msm.get(
            mutated, selection=f"group_index=={group_index}", coordinates=True
        )
        np.testing.assert_array_equal(
            msm.pyunitwizard.get_value(after, to_unit="nm"),
            msm.pyunitwizard.get_value(before, to_unit="nm"),
        )
    for name in ("N", "CA", "C", "O"):
        selection = f'group_index==1 and atom_name=="{name}"'
        np.testing.assert_array_equal(
            msm.pyunitwizard.get_value(
                msm.get(mutated, selection=selection, coordinates=True)
            ),
            msm.pyunitwizard.get_value(
                msm.get(original, selection=selection, coordinates=True)
            ),
        )
    pd.testing.assert_frame_equal(ala_val_pro.topology.atoms, original.topology.atoms)
    pd.testing.assert_frame_equal(ala_val_pro.topology.groups, original.topology.groups)
    np.testing.assert_array_equal(
        msm.pyunitwizard.get_value(ala_val_pro.structures.coordinates),
        msm.pyunitwizard.get_value(original.structures.coordinates),
    )


def test_mutate_to_proline_closes_the_ring_against_a_fixed_peptide_bond(
    ace_val_nme_for_proline,
):
    source = ace_val_nme_for_proline
    with pytest.warns(StructuralAttributeDropWarning):
        mutated = msm.build.mutate(source, mutations={1: "PRO"})
    assert msm.build.get_missing_heavy_atoms(mutated) == {}
    assert msm.get(mutated, element="group", group_name=True) == ["ACE", "PRO", "NME"]

    atoms = mutated.topology.atoms
    target = atoms.loc[atoms.group_index.eq(1)]
    indices = dict(zip(target.atom_name, target.index))
    ring = [indices[name] for name in ("N", "CA", "CB", "CG", "CD")]
    bonds = mutated.chemical_states.get_bonds()
    pairs = {frozenset(pair) for pair in bonds[["atom1_index", "atom2_index"]].values}
    puw = msm.pyunitwizard
    xyz = puw.get_value(mutated.structures.coordinates, to_unit="nm")[0]
    for left, right in zip(ring, ring[1:] + ring[:1], strict=True):
        assert frozenset((left, right)) in pairs
        assert 0.135 < np.linalg.norm(xyz[left] - xyz[right]) < 0.165

    (previous_carbon,) = msm.select(mutated, 'group_index==0 and atom_name=="C"')
    n, ca, cb, _, cd = xyz[ring]
    previous = xyz[previous_carbon] - n
    assert frozenset((previous_carbon, indices["N"])) in pairs
    assert np.linalg.norm(cd - xyz[previous_carbon]) > 0.18
    assert abs(np.dot(np.cross(previous, ca - n), cd - n)) < 1e-12
    original_atoms = source.topology.atoms
    original_target = original_atoms.loc[original_atoms.group_index.eq(1)]
    original_indices = dict(zip(original_target.atom_name, original_target.index))
    original_xyz = puw.get_value(source.structures.coordinates, to_unit="nm")[0]
    old_n, old_ca, old_c, old_cb = original_xyz[
        [original_indices[name] for name in ("N", "CA", "C", "CB")]
    ]
    handedness = np.dot(np.cross(n - ca, xyz[indices["C"]] - ca), cb - ca)
    old_handedness = np.dot(np.cross(old_n - old_ca, old_c - old_ca), old_cb - old_ca)
    assert handedness * old_handedness > 1e-8
    retained = 'group_index!=1 or atom_name in ["N","CA","C","O"]'
    np.testing.assert_array_equal(
        puw.get_value(
            msm.get(mutated, selection=retained, coordinates=True), to_unit="nm"
        ),
        puw.get_value(
            msm.get(source, selection=retained, coordinates=True), to_unit="nm"
        ),
    )

    report = mutated.chemical_states.get_preparation_history()[-1]["report"]
    evidence = report["steps"][0]["coordinate_evidence"][0]
    chosen = evidence["structures"][0]["attempts"][-1]
    assert evidence["ring_placement"] == "sphere_intersection"
    assert chosen["status"] == "chosen"
    assert chosen["environment_close_pairs"] == chosen["intragroup_close_pairs"] == 0
    torsions = msm.structure.get_dihedral_angles(
        mutated, dihedral_quartets=[ring[:4], ring[1:], ring[2:] + ring[:1]]
    )
    measured = puw.get_value(torsions, to_unit="degrees")[0]
    np.testing.assert_allclose(measured, chosen["measured_chi_degrees"], atol=1e-10)
    assert np.max(np.abs(measured - chosen["chi_degrees"])) < 30.0


def test_mutate_refuses_to_remove_a_disulfide_link():
    peptide = msm.build.build_peptide("CysAlaCys")
    sulfur = msm.select(peptide, 'atom_name=="SG"')
    peptide.chemical_states.add_bonds([sulfur])
    original = peptide.copy()
    with pytest.raises(
        StructuralInconsistencyError, match="link between groups 0 and 2"
    ):
        msm.build.mutate(peptide, mutations={0: "ALA"})
    pd.testing.assert_frame_equal(
        peptide.chemical_states.get_bonds(), original.chemical_states.get_bonds()
    )
    pd.testing.assert_frame_equal(peptide.topology.groups, original.topology.groups)


def test_mutate_val_to_trp_keeps_unsupported_inventory_explicit(ala_val_pro):
    """Degenerate placement anchors leave the new target openly incomplete."""
    source = msm.extract(ala_val_pro, selection='atom_type!="H"')
    indices = msm.select(source, 'group_index==1 and atom_name in ["N", "CA", "C"]')
    coordinates = msm.pyunitwizard.get_value(
        source.structures.coordinates, to_unit="nm"
    ).copy()
    coordinates[0, indices] = coordinates[0, indices[0]]
    source.structures.coordinates = msm.pyunitwizard.quantity(coordinates, "nm")
    with pytest.warns(UnassessedResidueWarning, match="TRP.*invalid observed anchors"):
        result = msm.build.mutate(source, {1: "TRP"})
    assert msm.build.get_missing_heavy_atoms(result) == {
        1: ["CB", "CD1", "CD2", "CE2", "CE3", "CG", "CH2", "CZ2", "CZ3", "NE1"]
    }
    source_ids = source.topology.atoms.atom_id
    result_ids = result.topology.atoms.atom_id
    retained = pd.Index(source_ids).get_indexer(result_ids)
    assert (retained >= 0).all()
    np.testing.assert_array_equal(
        msm.pyunitwizard.get_value(result.structures.coordinates, to_unit="nm"),
        coordinates[:, retained],
    )


def test_mutate_gly_has_only_backbone(ala_val_pro):
    """GLY has no sidechain: only N, CA, C, O (+ H atoms)."""
    mutated = msm.build.mutate(
        ala_val_pro, mutations={1: "GLY"}, keys="group_index", engine="MolSysMT"
    )
    atom_names = msm.get(
        mutated,
        element="atom",
        selection='group_index==1 and atom_type!="H"',
        atom_name=True,
    )
    assert set(atom_names) == {"N", "CA", "C", "O"}


def test_mutate_trp_has_full_indole(ala_val_pro):
    """The explicitly requested PDBFixer reconstruction supplies the full indole."""
    mutated = msm.build.mutate(
        ala_val_pro, mutations={1: "TRP"}, keys="group_index", engine="PDBFixer"
    )
    heavy = msm.get(
        mutated,
        element="atom",
        selection='group_index==1 and atom_type!="H"',
        atom_name=True,
    )
    heavy_set = set(heavy)
    for expected in (
        "CB",
        "CG",
        "CD1",
        "CD2",
        "NE1",
        "CE2",
        "CE3",
        "CZ2",
        "CZ3",
        "CH2",
    ):
        assert expected in heavy_set, f"Missing TRP atom: {expected}"


# ── backbone retained ─────────────────────────────────────────────────────────


def test_mutate_backbone_atoms_present(ala_val_pro):
    """Backbone atoms N, CA, C, O must be present after any mutation."""
    mutated = msm.build.mutate(
        ala_val_pro, mutations={1: "LEU"}, keys="group_index", engine="MolSysMT"
    )
    heavy = msm.get(
        mutated,
        element="atom",
        selection='group_index==1 and atom_type!="H"',
        atom_name=True,
    )
    for bb in ("N", "CA", "C", "O"):
        assert bb in heavy


# ── hydrogens ─────────────────────────────────────────────────────────────────


def test_mutate_preserves_hydrogens_when_present(ala_val_pro):
    """If input has H atoms, output should also have H atoms."""
    n_h_before = len(
        msm.get(
            ala_val_pro, element="atom", selection='atom_type=="H"', atom_index=True
        )
    )
    mutated = msm.build.mutate(
        ala_val_pro, mutations={1: "ALA"}, keys="group_index", engine="MolSysMT"
    )
    n_h_after = len(
        msm.get(mutated, element="atom", selection='atom_type=="H"', atom_index=True)
    )
    assert n_h_after > 0
    # ALA has fewer H than VAL sidechain, so totals may differ — just check presence
    _ = n_h_before  # used for context only


# ── mutation specification formats ────────────────────────────────────────────


def test_mutate_via_string_list(ala_val_pro):
    mutated = msm.build.mutate(ala_val_pro, mutations=["VAL-1-GLY"], engine="MolSysMT")
    names = msm.get(mutated, element="group", group_name=True)
    assert names[1] == "GLY"


def test_mutate_via_group_index_dict(ala_val_pro):
    mutated = msm.build.mutate(
        ala_val_pro, mutations={1: "ALA"}, keys="group_index", engine="MolSysMT"
    )
    names = msm.get(mutated, element="group", group_name=True)
    assert names[1] == "ALA"


def test_mutate_via_group_id_dict(ala_val_pro):
    mutated = msm.build.mutate(
        ala_val_pro, mutations={"1": "ALA"}, keys="group_id", engine="MolSysMT"
    )
    names = msm.get(mutated, element="group", group_name=True)
    assert names[1] == "ALA"


def test_mutate_multiple_at_once(ala_val_pro):
    mutated = msm.build.mutate(
        ala_val_pro,
        mutations={0: "LEU", 2: "SER"},
        keys="group_index",
        engine="MolSysMT",
    )
    names = msm.get(mutated, element="group", group_name=True)
    assert names[0] == "LEU"
    assert names[1] == "VAL"  # unchanged
    assert names[2] == "SER"
