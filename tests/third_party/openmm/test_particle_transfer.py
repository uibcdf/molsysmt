"""Check particle and site transfer against independently evaluated OpenMM forces."""

import re
from copy import deepcopy
from hashlib import sha256
from itertools import combinations, product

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


@pytest.fixture(scope="module", params=["none", "hbonds"])
def transferable(prepared, request):
    source, unconstrained = prepared
    if request.param == "none":
        return source, unconstrained, None
    constrained = bridge.build_parameterized_system(
        source, {1: "ALA"}, constraints="hbonds", remove_cm_motion=False
    )
    return source, constrained, app.HBonds


def _constraints(system):
    result = []
    for i in range(system.getNumConstraints()):
        a, b, distance = system.getConstraintParameters(i)
        result.append((a, b, distance.value_in_unit(nm)))
    return result


def _project(system, xyz):
    context = mm.Context(
        system, mm.VerletIntegrator(0.001), mm.Platform.getPlatformByName("Reference")
    )
    context.setPositions(xyz)
    context.applyConstraints(1e-10)
    return context.getState(positions=True).getPositions(asNumpy=True).value_in_unit(nm)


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


def _measure(system, coordinates, *, finite_difference=False, parents=None):
    context = mm.Context(
        system, mm.VerletIntegrator(0.001), mm.Platform.getPlatformByName("Reference")
    )
    energies, forces, gradients = [], [], []

    def place(point):
        context.setPositions(point)
        if parents is not None:
            context.computeVirtualSites()

    for xyz in coordinates:
        place(xyz)
        state = context.getState(getEnergy=True, getForces=True)
        energies.append(state.getPotentialEnergy().value_in_unit(energy))
        forces.append(state.getForces(asNumpy=True).value_in_unit(energy / nm))
        if finite_difference:
            # Recompute dependent positions after each independent displacement.
            step = 1e-6
            indices = np.arange(len(xyz)) if parents is None else parents
            gradient = np.full_like(xyz, np.nan)
            for index in product(indices, range(3)):
                pair = []
                for delta in (-step, step):
                    point = xyz.copy()
                    point[index] += delta
                    place(point)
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
    path = tmp_path / "model.h5msm"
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


@pytest.fixture(
    scope="module",
    params=[
        ("AMBER14", "TIP4P-EW", "HOH", 4),
        ("CHARMM36", "TIP5P", "TIP5", 5),
    ],
)
def water_pair(request):
    ff, model, template, width = request.param
    box = msm.build.make_water_box(puw.quantity(np.eye(3), "nm"))
    water = msm.extract(box, selection=list(range(6)))
    water = msm.permute_atoms(water, [0, 3, 1, 4, 2, 5])
    expanded = msm.build.add_missing_virtual_sites(
        water, model, forcefield=ff, return_report=True
    )
    # Interleave the prepared groups again so both maps differ from particle order.
    order = np.arange(2 * width).reshape(2, width).T.ravel()
    stage = msm.permute_atoms(expanded["molecular_system"], order, return_report=True)
    source = stage["molecular_system"]
    built = bridge.build_parameterized_system(
        source,
        {0: template, 1: template},
        forcefield=ff,
        water_model=model,
        constraints="none",
        rigid_water=True,
        remove_cm_motion=False,
        atom_maps=[expanded["report"]["atom_map"], stage["report"]],
    )
    return source, built, width, water


