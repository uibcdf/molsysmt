"""Signed angular restraints on permuted particle inventories."""

import json

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import ArgumentError
from molsysmt.native import Structures

mm = pytest.importorskip("openmm")
build = msm.third_party.openmm.forces.build_dihedral_restraint
Q = [0, 1, 2, 3]


def _sites(degrees):
    angle = np.deg2rad(degrees)
    return (
        np.array(
            [[0, 1, 0], [0, 0, 0], [1, 0, 0], [1, np.cos(angle), np.sin(angle)]],
            dtype=float,
        )
        * 0.3
    )


def _source(xyz):
    return Structures(coordinates=puw.quantity(xyz[None].copy(), "nm"))


def _system(n):
    system = mm.System()
    for _ in range(n):
        system.addParticle(12)
    return system


def _evaluate(system, xyz, group):
    context = mm.Context(
        system, mm.VerletIntegrator(0.001), mm.Platform.getPlatformByName("Reference")
    )
    context.setPositions(xyz)
    state = context.getState(getEnergy=True, getForces=True, groups={group})
    return (
        state.getPotentialEnergy().value_in_unit(mm.unit.kilojoules_per_mole),
        state.getForces(asNumpy=True).value_in_unit(
            mm.unit.kilojoules_per_mole / mm.unit.nanometer
        ),
    )


@pytest.mark.parametrize(
    ("theta", "target"),
    [(0, 0), (180, 180), (-179, 179), (179, -179), (67, -23), (-41, -41)],
)
def test_signed_periodic_energy_and_derivative(theta, target):
    xyz = _sites(theta)
    src = _source(xyz)
    measured = msm.structure.get_dihedral_angles(src, dihedral_quartets=[Q])
    radians = puw.get_value(measured, to_unit="radians")[0, 0]
    assert np.cos(radians - np.deg2rad(theta)) == pytest.approx(1)
    system = _system(4)
    force = build(
        src, 4, Q, puw.quantity(target, "degrees"), "12 kJ/mol", force_group=30
    )
    assert not force.usesPeriodicBoundaryConditions()
    system.addForce(force)
    energy, forces = _evaluate(system, xyz, 30)
    delta = radians - np.deg2rad(target)
    assert energy == pytest.approx(12 * (1 - np.cos(delta)), abs=1e-12)
    # d position_3 / d theta for rotation about +x, in nm/radian.
    tangent = [0, -xyz[3, 2], xyz[3, 1]]
    assert forces[3] @ tangent == pytest.approx(-12 * np.sin(delta), abs=1.0e-10)
    np.testing.assert_allclose(forces.sum(axis=0), 0, atol=1e-12)
    if theta == target:
        np.testing.assert_allclose(forces, 0, atol=1e-10)


def test_particle_permutation_two_targets_and_clean_control():
    xyz = np.vstack([_sites(37), _sites(-95) + 0.5, [1.0, 1.0, 1.0]])
    src = _source(xyz)
    forward = np.array([3, 7, 1, 4, 0, 2, 6, 5, -1])
    source = [Q, [4, 5, 6, 7]]
    target = [37, -45]
    original = _system(8)
    saved = mm.XmlSerializer.serialize(original)
    result = build(
        src,
        8,
        source,
        puw.quantity(target, "degrees"),
        "1 kcal/mol",
        atom_to_particle=forward,
        force_group=30,
        return_report=True,
    )
    report = json.loads(json.dumps(result["report"], allow_nan=False))
    assert report["source_atom_quartets"] == source
    assert report["particle_quartets"] == [[3, 7, 1, 4], [0, 2, 6, 5]]
    assert report["target_angles_rad"] == pytest.approx(np.deg2rad(target))
    assert report["amplitude_kj_mol"] == pytest.approx(4.184)
    assert report["force_group"] == 30 and not report["pbc"]
    equivalent = build(
        src,
        8,
        source,
        puw.quantity(np.deg2rad(target), "rad"),
        "4.184 kJ/mol",
        atom_to_particle=forward,
        force_group=30,
    )
    assert mm.XmlSerializer.serialize(equivalent) == mm.XmlSerializer.serialize(
        result["force"]
    )
    positions = np.empty((8, 3))
    positions[forward[:-1]] = xyz[:-1]
    system = mm.XmlSerializer.deserialize(saved)
    system.addForce(result["force"])
    energy, forces = _evaluate(system, positions, 30)
    assert energy == pytest.approx(4.184 * (1 - np.cos(np.deg2rad(50))))
    np.testing.assert_allclose(forces[forward[:4]], 0, atol=1.0e-10)
    assert np.linalg.norm(forces[forward[4:8]]) > 0
    for control, group in [(system, 0), (original, 30)]:
        energy, forces = _evaluate(control, positions, group)
        assert energy == 0
        np.testing.assert_array_equal(forces, 0)
    assert mm.XmlSerializer.serialize(original) == saved
    np.testing.assert_array_equal(puw.get_value(src.coordinates, to_unit="nm")[0], xyz)


