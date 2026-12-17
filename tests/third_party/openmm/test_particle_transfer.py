"""Check the full transferred potential against direct AMBER14 construction."""

import re
from copy import deepcopy
from hashlib import sha256
from itertools import combinations

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError

mm = pytest.importorskip("openmm")
app = pytest.importorskip("openmm.app")
bridge = msm.third_party.openmm
read = bridge.get_particle_parameters
build = bridge.build_system_from_particle_parameters
value = puw.get_value
energy = mm.unit.kilojoule_per_mole
nm = mm.unit.nanometer


@pytest.fixture(scope="module")
def prepared():
    peptide = msm.build.build_peptide("AceAlaNme")
    order = [
        *msm.select(peptide, 'atom_type != "H"'),
        *msm.select(peptide, 'atom_type == "H"'),
    ]
    source = msm.permute_atoms(peptide, order)
    model = bridge.build_parameterized_system(
        source, {1: "ALA"}, constraints="none", remove_cm_motion=False
    )
    return source, model


def _force_xml(system):
    forces = system.getForces()
    assert len(forces) == 4
    return {type(f): mm.XmlSerializer.serialize(f) for f in forces}


def _poses(source):
    xyz = [value(msm.get(source, coordinates=True), to_unit="nm")[0]]
    # ACE C - ALA N, CA, C - NME N on the heavy-atoms-first input axis.
    quartets = [[1, 3, 4, 6], [3, 4, 6, 8]]
    assert source.topology.atoms.atom_name.iloc[[1, 3, 4, 6, 8]].tolist() == [
        "C",
        "N",
        "CA",
        "C",
        "N",
    ]
    for target in ((-67, -41), (-110, 130)):
        moved = msm.structure.set_dihedral_angles(
            source,
            dihedral_quartets=quartets,
            angles=puw.quantity(target, "degree"),
            pbc=False,
        )
        actual = msm.structure.get_dihedral_angles(
            moved, dihedral_quartets=quartets, pbc=False
        )
        np.testing.assert_allclose(
            value(actual, to_unit="degree").ravel(), target, atol=1e-5, rtol=0
        )
        xyz.append(value(msm.get(moved, coordinates=True), to_unit="nm")[0])
    return np.array(xyz)


def _measure(system, coordinates, *, finite_difference=False):
    context = mm.Context(
        system, mm.VerletIntegrator(0.001), mm.Platform.getPlatformByName("Reference")
    )
    energies, forces, gradients = [], [], []
    for xyz in coordinates:
        context.setPositions(xyz)
        state = context.getState(getEnergy=True, getForces=True)
        energies.append(state.getPotentialEnergy().value_in_unit(energy))
        forces.append(state.getForces(asNumpy=True).value_in_unit(energy / nm))
        if finite_difference:
            # Central differences of the independently constructed reference,
            # with a 1e-6 nm displacement on every Cartesian component.
            step = 1e-6
            gradient = np.empty_like(xyz)
            for index in np.ndindex(xyz.shape):
                pair = []
                for delta in (-step, step):
                    point = xyz.copy()
                    point[index] += delta
                    context.setPositions(point)
                    pair.append(
                        context.getState(getEnergy=True)
                        .getPotentialEnergy()
                        .value_in_unit(energy)
                    )
                gradient[index] = (pair[1] - pair[0]) / (2 * step)
            gradients.append(gradient)
    return np.array(energies), np.array(forces), np.array(gradients)


def _transport(source, table, tmp_path):
    stored = source.copy()
    msm.set(stored, particle_parameters=table)
    index = stored.save_mechanical_parameters()
    msm.set(stored, particle_parameters=None)
    path = tmp_path / "peptide.h5msm"
    msm.convert(stored, to_form=path)
    reopened = msm.h5msm.read(path)
    assert reopened.molecular_mechanics.n_particles is None
    saved = reopened.get_mechanical_parameters(index)
    check = msm.molecular_mechanics.check_particle_charge(
        saved,
        charge_convention="formal",
        expected_total_charge=0,
        charge_tolerance=1e-12,
    )
    assert check["status"] == "consistent"
    payload = msm.convert(
        saved, to_form="molsysmt.MolecularMechanicsDict", format_version="1.0"
    )
    return msm.get(payload, particle_parameters=True)