def test_interacting_water_sites_after_native_transport(water_pair, tmp_path):
    source, model, width, _ = water_pair
    reference = model["system"]
    table = _transport(source, read(source, model), tmp_path)
    rebuilt = build(table, non_bonded_method="no cutoff")
    assert source.molecular_mechanics.n_particles is None
    assert msm.get(source, n_bonds=True) == 4
    assert _constraints(rebuilt) == _constraints(reference)
    assert msm.molecular_mechanics.get_degrees_of_freedom(rebuilt) == 12
    axis = np.arange(2 * width).reshape(2, width)
    np.testing.assert_array_equal(table["atom_to_particle"], axis.T.ravel())
    parents, sites = axis[:, :3].ravel(), axis[:, 3:].ravel()
    (group,) = table["virtual_sites"]
    np.testing.assert_array_equal(group["site_indices"], sites)
    np.testing.assert_array_equal(
        group["parent_indices"], np.repeat(axis[:, :3], width - 3, axis=0)
    )
    assert len(table["exceptions"]["particle_pairs"]) == width * (width - 1)
    charge = value(table["charge"], to_unit="elementary_charge")
    np.testing.assert_array_equal(charge[sites], -1.04844 if width == 4 else -0.241)
    if width == 4:
        assert group["kind"] == "weighted_average"
        np.testing.assert_array_equal(
            group["weights"], [[0.786646558, 0.106676721, 0.106676721]] * 2
        )
    else:
        assert group["kind"] == "local_coordinates"
        np.testing.assert_array_equal(group["origin_weights"], [[1, 0, 0]] * 4)
        np.testing.assert_array_equal(group["x_weights"], [[-1, 0.5, 0.5]] * 4)
        np.testing.assert_array_equal(group["y_weights"], [[0, -1, 1]] * 4)
        local = value(group["local_position"], to_unit="nm")
        np.testing.assert_allclose(
            local,
            [
                [-0.04041512765608711, 0, sign * 0.057154330164408206]
                for sign in (1, -1, 1, -1)
            ],
            rtol=0,
            atol=1e-15,
        )
        oxygen = axis[:, 0]
        np.testing.assert_array_equal(value(table["sigma"], to_unit="nm")[sites], 1)
        np.testing.assert_array_equal(
            value(table["epsilon"], to_unit="kJ/mol")[sites], 0
        )
        np.testing.assert_allclose(
            value(table["sigma"], to_unit="nm")[oxygen],
            0.3119570951440212,
            rtol=0,
            atol=1e-15,
        )
        np.testing.assert_allclose(
            value(table["epsilon"], to_unit="kJ/mol")[oxygen],
            0.66944,
            rtol=0,
            atol=1e-15,
        )

    xyz = value(model["coordinates"], to_unit="nm")[0].copy()
    xyz[sites] = 0
    expected = _project(reference, xyz)
    observed = _project(rebuilt, xyz)
    np.testing.assert_allclose(observed, expected, rtol=0, atol=1e-12)
    # Move the second water closer without deforming either triangle.
    poses = np.stack([expected, expected])
    poses[1, width:] += [0.12, 0.05, -0.14]
    poses[:, sites] = 0
    e, f, grad = _measure(reference, poses, finite_difference=True, parents=parents)
    energy_out, forces_out, _ = _measure(rebuilt, poses, parents=parents)
    assert abs(e[1] - e[0]) > 0.1
    assert np.all(np.linalg.norm(f[:, sites], axis=-1) > 0.1)
    np.testing.assert_allclose(energy_out, e, atol=1e-10, rtol=0)
    np.testing.assert_allclose(forces_out, f, atol=1e-9, rtol=0)
    np.testing.assert_allclose(
        forces_out[:, parents], -grad[:, parents], atol=1e-5, rtol=0
    )
    np.testing.assert_allclose(forces_out[:, parents].sum(axis=1), 0, atol=1e-9, rtol=0)


