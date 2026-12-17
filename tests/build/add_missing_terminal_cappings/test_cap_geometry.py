"""Check ACE and NME alignment against withheld peptide atoms and observed planes."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import StructuralInconsistencyError


def xyz(system):
    return puw.get_value(system.structures.coordinates, to_unit="nm")


def positions(system):
    coordinates = xyz(system)
    return [
        {a.atom_name: coordinates[:, a.Index] for a in rows.itertuples()}
        for _, rows in system.topology.atoms.groupby("group_index")
    ]


def unit(vector):
    return vector / np.linalg.norm(vector, axis=-1, keepdims=True)


def check_plane(left, right, first, last, other):
    carbon, nitrogen = left["C"], right["N"]
    axis = unit(nitrogen - carbon)
    np.testing.assert_allclose(
        np.linalg.norm(nitrogen - carbon, axis=-1), 0.133, atol=1e-7
    )
    across = unit(np.cross(left[first] - carbon, axis))
    for direction in [
        left["O"] - carbon,
        right[last] - nitrogen,
        right[other] - nitrogen,
    ]:
        np.testing.assert_allclose(
            np.sum(across * unit(direction), axis=1), 0, atol=2e-6
        )
    # The carbon substituents must occupy opposite sides of the C-N link.
    np.testing.assert_allclose(
        unit(np.cross(right[last] - nitrogen, axis)), -across, atol=2e-6
    )
    for vector, along in [(left["O"] - carbon, axis), (right[other] - nitrogen, -axis)]:
        angles = np.rad2deg(np.arccos(np.sum(unit(vector) * along, axis=1)))
        assert np.all((angles > 115) & (angles < 126)), angles


def test_caps_recover_withheld_neighbors_in_villin(hp35_pdb_molsys):
    original = positions(hp35_pdb_molsys)
    peptide = msm.extract(
        hp35_pdb_molsys, selection="group_index>=1 and group_index<=34"
    )
    assert peptide.get_n_atoms() == 556
    peptide = msm.append_structures(peptide, peptide, in_place=False)
    rotation = np.array([[0.0, -1.0, 0.0], [0.0, 0.0, 1.0], [-1.0, 0.0, 0.0]])
    shift = np.array([1.0, 2.0, -3.0])
    coordinates = xyz(peptide).copy()
    coordinates[1] = coordinates[0] @ rotation + shift
    peptide.structures.coordinates = puw.quantity(coordinates, "nm")
    result = msm.build.add_missing_terminal_cappings(
        peptide,
        N_terminal="ACE",
        C_terminal="NME",
        return_report=True,
        attribute_policy={"b_factor": "preserve", "occupancy": "preserve"},
    )
    system, report = result["molecular_system"], result["report"]
    np.testing.assert_array_equal(
        xyz(system)[:, report["source_to_output_atom_indices"]], coordinates
    )
    np.testing.assert_allclose(
        xyz(system)[1], xyz(system)[0] @ rotation + shift, atol=2e-6
    )
    ace, first, *_, last, nme = positions(system)
    check_plane(ace, first, "CH3", "CA", "H")
    check_plane(last, nme, "CA", "C", "H")
    assert np.linalg.norm(ace["C"][0] - original[0]["C"][0]) < 0.006
    assert np.linalg.norm(nme["N"][0] - original[-1]["N"][0]) < 0.006
    evidence = report["steps"][-1]["coordinate_evidence"]
    assert [entry["placement"] for entry in evidence] == [
        "nitrogen_hydrogen",
        "carbonyl_oxygen",
    ]


def test_recorda_caps(tmp_path, monkeypatch):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    source = msm.build.build_peptide("AG")
    source.molecular_mechanics = None
    _, view = msm.build.add_missing_terminal_cappings(
        source, N_terminal="ACE", C_terminal="NME", return_recorda=True
    )
    receipt = recorda.inspect_operation(
        view.journal_path, view.operation_id
    ).operations[0]["outputs"]
    assert receipt["terminal_caps"]["placement_counts"] == {
        "nitrogen_hydrogen": 1,
        "carbonyl_oxygen": 1,
    }
    assert receipt["terminal_caps"]["n_structures"] == 1


@pytest.mark.parametrize(
    "sequence,method", [("PG", "nitrogen_ring_carbon"), ("AG", "extended_phi")]
)
def test_ace_with_ring_or_without_hydrogen(sequence, method):
    peptide = msm.build.build_peptide(sequence)
    peptide.molecular_mechanics = None
    peptide = msm.remove(peptide, selection='atom_type=="H"')
    result = msm.build.add_missing_terminal_cappings(
        peptide, N_terminal="ACE", C_terminal="NME", return_report=True
    )
    ace, first, last, nme = positions(result["molecular_system"])
    assert (
        result["report"]["steps"][-1]["coordinate_evidence"][0]["placement"] == method
    )
    if sequence == "PG":
        check_plane(ace, first, "CH3", "CA", "CD")
    else:
        restored = msm.build.add_missing_hydrogens(
            result["molecular_system"], engine="MolSysMT"
        )
        ace, first, _, _ = positions(restored)
        check_plane(ace, first, "CH3", "CA", "H")
    check_plane(last, nme, "CA", "C", "H")


@pytest.mark.parametrize(
    "arguments,reason",
    [
        ({"N_terminal": "ACE"}, "Multiple N substituents"),
        ({"C_terminal": "NME"}, "OXT"),
    ],
)
def test_existing_free_end_atoms_are_neither_deleted_nor_overbonded(
    hp35_pdb_molsys, arguments, reason
):
    before = xyz(hp35_pdb_molsys).copy()
    with pytest.raises(StructuralInconsistencyError, match=reason):
        msm.build.add_missing_terminal_cappings(hp35_pdb_molsys, **arguments)
    np.testing.assert_array_equal(xyz(hp35_pdb_molsys), before)


def test_degenerate_carbonyl_refuses_the_affected_structure():
    peptide = msm.build.build_peptide("AG")
    peptide.molecular_mechanics = None
    peptide = msm.append_structures(peptide, peptide, in_place=False)
    coords = xyz(peptide).copy()
    names = peptide.topology.atoms.atom_name.tolist()
    assert names[-2:] == ["C", "O"]
    coords[1, -1] = coords[1, -2]
    peptide.structures.coordinates = puw.quantity(coords, "nm")
    with pytest.raises(StructuralInconsistencyError, match="structure 1"):
        msm.build.add_missing_terminal_cappings(peptide, C_terminal="NME")