def test_complete_potential_in_atom_order_after_native_transport(prepared, tmp_path):
    source, model = prepared
    original = mm.XmlSerializer.serialize(model["system"])
    # Derive the correspondence from unique labels on this fixture, without
    # using the map of the model under test to prepare the reference poses.
    topology = model["topology"]
    ids = source.topology.atoms.atom_id.tolist()
    assert len(set(ids)) == len(ids) == 22
    inverse = np.array([ids.index(atom.id) for atom in topology.atoms()])
    forward = np.argsort(inverse)
    assert not np.array_equal(forward, inverse)
    reference = app.ForceField("amber14-all.xml").createSystem(
        topology, nonbondedMethod=app.NoCutoff, constraints=None, removeCMMotion=False
    )
    table = read(source, model)
    assert source.molecular_mechanics.n_particles is None
    assert source.molecular_mechanics.n_parameter_sets == 0
    with puw.context(standard_units=["angstrom", "coulomb"]):
        restored = _transport(source, table, tmp_path)
    np.testing.assert_array_equal(restored["atom_to_particle"], forward)
    np.testing.assert_array_equal(restored["particle_to_atom"], inverse)
    for family, count in (
        ("harmonic_bonds", 21),
        ("harmonic_angles", 36),
        ("periodic_torsions", 42),
    ):
        assert len(restored[family]["particle_indices"]) == count
    assert np.all(restored["periodic_torsions"]["kind"] == "unknown")
    assert len(restored["distance_constraints"]["distance"]) == 0
    assert restored["virtual_sites"] == []
    native = msm.native.MolecularMechanics(particle_parameters=restored)
    pairs = list(combinations(range(22), 2))
    query = msm.molecular_mechanics.get_non_bonded_pair_parameters
    observed = query(native, atom_pairs=pairs)
    direct = query(model, atom_pairs=pairs)
    assert len(observed["pairs"]) == 231
    assert len(observed["excluded_pairs"]) == 57
    assert len(observed["exception_pairs"]) == 41
    for key in ("pairs", "excluded_pairs", "exception_pairs"):
        assert observed[key] == direct[key]

    rebuilt = build(restored, non_bonded_method="no cutoff")
    assert rebuilt.getNumParticles() == 22 and rebuilt.getNumConstraints() == 0
    assert _force_xml(rebuilt) == _force_xml(reference)
    for i in range(22):
        assert rebuilt.getParticleMass(i) == reference.getParticleMass(i)
    poses = _poses(source)
    ref_energy, ref_force, gradient = _measure(
        reference, poses[:, inverse], finite_difference=True
    )
    actual_energy, actual_force, _ = _measure(
        rebuilt, poses[:, restored["particle_to_atom"]]
    )
    assert np.ptp(ref_energy) > 1.0
    assert np.isfinite(actual_force).all() and np.isfinite(actual_energy).all()
    atom_forces = actual_force[:, restored["atom_to_particle"]]
    np.testing.assert_allclose(actual_energy, ref_energy, atol=1e-10, rtol=0)
    np.testing.assert_allclose(atom_forces, ref_force[:, forward], atol=1e-9, rtol=0)
    np.testing.assert_allclose(atom_forces, -gradient[:, forward], atol=1e-5, rtol=0)
    assert mm.XmlSerializer.serialize(model["system"]) == original


def test_compilation_uses_edited_values_and_no_source_system(prepared):
    table = read(*prepared)
    before = build(table, non_bonded_method="no cutoff")
    positions = value(prepared[1]["coordinates"], to_unit="nm")
    table["periodic_torsions"]["amplitude"][0] += puw.quantity(1, "kJ/mol")
    after = build(table, non_bonded_method="no cutoff")
    e1, f1, _ = _measure(before, positions)
    e2, f2, _ = _measure(after, positions)
    assert abs(e1[0] - e2[0]) > 1e-5
    assert np.max(abs(f1 - f2)) > 1e-4


@pytest.mark.parametrize(
    "name",
    [
        "harmonic_bonds",
        "harmonic_angles",
        "periodic_torsions",
        "exceptions",
        "distance_constraints",
        "virtual_sites",
    ],
)
def test_missing_family_never_means_zero_terms(prepared, name):
    table = read(*prepared)
    del table[name]
    if name == "exceptions":
        del table["combining_rule"]
    with pytest.raises(StructuralInconsistencyError, match=name):
        build(table, non_bonded_method="no cutoff")