def test_original_water_axis_after_native_transport(water_pair, tmp_path):
    source, model, width, water = water_pair
    reference = water.copy()
    # The preparation pose stays fixed. The original atoms can move independently.
    xyz = value(reference.structures.coordinates, to_unit="nm").copy()
    xyz[:, 1::2] += [0.12, 0.05, -0.14]
    msm.set(reference, coordinates=puw.quantity(xyz, "nm"))
    table = read(source, model, reference_molecular_system=reference)
    assert reference.get_n_atoms() == 6
    assert msm.get(reference, n_bonds=True) == 4
    assert reference.molecular_mechanics.n_particles is None
    recovered = _transport(reference, table, tmp_path)
    rebuilt = build(recovered, non_bonded_method="no cutoff")
    assert _constraints(rebuilt) == _constraints(model["system"])
    assert rebuilt.getNumParticles() == 2 * width
    axis = np.arange(2 * width).reshape(2, width)
    parents = axis[:, :3].T.ravel()
    inverse = np.full(2 * width, -1)
    inverse[parents] = np.arange(6)
    forward = recovered["atom_to_particle"]
    np.testing.assert_array_equal(forward, parents)
    np.testing.assert_array_equal(recovered["particle_to_atom"], inverse)
    charge = value(recovered["charge"], to_unit="elementary_charge")
    np.testing.assert_allclose(charge.sum(), 0, atol=1e-12, rtol=0)
    np.testing.assert_allclose(
        charge[forward].sum(), 2.09688 if width == 4 else 0.964, atol=1e-12, rtol=0
    )

    poses = np.concatenate([value(water.structures.coordinates, to_unit="nm"), xyz])
    particles = np.zeros((2, 2 * width, 3))
    particles[:, parents] = poses
    e, f, grad = _measure(
        model["system"], particles, parents=parents, finite_difference=True
    )
    assert abs(e[1] - e[0]) > 0.1
    context = msm.convert(rebuilt, to_form="openmm.Context", platform="Reference")
    for i, pose in enumerate(poses):
        msm.set(context, selection=forward, coordinates=puw.quantity(pose[None], "nm"))
        context.computeVirtualSites()
        state = context.getState(positions=True, energy=True)
        positions = state.getPositions(asNumpy=True).value_in_unit(nm)
        np.testing.assert_allclose(positions[forward], pose, rtol=0, atol=1e-12)
        np.testing.assert_allclose(
            state.getPotentialEnergy().value_in_unit(energy), e[i], rtol=0, atol=1e-10
        )
        forces = msm.molecular_mechanics.get_forces(context, selection=forward)
        observed = value(forces, to_unit="kJ/mol/nm")
        np.testing.assert_allclose(observed, f[i, parents], rtol=0, atol=1e-9)
        np.testing.assert_allclose(observed, -grad[i, parents], rtol=0, atol=1e-5)
        np.testing.assert_allclose(observed.sum(axis=0), 0, rtol=0, atol=1e-9)

    msm.set(reference, particle_parameters=recovered)
    index = reference.save_mechanical_parameters()
    msm.set(reference, formal_charge=[0, 0, 0, 0, 0, 1])
    stale, report = reference.get_mechanical_parameters(index, return_report=True)
    assert stale is None and report["reason"] == "changed_formal_charge"


def test_reference_requires_retained_chemistry_and_trusted_map(water_pair):
    source, model, _, water = water_pair
    report = model["report"]
    mapping = deepcopy(report["source_atom_map"])
    mapping["source_to_output_atom_indices"][:2] = mapping[
        "source_to_output_atom_indices"
    ][1::-1]
    for change in (
        dict(source_atom_map=None),
        dict(source_atom_map=mapping),
        dict(
            source_atom_map=dict(
                report["source_atom_map"], generated_output_atom_indices=[]
            )
        ),
        dict(source_atom_map_sha256="0" * 64),
    ):
        changed = dict(model, report={**report, **change})
        assert (
            bridge.verify_parameterized_system(source, changed)["status"] == "verified"
        )
        with pytest.raises(StructuralInconsistencyError) as error:
            read(source, changed, reference_molecular_system=water)
        assert error.value.extra["transfer_reason"] == "source_atom_map"

    charged = water.copy()
    msm.set(charged, formal_charge=[1, -1, 0, 0, 0, 0])
    renamed = water.copy()
    renamed.topology.atoms.loc[0, "atom_id"] = "other"
    multiple = water.copy()
    multiple.chemical_states.append_state()
    disconnected = water.copy()
    disconnected.chemical_states.remove_bonds([0])
    for reference in (charged, renamed, multiple, disconnected, source):
        with pytest.raises(StructuralInconsistencyError) as error:
            read(source, model, reference_molecular_system=reference)
        assert error.value.extra["transfer_reason"] == "reference_chemistry"