def test_spatial_pbc_and_recorda(tmp_path, monkeypatch):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "journal"))
    xyz = _sites(60)
    xyz[3, 2] -= 2
    system = _system(4)
    system.setDefaultPeriodicBoxVectors(*np.diag([2.0, 2.0, 2.0]))
    force, view = build(
        _source(xyz), 4, Q, "60 degrees", "7 kJ/mol", pbc=True, return_recorda=True
    )
    assert force.usesPeriodicBoundaryConditions()
    system.addForce(force)
    assert _evaluate(system, xyz, 0)[0] == pytest.approx(0, abs=1.0e-12)
    facts = recorda.inspect_operation(view.journal_path, view.operation_id).operations[
        0
    ]["outputs"]["dihedral_restraint"]
    assert facts["source_atom_quartets"] == facts["particle_quartets"] == [Q]
    assert facts["target_angles_rad"] == pytest.approx([np.pi / 3])
    assert facts["amplitude_kj_mol"] == 7 and facts["pbc"]
    assert facts["force_group"] == 0 and facts["mapping"] == "identity"


def test_loop_policy_selects_its_own_targets():
    from molsysmt.build._loop_refinement import add_omega_restraints

    xyz = np.vstack([_sites(-32), _sites(135)])
    geometry = {
        "omega": np.deg2rad([-32, 135]),
        "atom_quartets": np.arange(8).reshape(2, 4),
    }
    system = _system(8)
    add_omega_restraints(system, _source(xyz), np.arange(8), geometry)
    assert system.getForce(0).getForceGroup() == 30
    assert _evaluate(system, np.vstack([_sites(0), _sites(180)]), 30)[
        0
    ] == pytest.approx(0, abs=1.0e-12)


@pytest.mark.parametrize(
    "changes",
    [
        dict(quartets=bad)
        for bad in [
            None,
            [],
            [1, 2, 3],
            [0, 0, 1, 3],
            [0, 1, 2, 4],
            [-1, 1, 2, 3],
            [0, 1, 2, 3.0],
            [False, 1, 2, 3],
            [Q, [1, 2]],
        ]
    ]
    + [
        dict(quartets=[Q, q], target_angles=puw.quantity([0, 1], "rad"))
        for q in [Q, Q[::-1]]
    ]
    + [
        dict(atom_to_particle=bad)
        for bad in [
            [0, 1, 2],
            [0, 1, 2, -1],
            [0, 1, 2, 4],
            [3, 2, 1, 1],
            [0, 1, 2, 3.0],
            [False, 1, 2, 3],
        ]
    ]
    + [
        dict(target_angles=bad)
        for bad in [
            1,
            "1 nm",
            "1 dimensionless",
            "10 percent",
            puw.quantity(np.nan, "deg"),
            puw.quantity([0, 1], "rad"),
            puw.quantity([[2]], "deg"),
        ]
    ]
    + [
        dict(amplitude=bad)
        for bad in [
            1,
            "0 kJ/mol",
            "-1 kcal/mol",
            "1 nm",
            puw.quantity(np.inf, "kJ/mol"),
            puw.quantity([1], "kJ/mol"),
        ]
    ]
    + [dict(pbc=1), dict(force_group=32), dict(n_particles=5)],
)
def test_refuse_invalid_arguments(changes):
    args = dict(
        n_particles=4, quartets=Q, target_angles="23 degrees", amplitude="10 kJ/mol"
    )
    args.update(changes)
    with pytest.raises(ArgumentError):
        build(_source(_sites(17)), **args)