def test_explicitly_empty_inventories_are_executable(prepared):
    table = read(*prepared)
    for name in (
        "harmonic_bonds",
        "harmonic_angles",
        "periodic_torsions",
        "exceptions",
    ):
        table[name] = {}
    system = build(table, non_bonded_method="no cutoff")
    forces = {type(f): f for f in system.getForces()}
    assert forces[mm.NonbondedForce].getNumExceptions() == 0
    assert forces[mm.HarmonicBondForce].getNumBonds() == 0
    assert forces[mm.HarmonicAngleForce].getNumAngles() == 0
    assert forces[mm.PeriodicTorsionForce].getNumTorsions() == 0


@pytest.mark.parametrize(
    "change",
    ["cutoff", "mixing", "geometry", "pbc", "map", "units", "overflow", "extra"],
)
def test_refuse_out_of_scope_or_invalid_tables(prepared, change):
    table = read(*prepared)
    method = "no cutoff"
    if change == "cutoff":
        method = "PME"
    elif change == "mixing":
        table["combining_rule"] = "geometric"
    elif change == "geometry":
        table["distance_constraints"] = dict(
            particle_indices=[[0, 1]], distance=puw.quantity([0.1], "nm")
        )
    elif change == "pbc":
        table["periodic_torsions"]["pbc"][1] = True
    elif change == "map":
        table["particle_to_atom"] = np.arange(22)
    elif change == "units":
        table["harmonic_angles"]["angle"] = table["harmonic_bonds"]["length"]
    elif change == "extra":
        table.pop("particle_to_atom")
        table["atom_to_particle"] = table["atom_to_particle"][:-1]
    else:
        table["periodic_torsions"]["periodicity"][0] = 2**32
    with pytest.raises((ArgumentError, StructuralInconsistencyError)):
        build(table, non_bonded_method=method)


@pytest.mark.parametrize(
    "options,reason",
    [
        (dict(constraints="hbonds"), "particle_geometry"),
        (dict(remove_cm_motion=True), "unsupported_force"),
        (dict(implicit_solvent="OBC2"), "unsupported_force"),
        (
            dict(non_bonded_method="CutoffNonPeriodic", cutoff_distance="1 nm"),
            "nonbonded_settings",
        ),
    ],
)
def test_reject_real_unsupported_constructions(prepared, options, reason):
    source, _ = prepared
    controls = dict(constraints="none", remove_cm_motion=False)
    controls.update(options)
    model = bridge.build_parameterized_system(source, {}, **controls)
    with pytest.raises(StructuralInconsistencyError) as error:
        read(source, model)
    assert error.value.extra["transfer_reason"] == reason


def test_reject_changes_in_model_or_source(prepared):
    source, model = prepared
    altered = dict(model, system=mm.XmlSerializer.clone(model["system"]))
    altered["system"].setParticleMass(0, 17.0)
    with pytest.raises(StructuralInconsistencyError, match="changed_system"):
        read(source, altered)
    changed = source.copy()
    msm.set(changed, selection=[1], formal_charge=[1])
    with pytest.raises(StructuralInconsistencyError, match="changed_chemistry"):
        read(changed, model)
    copied = dict(model, report=deepcopy(model["report"]))
    copied["report"]["atom_map"]["source_to_output_atom_indices"] = np.arange(22)
    with pytest.raises(StructuralInconsistencyError):
        read(source, copied)