@pytest.mark.parametrize(
    "replacement, reason", [(6, "extra_particles"), (-1, "source_atom_map")]
)
def test_reject_replaced_or_missing_hydrogen(water_pair, replacement, reason):
    source, model, width, water = water_pair
    report = model["report"]
    # A valid partial map can still replace a hydrogen with a site or omit it.
    forward = np.array([0, 1, 2, 3, replacement, 5])
    inverse = np.full(2 * width, -1)
    retained = np.flatnonzero(forward >= 0)
    inverse[forward[retained]] = retained
    mapping = dict(
        schema="molsysmt.atom_map@1",
        n_source_atoms=6,
        n_output_atoms=2 * width,
        source_to_output_atom_indices=forward,
        output_to_source_atom_indices=inverse,
    )
    altered = bridge.build_parameterized_system(
        source,
        report["group_templates"],
        forcefield=report["forcefield"],
        water_model=report["water_model"],
        constraints="none",
        rigid_water=True,
        remove_cm_motion=False,
        atom_maps=[mapping],
    )
    with pytest.raises(StructuralInconsistencyError) as error:
        read(source, altered, reference_molecular_system=water)
    assert error.value.extra["transfer_reason"] == reason


def test_an_unmapped_fixed_particle_requires_a_site_rule(water_pair):
    source, model, _, water = water_pair
    table = read(source, model, reference_molecular_system=water)
    table["virtual_sites"] = []
    with pytest.raises(StructuralInconsistencyError) as error:
        build(table, non_bonded_method="no cutoff")
    assert error.value.extra["transfer_reason"] == "extra_particles"


def test_mixed_site_rules_preserve_parent_order_units_and_dependencies():
    from molsysmt.third_party.openmm._particle_transfer import read_table

    original = mm.System()
    nb = mm.NonbondedForce()
    for mass in (16, 1, 1, 0, 0, 0, 0):
        original.addParticle(mass)
        nb.addParticle(0, 1, 0)
    original.addForce(nb)
    original.setVirtualSite(3, mm.TwoParticleAverageSite(5, 1, 0.25, 0.75))
    original.setVirtualSite(4, mm.ThreeParticleAverageSite(0, 1, 2, 0.8, 0.1, 0.1))
    original.setVirtualSite(5, mm.OutOfPlaneSite(0, 2, 1, 0.2, -0.1, -6.5))
    original.setVirtualSite(
        6,
        mm.LocalCoordinatesSite(
            [1, 2], [1.0, 0.0], [-1.0, 1.0], [0.0, 0.0], [0.02, 0.0, 0.0]
        ),
    )
    table, _ = read_table(original, np.arange(7))
    two, three, plane, local = table["virtual_sites"]
    assert two["parent_indices"] == [[5, 1]]
    assert three["parent_indices"] == [[0, 1, 2]]
    assert plane["parent_indices"] == [[0, 2, 1]]
    np.testing.assert_array_equal(value(plane["cross_weight"], to_unit="1/nm"), [-6.5])
    plane["cross_weight"] = puw.convert(plane["cross_weight"], to_unit="1/angstrom")
    local["local_position"] = puw.convert(local["local_position"], to_unit="angstrom")
    system = build(table, non_bonded_method="no cutoff")
    xyz = np.zeros((7, 3))
    xyz[1, 0] = xyz[2, 1] = 0.1
    pos = _project(system, xyz)
    np.testing.assert_allclose(pos, _project(original, xyz), atol=1e-14, rtol=0)
    np.testing.assert_allclose(pos[5], [-0.01, 0.02, 0.065], atol=1e-14, rtol=0)
    np.testing.assert_allclose(
        pos[3], 0.25 * pos[5] + 0.75 * pos[1], atol=1e-14, rtol=0
    )