def test_junction_on_parameterized_axis_and_physical_energy():
    peptide = msm.build.build_peptide("AceAlaGlyNme")
    order = [
        *msm.select(peptide, 'atom_type != "H"'),
        *msm.select(peptide, 'atom_type == "H"'),
    ]
    src = msm.permute_atoms(peptide, order)
    junction = msm.build.assess_peptide_junctions(src, [(1, 2)])
    quartets = junction["atom_quartets"]
    model = msm.third_party.openmm.build_parameterized_system(
        src, {1: "ALA", 2: "GLY"}, constraints=None
    )
    system = model["system"]
    forward = model["report"]["atom_map"]["source_to_output_atom_indices"]
    assert not np.array_equal(quartets, forward[quartets])
    baseline = mm.XmlSerializer.serialize(system)
    xyz = puw.get_value(model["coordinates"], to_unit="nm")[0]
    physical, _ = _evaluate(system, xyz, 0)
    result = build(
        src,
        system.getNumParticles(),
        quartets,
        "40 degrees",
        "5 kJ/mol",
        atom_to_particle=forward,
        force_group=30,
        return_report=True,
    )
    clone = mm.XmlSerializer.deserialize(baseline)
    clone.addForce(result["force"])
    assert result["report"]["particle_quartets"] == forward[quartets].tolist()
    omega = puw.get_value(
        msm.structure.get_dihedral_angles(src, dihedral_quartets=quartets),
        to_unit="rad",
    )[0, 0]
    assert _evaluate(clone, xyz, 30)[0] == pytest.approx(
        5 * (1 - np.cos(omega - np.deg2rad(40)))
    )
    assert _evaluate(clone, xyz, 0)[0] == pytest.approx(physical)
    assert mm.XmlSerializer.serialize(system) == baseline


def test_bounded_provenance_preserves_complete_report(tmp_path, monkeypatch):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "journal"))
    src = _source(np.zeros((36, 3)))
    quartets = [list(range(i, i + 4)) for i in range(33)]
    digests = []
    for shift in [0, 1]:
        result, view = build(
            src,
            36,
            quartets,
            puw.quantity(np.arange(33) + shift, "degree"),
            "2 kJ/mol",
            return_recorda=True,
            return_report=True,
        )
        assert result["report"]["source_atom_quartets"] == quartets
        facts = recorda.inspect_operation(
            view.journal_path, view.operation_id
        ).operations[0]["outputs"]["dihedral_restraint"]
        assert facts["n_quartets"] == 33 and not facts["terms_included"]
        assert "target_angles_rad" not in facts
        digests.append(facts["terms_sha256"])
    assert digests[0] != digests[1]


@pytest.mark.parametrize(
    "angle,target,width",
    [
        (0, 0, 0),
        (1, 0, 2.5),
        (-2.5, 0, 2.5),
        (2.5, 0, 2.5),
        (-5, 0, 2.5),
        (5, 0, 2.5),
        (110, 120, 2.5),
        (130, 120, 2.5),
        (179, -179, 1),
        (-179, 179, 1),
        (-179, 179, 2.5),
        (0, 180, 0),
        (180, 0, 180),
        (0, 720, 0),
        (26, 390, 0),
    ],
)
def test_wrapped_energy_and_derivative(angle, target, width):
    xyz = _sites(angle)
    force = build(
        _source(xyz),
        4,
        Q,
        f"{target} degrees",
        potential="wrapped_harmonic",
        stiffness="4 kcal/mol/radian**2",
        half_widths=f"{width} degrees",
        force_group=29,
    )
    assert isinstance(force, mm.CustomTorsionForce)
    system = _system(4)
    system.addForce(force)
    energy, forces = _evaluate(system, xyz, 29)
    delta = (angle - target + 180) % 360 - 180
    excess = np.deg2rad(max(abs(delta) - width, 0))
    k = 4 * 4.184
    assert energy == pytest.approx(0.5 * k * excess**2, abs=1.0e-12)
    tangent = [0, -xyz[3, 2], xyz[3, 1]]
    assert forces[3] @ tangent == pytest.approx(
        -np.sign(delta) * k * excess, abs=1.0e-10
    )
    np.testing.assert_allclose(forces.sum(axis=0), 0, atol=1.0e-11)
    if excess == 0:
        np.testing.assert_allclose(forces, 0, atol=1.0e-11)