@pytest.mark.parametrize(
    "feature, reason",
    [
        ("group", "force_scope"),
        ("periodic", "force_scope"),
        ("duplicate", "multiple_forces"),
        ("custom", "unsupported_force"),
        ("virtual_site", "particle_geometry"),
        ("missing_particle", "incomplete_nonbonded"),
        ("charge_offset", "nonbonded_settings"),
        ("exception_offset", "nonbonded_settings"),
        ("no_direct", "nonbonded_settings"),
        ("switch", "nonbonded_settings"),
    ],
)
def test_inspect_live_forces_before_claiming_complete_coverage(feature, reason):
    from molsysmt.third_party.openmm._particle_transfer import read_table

    system = mm.System()
    force = mm.NonbondedForce()
    for mass in (1, 1, 0):
        system.addParticle(mass)
        if mass or feature != "missing_particle":
            force.addParticle(0.0, 0.2, 0.1)
    system.addForce(force)
    if feature == "group":
        force.setForceGroup(2)
    elif feature == "periodic":
        bonds = mm.HarmonicBondForce()
        bonds.setUsesPeriodicBoundaryConditions(True)
        system.addForce(bonds)
    elif feature == "duplicate":
        system.addForce(mm.HarmonicAngleForce())
        system.addForce(mm.HarmonicAngleForce())
    elif feature == "custom":
        system.addForce(mm.CustomExternalForce("x"))
    elif feature == "virtual_site":
        system.setVirtualSite(2, mm.TwoParticleAverageSite(0, 1, 0.5, 0.5))
    elif feature == "charge_offset":
        force.addGlobalParameter("lambda", 0.2)
        force.addParticleParameterOffset("lambda", 1, 1.0, 0.0, 0.0)
    elif feature == "exception_offset":
        force.addGlobalParameter("lambda", 0.2)
        exception = force.addException(0, 1, 0.0, 0.1, 0.2)
        force.addExceptionParameterOffset("lambda", exception, 1.0, 0.0, 0.0)
    elif feature == "no_direct":
        force.setIncludeDirectSpace(False)
    elif feature == "switch":
        force.setUseSwitchingFunction(True)
    with pytest.raises(StructuralInconsistencyError) as error:
        read_table(system, np.arange(3))
    assert error.value.extra["transfer_reason"] == reason


def test_invalid_public_inputs_and_detached_model(prepared):
    source, model = prepared
    with pytest.raises(ArgumentError):
        read(source, model["system"])
    with pytest.raises(ArgumentError):
        build(None, non_bonded_method="no cutoff")
    with pytest.raises(ArgumentError):
        build(source, non_bonded_method="no cutoff")
    with pytest.raises(ArgumentError):
        read(source, model, return_recorda="yes")
    table = read(source, model)
    table["atom_to_particle"][0] = 4
    assert bridge.verify_parameterized_system(source, model)["status"] == "verified"


def test_recorda_connects_the_two_systems_by_particle_content(
    prepared, tmp_path, monkeypatch
):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "journals"))
    source, model = prepared
    table, first = read(source, model, return_recorda=True)
    result, second = build(
        _transport(source, table, tmp_path),
        non_bonded_method="no cutoff",
        return_recorda=True,
    )
    digests = []
    for method, receipt, system in [
        ("read", first, model["system"]),
        ("build", second, result),
    ]:
        journal = recorda.inspect_operation(receipt.journal_path, receipt.operation_id)
        op = next(op for op in journal.operations if op["id"] == receipt.operation_id)
        facts = op["outputs"]["particle_transfer"]
        assert facts["method"] == method
        assert (
            facts["system_sha256"]
            == sha256(mm.XmlSerializer.serialize(system).encode()).hexdigest()
        )
        assert (
            facts["n_exceptions"] == 98
            and facts["torsion_kind_counts"]["unknown"] == 42
        )
        if method == "read":
            assert facts["verification"]["status"] == "verified"
        digests.append(facts["particle_parameters_sha256"])
    assert digests[0] == digests[1]


@pytest.mark.parametrize("capture", [True, False])
def test_failed_build_respects_recorda_policy(prepared, tmp_path, capture):
    recorda = pytest.importorskip("recorda")
    path = tmp_path / "failure.jsonl"
    table = read(*prepared)
    del table["harmonic_angles"]
    policy = recorda.CapturePolicy(profiles=["molecular_mechanics"], outputs=capture)
    with recorda.session("declined", path=path, capture_policy=policy):
        with pytest.raises(StructuralInconsistencyError) as error:
            build(table, non_bonded_method="no cutoff", return_recorda=True)
    oid = re.search(r"operation_id=([0-9a-f-]+)", str(error.value.__notes__))[1]
    journal = recorda.inspect_operation(path, oid)
    assert journal.status == "failed"
    (op,) = journal.operations
    assert op["outputs"] == (
        {"rejection": {"reason": "missing_families"}} if capture else {}
    )