def test_recorda_tracks_sites_and_lj_source(water_pair, monkeypatch, tmp_path):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    source, model, width, water = water_pair
    table, first = read(
        source, model, reference_molecular_system=water, return_recorda=True
    )
    _, second = build(
        _transport(water, table, tmp_path),
        non_bonded_method="no cutoff",
        return_recorda=True,
    )

    def facts(view):
        journal = recorda.inspect_operation(view.journal_path, view.operation_id)
        op = next(op for op in journal.operations if op["id"] == view.operation_id)
        return op["outputs"]["particle_transfer"]

    received, emitted = facts(first), facts(second)
    assert (
        received["particle_parameters_sha256"] == emitted["particle_parameters_sha256"]
    )
    assert (
        received["source_atom_map_sha256"] == model["report"]["source_atom_map_sha256"]
    )
    assert received["n_reference_atoms"] == 6
    assert received["reference_chemical_state_index"] == 0
    from molsysmt._private.mechanical_identity import chemistry_sha256

    assert received["reference_chemistry_sha256"] == chemistry_sha256(
        water, 0, include_atom_parameters=False
    )
    for item in (received, emitted):
        assert item["n_extra_particles"] == 2 * (width - 3)
        assert item["n_virtual_sites"] == 2 * (width - 3)
        assert item["virtual_site_kind_counts"] == (
            {"weighted_average": 2} if width == 4 else {"local_coordinates": 4}
        )
    if width == 5:
        assert received["tabulated_lj"] == dict(
            n_types=2, n_inactive_types=1, inactive_sigma="nonbonded_force"
        )
        assert received["empty_torsion_forces"] == {
            "CustomTorsionForce": 1,
            "CMAPTorsionForce": 1,
        }
    else:
        assert "tabulated_lj" not in received
    assert "tabulated_lj" not in emitted


def test_complete_potential_in_atom_order_after_native_transport(
    transferable, tmp_path
):
    source, model, policy = transferable
    n_constraints = 0 if policy is None else 12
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
        topology, nonbondedMethod=app.NoCutoff, constraints=policy, removeCMMotion=False
    )
    table = read(source, model)
    assert source.molecular_mechanics.n_particles is None
    assert source.molecular_mechanics.n_parameter_sets == 0
    with puw.context(standard_units=["angstrom", "coulomb"]):
        restored = _transport(source, table, tmp_path)
    np.testing.assert_array_equal(restored["atom_to_particle"], forward)
    np.testing.assert_array_equal(restored["particle_to_atom"], inverse)
    for family, count in (
        ("harmonic_bonds", 21 - n_constraints),
        ("harmonic_angles", 36),
        ("periodic_torsions", 42),
    ):
        assert len(restored[family]["particle_indices"]) == count
    assert np.all(restored["periodic_torsions"]["kind"] == "unknown")
    targets = restored["distance_constraints"]
    assert len(targets["distance"]) == n_constraints
    reference_rows = _constraints(reference)
    np.testing.assert_array_equal(
        targets["particle_indices"],
        np.array([row[:2] for row in reference_rows]).reshape(-1, 2),
    )
    np.testing.assert_array_equal(
        value(targets["distance"], to_unit="nm"), [row[2] for row in reference_rows]
    )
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
    assert (
        rebuilt.getNumParticles() == 22 and rebuilt.getNumConstraints() == n_constraints
    )
    assert _constraints(rebuilt) == reference_rows
    for system in (reference, rebuilt):
        assert (
            msm.molecular_mechanics.get_degrees_of_freedom(system) == 66 - n_constraints
        )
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


