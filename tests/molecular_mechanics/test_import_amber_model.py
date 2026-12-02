"""Check parameterized AMBER import through the public API."""

import numpy as np
import pytest

import molsysmt as msm


@pytest.fixture
def dry_amber(tmp_path):
    pytest.importorskip("openmm")
    parmed = pytest.importorskip("parmed")
    wet = msm.systems["pentalanine"]["pentalanine.prmtop"]
    parameters = parmed.load_file(str(wet))
    parameters.strip(
        [atom.residue.name in {"WAT", "HOH", "Na+", "Cl-"} for atom in parameters.atoms]
    )
    parameters.box = None
    path = tmp_path / "dry.prmtop"
    parameters.save(str(path))
    carrier = msm.convert(path)
    n_atoms = msm.get(carrier, n_atoms=True)
    carrier.structures.coordinates = msm.pyunitwizard.quantity(
        np.zeros((3, n_atoms, 3)), "nm"
    )
    indices = np.arange(n_atoms)
    atom_map = dict(
        schema="molsysmt.atom_map@1",
        n_source_atoms=n_atoms,
        n_output_atoms=n_atoms,
        output_to_source_atom_indices=indices.copy(),
        source_to_output_atom_indices=indices.copy(),
    )
    return path, carrier, atom_map, parameters


def test_received_parameters_and_file_backed_structure_order(dry_amber, tmp_path):
    from hashlib import sha256

    import openmm
    from openmm import unit

    path, carrier, atom_map, source = dry_amber
    file = tmp_path / "carrier.h5msm"
    msm.h5msm.write(carrier, file)
    result = msm.molecular_mechanics.import_amber_model(
        file, path, atom_map, structure_indices=[2, 0, 2]
    )
    model, report = result["system"], result["report"]
    effective = report["effective"]
    assert report["structure_indices"] == [2, 0, 2]
    assert report["chemical_state_index"] == 0
    assert report["topology_sha256"] == sha256(path.read_bytes()).hexdigest()
    assert model.getNumParticles() == len(source.atoms) == effective["n_particles"]
    assert model.getNumConstraints() == 0
    assert not model.usesPeriodicBoundaryConditions()
    assert any(
        isinstance(force, openmm.CustomNonbondedForce) for force in model.getForces()
    )
    assert (
        len({force.getForceGroup() for force in model.getForces()})
        == model.getNumForces()
    )
    gb = model.getForce(report["gbsa_group"])
    assert isinstance(gb, openmm.GBSAOBCForce)
    assert gb.getNonbondedMethod() == gb.NoCutoff
    assert (gb.getSoluteDielectric(), gb.getSolventDielectric()) == (1.0, 78.5)
    coeff = gb.getSurfaceAreaEnergy().value_in_unit(
        unit.kilojoule_per_mole / unit.nanometer**2
    )
    assert coeff == pytest.approx(2.25936, abs=1e-10)
    np.testing.assert_allclose(
        effective["gb_charge_e"], source.parm_data["CHARGE"], atol=1e-8, rtol=0
    )
    np.testing.assert_allclose(
        effective["gb_radius_nm"],
        np.asarray(source.parm_data["RADII"]) / 10,
        atol=1e-15,
        rtol=0,
    )
    np.testing.assert_array_equal(effective["gb_screen"], source.parm_data["SCREEN"])
    for direction in ("output_to_source_atom_indices", "source_to_output_atom_indices"):
        np.testing.assert_array_equal(
            result["atom_map"][direction], atom_map[direction]
        )
        assert not np.shares_memory(result["atom_map"][direction], atom_map[direction])


def test_inconsistent_mapped_particle_labels_are_rejected(dry_amber):
    path, carrier, atom_map, _ = dry_amber
    for direction in ("output_to_source_atom_indices", "source_to_output_atom_indices"):
        indices = atom_map[direction]
        indices[[0, 1]] = indices[[1, 0]]
    with pytest.raises(
        msm.StructuralInconsistencyError, match="particle names or elements"
    ):
        msm.molecular_mechanics.import_amber_model(carrier, path, atom_map)


def test_import_uses_the_assigned_state_graph(dry_amber):
    path, carrier, atom_map, parameters = dry_amber
    assigned = carrier.chemical_states.append_state()
    carrier.chemical_states.add_bonds(
        [[bond.atom1.idx, bond.atom2.idx] for bond in parameters.bonds][1:],
        chemical_state=assigned,
    )
    msm.set(carrier, structure_chemical_state_index=[0, 1, None])
    with pytest.raises(msm.StructuralInconsistencyError, match="one chemical state"):
        msm.molecular_mechanics.import_amber_model(carrier, path, atom_map)
    with pytest.raises(
        msm.StructuralInconsistencyError, match="assigned carrier graph"
    ):
        msm.molecular_mechanics.import_amber_model(
            carrier, path, atom_map, structure_indices=[1]
        )
