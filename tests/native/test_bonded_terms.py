"""Exercise the ordered mechanical particle tables independently of chemistry."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt.native import MolecularMechanics, MolSys

q = msm.pyunitwizard.quantity
value = msm.pyunitwizard.get_value
inspect_pairs = msm.molecular_mechanics.get_non_bonded_pair_parameters
NATIVE = "molsysmt.MolecularMechanics"
DICT = "molsysmt.MolecularMechanicsDict"


def _typed(source):
    return msm.convert(source, to_form=DICT, format_version="1.0", strict=True)


def _base():
    return dict(
        atom_to_particle=[2, 0, 3],
        mass=q([1.0, 2.0, 3.0, 4.0], "Da"),
        charge=q([0.1, -0.2, 0.3, 0.4], "elementary_charge"),
        sigma=q([0.2, 0.3, 0.4, 0.5], "nm"),
        epsilon=q([1.0, 4.0, 9.0, 16.0], "kJ/mol"),
        combining_rule="geometric",
        exceptions={},
    )


def _terms():
    return _base() | dict(
        harmonic_bonds=dict(
            particle_indices=[[2, 0], [3, 1]],
            length=q([1.4, 2.0], "angstrom"),
            force_constant=q([10.0, 3.0], "kcal/mol/angstrom**2"),
            pbc=[False, True],
        ),
        harmonic_angles=dict(
            particle_indices=[[2, 0, 3]],
            angle=q([110.0], "degree"),
            force_constant=q([0.02], "kcal/mol/degree**2"),
            pbc=False,
        ),
        periodic_torsions=dict(
            particle_indices=[[2, 0, 3, 1], [2, 0, 3, 1], [3, 2, 0, 1], [0, 2, 1, 3]],
            periodicity=[1, 3, 2, 1],
            phase=q([20.0, -50.0, 30.0, 450.0], "degree"),
            amplitude=q([2.3, -0.8, 7.0, 1.0], "kJ/mol"),
            kind=["proper", "proper", "improper", "unknown"],
            pbc=[False, False, True, False],
        ),
    )


def _parent():
    system = MolSys(n_atoms=3)
    msm.set(system, atom_id=["A", "B", "C"], formal_charge=[0, 0, 0])
    msm.set(system, particle_parameters=_terms())
    return system


def _check(obj, mapping=(2, 0, 3)):
    table = msm.get(obj, particle_parameters=True)
    np.testing.assert_array_equal(table["atom_to_particle"], mapping)
    bonds = table["harmonic_bonds"]
    np.testing.assert_array_equal(bonds["particle_indices"], [[2, 0], [3, 1]])
    np.testing.assert_array_equal(bonds["pbc"], [False, True])
    np.testing.assert_allclose(value(bonds["length"], to_unit="nm"), [0.14, 0.2])
    np.testing.assert_allclose(
        value(bonds["force_constant"], to_unit="kJ/mol/nm**2"), [4184.0, 1255.2]
    )
    angles = table["harmonic_angles"]
    np.testing.assert_array_equal(angles["particle_indices"], [[2, 0, 3]])
    np.testing.assert_array_equal(angles["pbc"], [False])
    np.testing.assert_allclose(
        value(angles["angle"], to_unit="radian"), np.deg2rad([110.0])
    )
    np.testing.assert_allclose(
        value(angles["force_constant"], to_unit="kJ/mol/radian**2"),
        [0.02 * 4.184 * (180.0 / np.pi) ** 2],
    )
    torsions = table["periodic_torsions"]
    expected = _terms()["periodic_torsions"]
    for key in ("kind", "particle_indices", "pbc", "periodicity"):
        np.testing.assert_array_equal(torsions[key], expected[key])
    np.testing.assert_allclose(
        value(torsions["phase"], to_unit="radian"),
        np.deg2rad([20.0, -50.0, 30.0, 450.0]),
    )
    np.testing.assert_array_equal(
        value(torsions["amplitude"], to_unit="kJ/mol"), [2.3, -0.8, 7.0, 1.0]
    )
    report = inspect_pairs(obj)
    assert report["status"] == "evaluated" and report["n_exceptions"] == 0
    assert report["torsion_kind_counts"] == {"proper": 2, "improper": 1, "unknown": 1}


@pytest.mark.parametrize("form", ["parent", "native", "typed"])
def test_detached_terms_on_a_nonidentity_particle_axis(form):
    item = {
        "parent": MolSys(n_atoms=3),
        "native": MolecularMechanics(),
        "typed": _typed(MolecularMechanics()),
    }[form]
    table = _terms()
    msm.set(item, particle_parameters=table)
    table["periodic_torsions"]["particle_indices"][2].reverse()
    read = msm.get(item, particle_parameters=True)
    msm.set(item, particle_parameters=read)
    read["harmonic_bonds"]["length"][0] = q(2.0, "nm")
    read["periodic_torsions"]["kind"][0] = "unknown"
    read["periodic_torsions"]["pbc"].fill(False)
    read["periodic_torsions"]["particle_indices"].fill(0)
    _check(item)
    _check(msm.copy(item))


def test_partial_coverage_empty_tables_and_schema_compatibility(tmp_path):
    parent = _parent()
    first = parent.save_mechanical_parameters()
    legacy = _base()
    msm.set(parent, particle_parameters=legacy)
    assert (
        inspect_pairs(parent)["particle_parameters_sha256"]
        == "4d36cfad01f83b2a4e3dd539c31b769274d177e8d38c3b4fcc3fe33af89b7ef4"
    )
    second = parent.save_mechanical_parameters()
    del legacy["combining_rule"], legacy["exceptions"]
    msm.set(parent, particle_parameters=legacy)
    third = parent.save_mechanical_parameters()
    partial = legacy | dict(harmonic_bonds={}, periodic_torsions={})
    msm.set(parent, particle_parameters=partial)
    path = tmp_path / "mixed.h5msm"
    msm.convert(parent, to_form=path)
    reopened = msm.h5msm.read(path)
    report = inspect_pairs(reopened)
    assert report["reason"] == "missing_pair_parameters"
    assert report["n_periodic_torsions"] == report["n_harmonic_bonds"] == 0
    assert "n_harmonic_angles" not in report
    block = msm.get(reopened, particle_parameters=True)
    assert block["periodic_torsions"]["particle_indices"].shape == (0, 4)
    assert "harmonic_angles" not in block
    msm.set(reopened, particle_parameters=block)
    _check(reopened.get_mechanical_parameters(first))
    assert (
        inspect_pairs(reopened.get_mechanical_parameters(second))["status"]
        == "evaluated"
    )
    assert (
        inspect_pairs(reopened.get_mechanical_parameters(third))["reason"]
        == "missing_pair_parameters"
    )
    data = _typed(reopened.molecular_mechanics).data
    assert [
        entry["parameters"]["particle_parameters"]["schema"]
        for entry in data["parameter_sets"]
    ] == [f"molsysmt.particle_parameters@{version}" for version in (3, 2, 1)]


def test_atom_permutation_preserves_all_term_rows_and_chemical_scope(tmp_path):
    parent = _parent()
    assert msm.get(parent, n_bonds=True) == 0
    index = parent.save_mechanical_parameters()
    permuted = msm.permute_atoms(parent, [2, 0, 1])
    _check(permuted, (3, 2, 0))
    assert msm.get(permuted, n_bonds=True) == 0
    msm.set(permuted, particle_parameters=None)
    path = tmp_path / "saved.h5msm"
    msm.convert(permuted, to_form=path)
    reopened = msm.h5msm.read(path)
    assert msm.get(reopened, particle_parameters=True) is None
    _check(reopened.get_mechanical_parameters(index), (3, 2, 0))
    _check(parent)
    msm.set(reopened, formal_charge=[1, 0, -1])
    missing, report = reopened.get_mechanical_parameters(index, return_report=True)
    assert missing is None and report["reason"] == "changed_formal_charge"


@pytest.mark.parametrize(
    "family,key,invalid",
    [
        ("harmonic_bonds", "particle_indices", [[0, 1], [1, 4]]),
        ("harmonic_bonds", "particle_indices", [[0, 1], [-1, 3]]),
        ("harmonic_bonds", "particle_indices", [[0, 1], [True, 3]]),
        ("harmonic_bonds", "particle_indices", np.array([[0.0, 1.0], [2.0, 3.0]])),
        ("harmonic_bonds", "particle_indices", [[0, 1], [2, 2]]),
        ("harmonic_bonds", "length", q([-1.0, 2.0], "nm")),
        ("harmonic_bonds", "force_constant", q([1.0, 2.0], "kJ/mol")),
        ("harmonic_bonds", "pbc", [0, 1]),
        ("harmonic_bonds", "pbc", [True]),
        ("harmonic_angles", "particle_indices", [[0, 1, 0]]),
        ("harmonic_angles", "angle", q([180.1], "degree")),
        ("harmonic_angles", "angle", q([-1.0], "degree")),
        ("harmonic_angles", "angle", q([True], "degree")),
        ("harmonic_angles", "angle", q([1.0], "dimensionless")),
        ("harmonic_angles", "angle", q([np.nan], "radian")),
        ("harmonic_angles", "force_constant", q([1.0], "kJ/mol")),
        ("harmonic_angles", "force_constant", q([-2.0], "kJ/mol/radian**2")),
        ("periodic_torsions", "periodicity", [1, 2, 3, False]),
        ("periodic_torsions", "periodicity", [1, 2, 3, 0]),
        ("periodic_torsions", "periodicity", [1, 2, 3, -1]),
        ("periodic_torsions", "periodicity", [1.0, 2.0, 3.0, 1.0]),
        (
            "periodic_torsions",
            "kind",
            ["proper", "improper", "improper-extra", "unknown"],
        ),
        ("periodic_torsions", "kind", ["proper"]),
        ("periodic_torsions", "amplitude", q([0.0, 1.0, 2.0, np.inf], "kJ/mol")),
        ("periodic_torsions", "amplitude", q([0.0, 1.0, 2.0, 3.0], "kJ/mol/radian**2")),
        ("periodic_torsions", "phase", q([30.0, 10.0, 40.0], "degree")),
        ("periodic_torsions", "particle_indices", [[0, 1, 2]] * 4),
        ("periodic_torsions", "unexpected", True),
    ],
)
def test_invalid_edit_is_atomic(family, key, invalid):
    model = MolecularMechanics(particle_parameters=_terms())
    data = _terms()
    data[family][key] = invalid
    with pytest.raises(msm.ArgumentError):
        model.set_parameters(rigid_water=True, particle_parameters=data)
    assert model.rigid_water is None
    _check(model)


def test_stored_rows_are_validated_and_digests_cover_order_and_kind():
    parent = _parent()
    parent.save_mechanical_parameters()
    typed = _typed(parent.molecular_mechanics)
    for change in (
        lambda b: b.update(schema="molsysmt.particle_parameters@2"),
        lambda b: b["harmonic_angles"]["units"].update(angle="degree"),
        lambda b: b["periodic_torsions"].update(
            kind=np.array(["unknown"] * 4, dtype="U7")
        ),
        lambda b: b["harmonic_bonds"].update(pbc=np.array([0, 1])),
        lambda b: b["harmonic_bonds"].update(
            particle_indices=np.array([[0, 1], [0, 4]])
        ),
    ):
        bad = typed.copy()
        change(bad.data["particle_parameters"])
        with pytest.raises(ValueError):
            msm.convert(bad, to_form=NATIVE)
    for family, key, position, other in [
        ("periodic_torsions", "particle_indices", 2, [3, 0, 2, 1]),
        ("periodic_torsions", "kind", 2, "proper"),
        ("periodic_torsions", "periodicity", 2, 3),
        ("periodic_torsions", "phase", 0, 0.7),
        ("periodic_torsions", "amplitude", 0, 0.8),
        ("harmonic_bonds", "pbc", 0, True),
        ("harmonic_bonds", "length", 1, 0.7),
        ("harmonic_angles", "angle", 0, 0.8),
        ("harmonic_angles", "force_constant", 0, 90.0),
    ]:
        bad = typed.copy()
        block = bad.data["parameter_sets"][0]["parameters"]["particle_parameters"]
        block[family][key][position] = other
        with pytest.raises(ValueError, match="digest"):
            msm.convert(bad, to_form=NATIVE)


def test_recorda_binding_and_conversion_report(tmp_path, monkeypatch):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    model = MolecularMechanics()
    _, view = model.set_parameters(particle_parameters=_terms(), return_recorda=True)
    record = recorda.inspect_operation(view.journal_path, view.operation_id)
    facts = record.operations[0]["outputs"]["mechanics_update"]["settings"][
        "particle_parameters"
    ]
    assert facts["n_harmonic_bonds"] == 2 and facts["n_harmonic_angles"] == 1
    assert facts["n_periodic_torsions"] == 4
    assert facts["torsion_kind_counts"] == dict(proper=2, improper=1, unknown=1)
    assert "particle_indices" not in str(facts)
    typed, receipt = msm.convert(
        model, to_form=DICT, format_version="1.0", return_recorda=True
    )
    converted = recorda.inspect_operation(receipt.journal_path, receipt.operation_id)
    projection = converted.operations[0]["outputs"]["conversion_path"][-1][
        "mechanics_projection"
    ]
    assert projection["source_particles"] == facts
    assert (
        inspect_pairs(typed)["particle_parameters_sha256"]
        == facts["particle_parameters_sha256"]
    )
    with pytest.raises(msm.NotCompatibleConversionError):
        msm.convert(model, to_form=DICT, strict=True)


def _evaluate(mm, forces, coords):
    # Isolate each supplied family from nonbonded interactions and constraints.
    system = mm.System()
    for _ in coords:
        system.addParticle(1.0)
    system.setDefaultPeriodicBoxVectors(
        [2.0, 0.0, 0.0], [0.0, 2.0, 0.0], [0.0, 0.0, 2.0]
    )
    for index, force in enumerate(forces):
        force.setForceGroup(index)
        system.addForce(force)
    context = mm.Context(
        system, mm.VerletIntegrator(0.001), mm.Platform.getPlatformByName("Reference")
    )
    context.setPositions(coords)
    energy = mm.unit.kilojoule_per_mole
    results = []
    for index in range(len(forces)):
        state = context.getState(getEnergy=True, getForces=True, groups={index})
        results.append(
            (
                state.getPotentialEnergy().value_in_unit(energy),
                state.getForces(asNumpy=True).value_in_unit(energy / mm.unit.nanometer),
            )
        )
    return results


def _compare(observed, expected):
    for (energy, forces), (ref_energy, ref_forces) in zip(
        observed, expected, strict=True
    ):
        assert np.linalg.norm(ref_forces) > 1e-5
        assert energy == pytest.approx(ref_energy, abs=1e-10, rel=0)
        np.testing.assert_allclose(forces, ref_forces, atol=1e-9, rtol=0)


def _restored_forces(mm, block):
    # Only the three standard additive forms in these fixtures are reconstructed.
    bonds = mm.HarmonicBondForce()
    angles = mm.HarmonicAngleForce()
    torsions = mm.PeriodicTorsionForce()
    periodic_bonds = mm.HarmonicBondForce()
    periodic_bonds.setUsesPeriodicBoundaryConditions(True)
    periodic = mm.PeriodicTorsionForce()
    periodic.setUsesPeriodicBoundaryConditions(True)
    b = block["harmonic_bonds"]
    for i, row in enumerate(b["particle_indices"]):
        force = periodic_bonds if b["pbc"][i] else bonds
        force.addBond(
            *map(int, row),
            float(value(b["length"][i], to_unit="nm")),
            float(value(b["force_constant"][i], to_unit="kJ/mol/nm**2")),
        )
    a = block["harmonic_angles"]
    assert not a["pbc"].any()
    for i, row in enumerate(a["particle_indices"]):
        angles.addAngle(
            *map(int, row),
            float(value(a["angle"][i], to_unit="radian")),
            float(value(a["force_constant"][i], to_unit="kJ/mol/radian**2")),
        )
    t = block["periodic_torsions"]
    for i, row in enumerate(t["particle_indices"]):
        force = periodic if t["pbc"][i] else torsions
        force.addTorsion(
            *map(int, row),
            int(t["periodicity"][i]),
            float(value(t["phase"][i], to_unit="radian")),
            float(value(t["amplitude"][i], to_unit="kJ/mol")),
        )
    forces = [bonds, angles, torsions]
    if periodic_bonds.getNumBonds():
        forces.append(periodic_bonds)
    if periodic.getNumTorsions():
        forces.append(periodic)
    return forces


def test_reference_periodic_improper_and_additive_terms(tmp_path):
    mm = pytest.importorskip("openmm")
    coords = [[0.15, 0.1, 0.2], [1.85, 0.33, 0.04], [0.15, 0.4, 0.3], [0.03, 0.1, 0.05]]
    bonds = mm.HarmonicBondForce()
    bonds.addBond(2, 0, 0.14, 4184.0)
    angles = mm.HarmonicAngleForce()
    angles.addAngle(2, 0, 3, np.deg2rad(110.0), 0.02 * 4.184 * (180.0 / np.pi) ** 2)
    torsions = mm.PeriodicTorsionForce()
    torsions.addTorsion(2, 0, 3, 1, 1, np.deg2rad(20.0), 2.3)
    torsions.addTorsion(2, 0, 3, 1, 3, np.deg2rad(-50.0), -0.8)
    torsions.addTorsion(0, 2, 1, 3, 1, np.deg2rad(450.0), 1.0)
    across = mm.HarmonicBondForce()
    across.setUsesPeriodicBoundaryConditions(True)
    across.addBond(3, 1, 0.2, 1255.2)
    improper = mm.PeriodicTorsionForce()
    improper.setUsesPeriodicBoundaryConditions(True)
    improper.addTorsion(3, 2, 0, 1, 2, np.deg2rad(30.0), 7.0)
    reference = _evaluate(mm, [bonds, angles, torsions, across, improper], coords)

    path = tmp_path / "terms.h5msm"
    msm.convert(_typed(_parent().molecular_mechanics), to_form=path)
    restored = msm.convert(_typed(path), to_form=NATIVE)
    block = msm.get(restored, particle_parameters=True)
    _compare(_evaluate(mm, _restored_forces(mm, block), coords), reference)
    block["periodic_torsions"]["particle_indices"][2] = [3, 0, 2, 1]
    reordered = _evaluate(mm, _restored_forces(mm, block), coords)
    assert abs(reordered[-1][0] - reference[-1][0]) > 0.1


def test_matching_dalton_units_do_not_admit_arbitrary_molar_mass():
    mm = pytest.importorskip("openmm")
    block = _base()
    block["mass"] = [1.0, 2.0, 3.0, 4.0] * mm.unit.dalton
    model = MolecularMechanics(particle_parameters=block)
    np.testing.assert_array_equal(
        value(model.particle_parameters["mass"], to_unit="Da"), [1.0, 2.0, 3.0, 4.0]
    )
    block["mass"] = q([1.0, 2.0, 3.0, 4.0], "g/mol")
    with pytest.raises(msm.ArgumentError):
        model.set_parameters(particle_parameters=block)


def test_all_unconstrained_acealanme_bonded_terms_on_prepared_axis(tmp_path):
    mm = pytest.importorskip("openmm")
    unit = mm.unit
    peptide = msm.build.build_peptide("AceAlaNme")
    order = [
        *msm.select(peptide, 'atom_type != "H"'),
        *msm.select(peptide, 'atom_type == "H"'),
    ]
    source = msm.permute_atoms(peptide, order)
    model = msm.third_party.openmm.build_parameterized_system(
        source, {1: "ALA"}, constraints="none"
    )
    system = model["system"]
    coords = value(model["coordinates"], to_unit="nm")[0]
    forward = model["report"]["atom_map"]["source_to_output_atom_indices"]
    assert not np.array_equal(forward, np.arange(len(forward)))
    assert system.getNumConstraints() == 0
    force = {type(f): f for f in system.getForces()}
    bonds = force[mm.HarmonicBondForce]
    angles = force[mm.HarmonicAngleForce]
    torsions = force[mm.PeriodicTorsionForce]
    nonbonded = force[mm.NonbondedForce]
    particles = [nonbonded.getParticleParameters(i) for i in range(len(forward))]
    b = [bonds.getBondParameters(i) for i in range(bonds.getNumBonds())]
    a = [angles.getAngleParameters(i) for i in range(angles.getNumAngles())]
    t = [torsions.getTorsionParameters(i) for i in range(torsions.getNumTorsions())]
    assert (len(b), len(a), len(t)) == (21, 36, 42)
    nm = unit.nanometer
    rad = unit.radian
    energy = unit.kilojoule_per_mole

    def column(rows, index, dst):
        return [row[index].value_in_unit(dst) for row in rows] * dst

    # A compiled PeriodicTorsionForce alone does not identify proper/improper rows.
    msm.set(
        source,
        particle_parameters=dict(
            atom_to_particle=forward,
            mass=[
                system.getParticleMass(i).value_in_unit(unit.dalton)
                for i in range(len(forward))
            ]
            * unit.dalton,
            charge=column(particles, 0, unit.elementary_charge),
            sigma=column(particles, 1, nm),
            epsilon=column(particles, 2, energy),
            harmonic_bonds=dict(
                particle_indices=[row[:2] for row in b],
                length=column(b, 2, nm),
                force_constant=column(b, 3, energy / nm**2),
                pbc=bonds.usesPeriodicBoundaryConditions(),
            ),
            harmonic_angles=dict(
                particle_indices=[row[:3] for row in a],
                angle=column(a, 3, rad),
                force_constant=column(a, 4, energy / rad**2),
                pbc=angles.usesPeriodicBoundaryConditions(),
            ),
            periodic_torsions=dict(
                particle_indices=[row[:4] for row in t],
                phase=column(t, 5, rad),
                amplitude=column(t, 6, energy),
                periodicity=[row[4] for row in t],
                kind=["unknown"] * len(t),
                pbc=torsions.usesPeriodicBoundaryConditions(),
            ),
        ),
    )
    index = source.save_mechanical_parameters()
    path = tmp_path / "peptide.h5msm"
    msm.convert(source, to_form=path)
    restored = _typed(msm.h5msm.read(path).get_mechanical_parameters(index))
    block = msm.get(restored, particle_parameters=True)
    assert inspect_pairs(restored)["reason"] == "missing_pair_parameters"
    np.testing.assert_array_equal(block["atom_to_particle"], forward)
    np.testing.assert_array_equal(
        block["periodic_torsions"]["particle_indices"], [row[:4] for row in t]
    )
    assert np.all(block["periodic_torsions"]["kind"] == "unknown")
    reference = [mm.XmlSerializer.clone(f) for f in (bonds, angles, torsions)]
    _compare(
        _evaluate(mm, _restored_forces(mm, block), coords),
        _evaluate(mm, reference, coords),
    )