def test_hbonds_moves_only_hydrogen_stretches_and_keeps_their_targets(prepared):
    source, model = prepared
    constrained = bridge.build_parameterized_system(
        source, {}, constraints="hbonds", remove_cm_motion=False
    )
    table = read(source, constrained)
    rebuilt = build(table, non_bonded_method="no cutoff")
    hydrogen = {
        a.index for a in model["topology"].atoms() if a.element == app.element.hydrogen
    }

    def stretches(system):
        force = next(
            f for f in system.getForces() if isinstance(f, mm.HarmonicBondForce)
        )
        return [force.getBondParameters(i) for i in range(force.getNumBonds())]

    expected, retained = {}, []
    for row in stretches(model["system"]):
        a, b, length, _ = row
        if hydrogen.intersection((a, b)):
            expected[tuple(sorted((a, b)))] = length.value_in_unit(nm)
        else:
            retained.append(row)
    assert len(expected) == 12 and len(retained) == 9
    assert stretches(rebuilt) == retained
    assert {tuple(sorted((a, b))): d for a, b, d in _constraints(rebuilt)} == expected
    xyz = value(constrained["coordinates"], to_unit="nm")[0].copy()
    # The prepared conformation is already close to its targets. Perturb a stretch.
    first, second, original = _constraints(rebuilt)[0]
    xyz[second] += 0.05 * (xyz[second] - xyz[first])
    projected = _project(rebuilt, xyz)
    np.testing.assert_allclose(
        projected, _project(constrained["system"], xyz), atol=1e-12, rtol=0
    )
    assert np.max(abs(projected - xyz)) > 1e-4
    for (a, b), distance in expected.items():
        assert abs(np.linalg.norm(projected[a] - projected[b]) - distance) < 1e-10

    # Identical potential energies and forces cannot detect an incorrect target.
    targets = table["distance_constraints"]
    targets["distance"] = puw.convert(targets["distance"], to_unit="angstrom")
    targets["distance"][0] += puw.quantity(0.1, "angstrom")
    edited = build(table, non_bonded_method="no cutoff")
    before = _measure(rebuilt, xyz[None])
    after = _measure(edited, xyz[None])
    for i in (0, 1):
        np.testing.assert_array_equal(before[i], after[i])
    changed = _project(edited, xyz)
    assert (
        abs(np.linalg.norm(changed[first] - changed[second]) - original - 0.01) < 1e-10
    )

    altered = mm.XmlSerializer.clone(constrained["system"])
    altered.setConstraintParameters(0, first, second, original + 0.01)
    with pytest.raises(StructuralInconsistencyError, match="changed_system"):
        read(source, dict(constrained, system=altered))


def test_a_constraint_and_a_harmonic_stretch_can_share_a_pair(prepared):
    table = read(*prepared)
    before = build(table, non_bonded_method="no cutoff")
    a, b = map(int, table["harmonic_bonds"]["particle_indices"][0])
    table["distance_constraints"] = dict(
        particle_indices=[[b, a]], distance=puw.quantity([0.16], "nm")
    )
    after = build(table, non_bonded_method="no cutoff")
    assert _constraints(after) == [(b, a, 0.16)]
    assert _force_xml(before) == _force_xml(after)


def test_mixed_mobile_and_fixed_endpoints_are_rejected(prepared):
    table = read(*prepared)
    table["distance_constraints"] = dict(
        particle_indices=[[1, 0]], distance=puw.quantity([0.15], "nm")
    )
    table["mass"][0] = puw.quantity(0, "Da")
    with pytest.raises(StructuralInconsistencyError, match="fixed"):
        build(table, non_bonded_method="no cutoff")
    table["mass"][1] = puw.quantity(0, "Da")
    system = build(table, non_bonded_method="no cutoff")
    assert _constraints(system) == [(1, 0, 0.15)]
    assert msm.molecular_mechanics.get_degrees_of_freedom(system) == 60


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
        table["mass"][2] = puw.quantity(0, "Da")
        table["virtual_sites"] = [
            dict(
                kind="fractional_symmetry",
                site_indices=[2],
                parent_indices=[[0]],
                matrix=[np.eye(3)],
                translation=[[0.5, 0.5, 0.5]],
            )
        ]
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
        system.setVirtualSite(
            2,
            mm.SymmetrySite(0, [1, 0, 0], [0, 1, 0], [0, 0, 1], [0.5, 0.5, 0.5], True),
        )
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
    transferable, tmp_path, monkeypatch
):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "journals"))
    source, model, policy = transferable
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
        assert facts["n_distance_constraints"] == (0 if policy is None else 12)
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
