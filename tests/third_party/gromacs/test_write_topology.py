"""Check the direct GROMACS writer without an external parameter provider."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import StructuralInconsistencyError
from molsysmt.third_party.gromacs._write_topology import write_topology


@pytest.fixture
def native_assignment():
    peptide = msm.build.build_peptide("AceAlaNme")
    n_atoms = peptide.topology.n_atoms
    # Alternate atoms of different groups so an identity map would be wrong.
    peptide = msm.permute_atoms(
        peptide, np.r_[np.arange(1, n_atoms, 2), np.arange(0, n_atoms, 2)]
    )
    bonds = peptide.chemical_states.get_bonds()
    pairs = bonds[["atom1_index", "atom2_index"]].to_numpy(dtype=np.int64)
    table = {
        "atom_to_particle": np.arange(n_atoms),
        "mass": puw.quantity(np.full(n_atoms, 12.011), "Da"),
        "charge": puw.quantity(np.zeros(n_atoms), "elementary_charge"),
        "sigma": puw.quantity(np.full(n_atoms, 0.3), "nm"),
        "epsilon": puw.quantity(np.full(n_atoms, 0.25), "kJ/mol"),
        "combining_rule": "lorentz-berthelot",
        "exceptions": {
            "particle_pairs": [[0, n_atoms - 1], [1, n_atoms - 1]],
            "charge_product": puw.quantity([0.0, -0.07], "elementary_charge**2"),
            "sigma": puw.quantity([1.0, 0.25], "nm"),
            "epsilon": puw.quantity([0.0, 0.12], "kJ/mol"),
        },
        "harmonic_bonds": {
            "particle_indices": pairs,
            "pbc": False,
            "length": puw.quantity(np.full(len(pairs), 0.14), "nm"),
            "force_constant": puw.quantity(
                np.full(len(pairs), 150000.0), "kJ/mol/nm**2"
            ),
        },
        "harmonic_angles": {},
        "periodic_torsions": {},
        "distance_constraints": {},
        "virtual_sites": [],
    }
    return peptide, table


def test_direct_topology_retains_explicit_exclusions_and_pair_parameters(
    native_assignment, tmp_path
):
    source, table = native_assignment
    target = tmp_path / "native.top"
    report = write_topology(source, target, table)
    atom_map = report["atom_map"]
    source_to_output = atom_map["source_to_output_atom_indices"]
    output_to_source = atom_map["output_to_source_atom_indices"]
    assert np.any(source_to_output != np.arange(len(source_to_output)))
    np.testing.assert_array_equal(
        source_to_output[output_to_source], np.arange(len(source_to_output))
    )
    sections = dict(
        section.split(" ]\n", 1) for section in target.read_text().split("[ ")[1:]
    )
    assert sections["moleculetype"].strip() == "MSM 0"
    expected = (
        source_to_output[
            np.array([[0, len(source_to_output) - 1], [1, len(source_to_output) - 1]])
        ]
        + 1
    )
    np.testing.assert_array_equal(
        np.fromstring(sections["exclusions"], sep=" ", dtype=int).reshape(-1, 2),
        expected,
    )
    pair = np.fromstring(sections["pairs"], sep=" ")
    np.testing.assert_array_equal(pair[:2], expected[1])
    np.testing.assert_array_equal(pair[2:], [2.0, 1.0, 1.0, -0.07, 0.25, 0.12])
    assert report["n_zero_exceptions"] == report["n_active_pair_terms"] == 1


def test_missing_potential_inventory_does_not_change_destination(
    native_assignment, tmp_path
):
    source, table = native_assignment
    table.pop("periodic_torsions")
    target = tmp_path / "native.top"
    target.write_bytes(b"previous content\n")
    with pytest.raises(
        StructuralInconsistencyError, match="Declare every bonded"
    ) as exc:
        write_topology(source, target, table)
    assert exc.value.extra["gromacs_export"]["reason"] == "missing_inventory"
    assert target.read_bytes() == b"previous content\n"
