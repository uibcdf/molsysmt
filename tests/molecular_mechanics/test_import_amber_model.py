"""Check parameterized AMBER import through the public API."""

import numpy as np
import pytest

import molsysmt as msm


def test_v1_map_digest_uses_source_size_and_ordered_integer_indices():
    from molsysmt.molecular_mechanics._amber_parameter_identity import map_sha256

    mapping = dict(n_source_atoms=5, output_to_source_atom_indices=np.array([3, 0, 2]))
    expected = "105aa25aa040ede286aec31c687f543a139622bed8694016d476f8bd49c106a6"
    assert map_sha256(mapping) == expected
    assert map_sha256(dict(mapping, n_source_atoms=6)) != expected
    mapping["output_to_source_atom_indices"] = np.array([0, 3, 2])
    assert map_sha256(mapping) != expected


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
    import json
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
    payload = [len(source.atoms), list(range(len(source.atoms)))]
    assert report["atom_map_sha256"] == sha256(json.dumps(payload).encode()).hexdigest()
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


@pytest.mark.parametrize(
    "family", ["charge", "gb", "bond", "cross_lj", "exclusion", "scaled_14", "improper"]
)
def test_parameter_inheritance_reports_changed_terms(dry_amber, tmp_path, family):
    from itertools import combinations

    import openmm
    from parmed.amber import AmberFormat
    from parmed.constants import PrmtopPointers

    path, carrier, atom_map, _ = dry_amber
    receive = msm.molecular_mechanics.import_amber_model
    compare = msm.molecular_mechanics.compare_amber_parameter_inheritance
    reference = receive(carrier, path, atom_map)
    unchanged = compare(reference, receive(carrier, path, atom_map))
    assert unchanged["inherited"]
    assert unchanged["checked"]["n_accessible_lj_pairs"] > 1
    raw = AmberFormat(str(path))
    data = raw.parm_data
    if family == "charge":
        data["CHARGE"][0] += 0.02
        expected = "particle_parameters"
    elif family == "gb":
        data["RADII"][0] += 0.02
        data["SCREEN"][0] += 0.01
        expected = "particle_parameters"
    elif family == "bond":
        data["BOND_EQUIL_VALUE"][0] += 0.02
        expected = "bond"
    elif family in {"cross_lj", "exclusion"}:
        nb = next(
            f
            for f in reference["system"].getForces()
            if isinstance(f, openmm.NonbondedForce)
        )
        excluded = {
            frozenset(nb.getExceptionParameters(i)[:2])
            for i in range(nb.getNumExceptions())
        }
        types = data["ATOM_TYPE_INDEX"]
        first, second = next(
            (i, j)
            for i, j in combinations(range(len(types)), 2)
            if types[i] != types[j] and {i, j} not in excluded
        )
        if family == "cross_lj":
            n_types = data["POINTERS"][PrmtopPointers.NTYPES]
            offset = (types[first] - 1) * n_types + types[second] - 1
            parameter = data["NONBONDED_PARM_INDEX"][offset] - 1
            data["LENNARD_JONES_ACOEF"][parameter] *= 1.1
            expected = "lennard_jones_12_6"
        else:
            excluded_counts = data["NUMBER_EXCLUDED_ATOMS"]
            position = sum(excluded_counts[: first + 1])
            data["EXCLUDED_ATOMS_LIST"].insert(position, second + 1)
            excluded_counts[first] += 1
            data["POINTERS"][PrmtopPointers.NEXT] += 1
            expected = "exclusion"
    elif family == "scaled_14":
        size = len(data["DIHEDRAL_FORCE_CONSTANT"])
        if "SCEE_SCALE_FACTOR" not in data:
            raw.add_flag("SCEE_SCALE_FACTOR", "5E16.8", data=[1.2] * size)
        data["SCEE_SCALE_FACTOR"][:] = [1.7] * size
        expected = "scaled_14"
    else:
        terms = data["DIHEDRALS_INC_HYDROGEN"] + data["DIHEDRALS_WITHOUT_HYDROGEN"]
        index = next(
            i
            for i in range(0, len(terms), 5)
            if terms[i + 2] < 0 and terms[i + 3] < 0 and terms[i] and terms[i + 1]
        )
        terms[index], terms[index + 1] = terms[index + 1], terms[index]
        split = len(data["DIHEDRALS_INC_HYDROGEN"])
        data["DIHEDRALS_INC_HYDROGEN"] = terms[:split]
        data["DIHEDRALS_WITHOUT_HYDROGEN"] = terms[split:]
        expected = "improper"
    changed = tmp_path / "changed.prmtop"
    raw.write_parm(str(changed))
    verdict = compare(reference, receive(carrier, changed, atom_map))
    differences = [d for d in verdict["differences"] if d["kind"] == expected]
    assert not verdict["inherited"] and differences
    if family == "improper":
        assert len(verdict["differences"]) == 1
        detail = differences[0]
        assert (
            detail["reference"][0]["atom_indices"]
            != detail["partner"][0]["atom_indices"]
        )
        assert (
            detail["reference"][0]["parameters"] == detail["partner"][0]["parameters"]
        )


def test_changed_imported_system_is_rejected(dry_amber):
    from openmm import unit

    path, carrier, atom_map, _ = dry_amber
    receive = msm.molecular_mechanics.import_amber_model
    reference, partner = (receive(carrier, path, atom_map) for _ in range(2))
    partner["system"].setParticleMass(0, 100 * unit.dalton)
    with pytest.raises(msm.StructuralInconsistencyError, match="changed since import"):
        msm.molecular_mechanics.compare_amber_parameter_inheritance(reference, partner)


def test_parameter_inheritance_refuses_covalent_projection(dry_amber, tmp_path):
    path, carrier, atom_map, parameters = dry_amber
    receive = msm.molecular_mechanics.import_amber_model
    reference = receive(carrier, path, atom_map)
    removed = [atom.residue.idx != 0 for atom in parameters.atoms]
    keep = np.flatnonzero(np.logical_not(removed))
    parameters.strip(removed)
    subset_file = tmp_path / "subset.prmtop"
    parameters.save(str(subset_file))
    inverse = np.full(atom_map["n_source_atoms"], -1, dtype=int)
    inverse[keep] = np.arange(len(keep))
    subset_map = dict(
        atom_map,
        n_output_atoms=len(keep),
        source_to_output_atom_indices=inverse,
        output_to_source_atom_indices=keep,
    )
    partner = receive(carrier, subset_file, subset_map)
    with pytest.raises(msm.StructuralInconsistencyError, match="cuts a covalent"):
        msm.molecular_mechanics.compare_amber_parameter_inheritance(reference, partner)