def test_wrapped_mapping_periodic_edges_release_and_replay(tmp_path, monkeypatch):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    xyz = np.vstack([_sites(1), _sites(121) + 0.5])
    xyz[3, 2] -= 2
    forward = np.array([3, 7, 1, 4, 0, 2, 6, 5])
    ordered = np.empty_like(xyz)
    ordered[forward] = xyz
    system = _system(8)
    system.setDefaultPeriodicBoxVectors(*np.diag([2.0, 2.0, 2.0]))
    bond = mm.HarmonicBondForce()
    bond.addBond(0, 2, 0.2, 40.0)
    system.addForce(bond)
    before = _evaluate(system, ordered, 0)
    result, view = build(
        _source(xyz),
        8,
        [Q, [4, 5, 6, 7]],
        puw.quantity([0.0, 120.0], "deg"),
        potential="wrapped_harmonic",
        half_widths=puw.quantity([0.0, 2.5], "deg"),
        stiffness="2 kJ/mol/degree**2",
        atom_to_particle=forward,
        force_group=30,
        pbc=True,
        return_report=True,
        return_recorda=True,
    )
    assert system.getNumForces() == 1
    report = json.loads(json.dumps(result["report"], allow_nan=False))
    facts = recorda.inspect_operation(view.journal_path, view.operation_id).operations[
        0
    ]["outputs"]["dihedral_restraint"]
    for key in (
        "method",
        "force_class",
        "potential",
        "target_angles_rad",
        "half_widths_rad",
        "stiffness_kj_mol_rad2",
        "particle_quartets",
        "source_atom_quartets",
        "force_group",
        "pbc",
    ):
        assert report[key] == facts[key]
    assert report["method"] == "wrapped_harmonic"
    assert report["particle_quartets"] == forward.reshape(2, 4).tolist()
    assert report["half_widths_rad"] == pytest.approx(np.deg2rad([0, 2.5]))
    assert report["stiffness_kj_mol_rad2"] == pytest.approx(2 / np.deg2rad(1) ** 2)
    assert "amplitude_kj_mol" not in report
    index = system.addForce(result["force"])
    energy, forces = _evaluate(system, ordered, 30)
    assert energy == pytest.approx(1.0)
    np.testing.assert_allclose(forces[forward[4:]], 0, atol=1.0e-10)
    system.removeForce(index)
    after = _evaluate(system, ordered, 0)
    assert after[0] == before[0] > 0
    np.testing.assert_array_equal(after[1], before[1])


@pytest.mark.parametrize(
    "changes",
    [
        {"amplitude": "10 kJ/mol"},
        {"potential": "cosine", "amplitude": "1 kJ/mol"},
        {"potential": "linear"},
        {"stiffness": None},
        {"stiffness": "1 kJ/mol"},
        {"stiffness": "0 kJ/mol/rad**2"},
        {"stiffness": puw.quantity([1.0], "kJ/mol/rad**2")},
        {"stiffness": puw.quantity(np.inf, "kJ/mol/rad**2")},
        {"half_widths": None},
        {"half_widths": "-1 degree"},
        {"half_widths": "181 deg"},
        {"half_widths": "1 dimensionless"},
        {"half_widths": puw.quantity([1.0, 2.0], "degrees")},
        {"half_widths": puw.quantity(np.nan, "degrees")},
        {"atom_to_particle": [1, 1, 2, 3]},
        {"force_group": 32},
    ],
)
def test_reject_invalid_wrapped_parameters(changes):
    args = dict(
        potential="wrapped_harmonic",
        stiffness="2 kJ/mol/rad**2",
        half_widths="2.5 degrees",
    )
    with pytest.raises(ArgumentError):
        build(_source(_sites(17)), 4, Q, "0 degrees", **(args | changes))


def test_width_digest_is_bounded_and_distinguishes_wide_profiles(tmp_path, monkeypatch):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    digests = []
    for last in (0.0, 2.5):
        output, view = build(
            _source(np.zeros((36, 3))),
            36,
            [list(range(i, i + 4)) for i in range(33)],
            puw.quantity(np.zeros(33), "degrees"),
            potential="wrapped_harmonic",
            stiffness="2 kJ/mol/rad**2",
            half_widths=puw.quantity([0.0] * 32 + [last], "degrees"),
            return_recorda=True,
            return_report=True,
        )
        assert len(output["report"]["half_widths_rad"]) == 33
        facts = recorda.inspect_operation(
            view.journal_path, view.operation_id
        ).operations[0]["outputs"]["dihedral_restraint"]
        assert not facts["terms_included"] and "half_widths_rad" not in facts
        digests.append(facts["terms_sha256"])
    assert digests[0] != digests[1]
