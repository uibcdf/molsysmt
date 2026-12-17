"""Verify explicit rigid water and its mapped virtual sites on the real templates."""

import numpy as np
import pytest

import molsysmt as msm

mm = pytest.importorskip("openmm")
unit = mm.unit
q = msm.pyunitwizard.quantity
value = msm.pyunitwizard.get_value
build = msm.third_party.openmm.build_parameterized_system
verify = msm.third_party.openmm.verify_parameterized_system


@pytest.fixture(scope="module")
def water():
    box = msm.build.make_water_box(q(np.eye(3), "nm"))
    return msm.extract(box, selection=[0, 1, 2])


def test_effective_tip3p_distances_survive_a_no_constraints_recipe(water):
    bridge = msm.third_party.openmm
    model = build(
        water,
        {},
        water_model="TIP3P",
        constraints="none",
        rigid_water=True,
        remove_cm_motion=False,
    )
    table = bridge.get_particle_parameters(water, model)
    assert msm.get(water, n_bonds=True) == 2
    assert len(table["harmonic_bonds"]["length"]) == 0
    rebuilt = bridge.build_system_from_particle_parameters(
        table, non_bonded_method="no cutoff"
    )
    assert rebuilt.getNumConstraints() == 3
    assert msm.molecular_mechanics.get_degrees_of_freedom(rebuilt) == 6
    for i in range(3):
        assert rebuilt.getConstraintParameters(i) == model[
            "system"
        ].getConstraintParameters(i)
    pairs = table["distance_constraints"]["particle_indices"]
    targets = value(table["distance_constraints"]["distance"], to_unit="nm")
    assert {tuple(sorted(row)) for row in pairs} == {(0, 1), (0, 2), (1, 2)}
    hh = 2 * 0.09572 * np.sin(np.deg2rad(104.52) / 2)
    for (a, b), target in zip(pairs, targets, strict=True):
        assert target == pytest.approx(0.09572 if 0 in (a, b) else hh, abs=1e-12, rel=0)


def _geometry(model):
    system = model["system"]
    n = system.getNumParticles()
    force = next(f for f in system.getForces() if isinstance(f, mm.NonbondedForce))
    terms = [force.getParticleParameters(i) for i in range(n)]
    distances = [
        system.getConstraintParameters(i) for i in range(system.getNumConstraints())
    ]
    indices = [i for i in range(n) if system.isVirtualSite(i)]
    sites = [system.getVirtualSite(i) for i in indices]
    parents = [[site.getParticle(j) for j in range(3)] for site in sites]
    table = dict(site_indices=indices, parent_indices=parents)
    if isinstance(sites[0], mm.ThreeParticleAverageSite):
        table.update(
            kind="weighted_average",
            weights=[[site.getWeight(j) for j in range(3)] for site in sites],
        )
    else:
        assert all(isinstance(site, mm.LocalCoordinatesSite) for site in sites)
        table.update(
            kind="local_coordinates",
            origin_weights=[site.getOriginWeights() for site in sites],
            x_weights=[site.getXWeights() for site in sites],
            y_weights=[site.getYWeights() for site in sites],
            local_position=q(
                [
                    list(site.getLocalPosition().value_in_unit(unit.nanometer))
                    for site in sites
                ],
                "nm",
            ),
        )
    return dict(
        atom_to_particle=model["report"]["atom_map"]["source_to_output_atom_indices"],
        mass=q(
            [system.getParticleMass(i).value_in_unit(unit.dalton) for i in range(n)],
            "Da",
        ),
        charge=q(
            [t[0].value_in_unit(unit.elementary_charge) for t in terms],
            "elementary_charge",
        ),
        sigma=q([t[1].value_in_unit(unit.nanometer) for t in terms], "nm"),
        epsilon=q(
            [t[2].value_in_unit(unit.kilojoule_per_mole) for t in terms], "kJ/mol"
        ),
        distance_constraints=dict(
            particle_indices=[c[:2] for c in distances],
            distance=q([c[2].value_in_unit(unit.nanometer) for c in distances], "nm"),
        ),
        virtual_sites=[table],
    )


def _sites_from_geometry(block):
    system = mm.System()
    for mass in value(block["mass"], to_unit="Da"):
        system.addParticle(float(mass))
    targets = block["distance_constraints"]
    for pair, d in zip(
        targets["particle_indices"],
        value(targets["distance"], to_unit="nm"),
        strict=True,
    ):
        system.addConstraint(*map(int, pair), float(d))
    (table,) = block["virtual_sites"]
    for row, i in enumerate(table["site_indices"]):
        parents = table["parent_indices"][row].tolist()
        if table["kind"] == "weighted_average":
            site = mm.ThreeParticleAverageSite(*parents, *table["weights"][row])
        else:
            site = mm.LocalCoordinatesSite(
                parents,
                table["origin_weights"][row].tolist(),
                table["x_weights"][row].tolist(),
                table["y_weights"][row].tolist(),
                value(table["local_position"], to_unit="nm")[row].tolist(),
            )
        system.setVirtualSite(int(i), site)
    return system


def _evaluate(system, xyz):
    # Probe propagation from sites to the O and H particles in isolation.
    for i in reversed(range(system.getNumForces())):
        system.removeForce(i)
    probe = mm.CustomExternalForce("x*x+y*z")
    for i in range(3, system.getNumParticles()):
        probe.addParticle(i, [])
    system.addForce(probe)
    ctx = mm.Context(
        system, mm.VerletIntegrator(0.001), mm.Platform.getPlatformByName("Reference")
    )
    ctx.setPositions(xyz)
    ctx.applyConstraints(1e-10)
    ctx.computeVirtualSites()
    state = ctx.getState(getPositions=True, getForces=True)
    return (
        state.getPositions(asNumpy=True).value_in_unit(unit.nanometer),
        state.getForces(asNumpy=True).value_in_unit(
            unit.kilojoule_per_mole / unit.nanometer
        ),
    )


@pytest.mark.parametrize(
    "ff,model,template,n_sites",
    [("AMBER14", "TIP4P-EW", "HOH", 1), ("CHARMM36", "TIP5P", "TIP5", 2)],
)
def test_explicit_rigid_water_keeps_source_and_ordered_template_rules(
    water, ff, model, template, n_sites, tmp_path
):
    source = msm.build.add_missing_virtual_sites(water, model, forcefield=ff)
    kwargs = dict(forcefield=ff, water_model=model, constraints="none")
    built = build(source, {0: template}, rigid_water=True, **kwargs)
    assert verify(source, built)["status"] == "verified"
    assert built["system"].getNumConstraints() == 3
    assert [r.name for r in built["topology"].residues()] == ["WAT"]
    assert source.topology.groups["group_name"].tolist() == ["WAT"]
    assert built["report"]["rigid_water_scope"] == dict(
        n_groups=1,
        n_normalized_groups=1,
        n_verified_distances=3,
        parameterization_name="HOH",
    )
    block = _geometry(built)
    assert {
        tuple(sorted(pair))
        for pair in block["distance_constraints"]["particle_indices"]
    } == {(0, 1), (1, 2), (0, 2)}
    assert block["virtual_sites"][0]["site_indices"] == list(range(3, 3 + n_sites))
    msm.set(source, particle_parameters=block)
    index = source.save_mechanical_parameters()
    path = tmp_path / "water.h5msm"
    msm.convert(source, to_form=path)
    reopened = msm.h5msm.read(path)
    restored = msm.get(
        reopened.get_mechanical_parameters(index), particle_parameters=True
    )
    np.testing.assert_array_equal(restored["atom_to_particle"], np.arange(3 + n_sites))
    assert msm.get(reopened, n_bonds=True) == 2
    xyz = value(built["coordinates"], to_unit="nm")[0].copy()
    xyz[3:] = 0.0
    xyz[1, 0] += 0.003
    expected, forces = _evaluate(mm.XmlSerializer.clone(built["system"]), xyz)
    observed, parents = _evaluate(_sites_from_geometry(restored), xyz)
    assert np.linalg.norm(forces[:3]) > 0.01
    np.testing.assert_allclose(observed, expected, atol=1e-12, rtol=0)
    np.testing.assert_allclose(parents[:3], forces[:3], atol=1e-10, rtol=0)


def test_explicit_rigid_flag_recorda_and_recipe_identity(water, monkeypatch, tmp_path):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    options = dict(water_model="TIP3P", constraints="none")
    flexible = build(water, {}, rigid_water=False, **options)
    assert flexible["system"].getNumConstraints() == 0
    assert "rigid_water_scope" not in flexible["report"]
    model, view = build(water, {}, rigid_water=True, return_recorda=True, **options)
    assert model["system"].getNumConstraints() == 3
    captured = recorda.inspect_operation(
        view.journal_path, view.operation_id
    ).operations[0]["outputs"]
    assert captured["rigid_water_groups"]["normalized_group_indices"] == [0]
    assert captured["rigid_water"] == dict(
        requested=True, **model["report"]["rigid_water_scope"]
    )
    assert verify(water, model)["status"] == "verified"
    model["report"]["rigid_water_scope"]["n_verified_distances"] = 2
    assert verify(water, model)["reason"] == "changed_recipe"


def test_incomplete_rigid_triangle_is_rejected(water, monkeypatch):
    from importlib import import_module

    from molsysmt._private.smonitor import StructuralInconsistencyError

    adapter = import_module("molsysmt.form.openmm_Topology.to_openmm_System")
    original = adapter._parameterize_topology

    def incomplete(*args, **kwargs):
        system = original(*args, **kwargs)
        system.removeConstraint(0)
        return system

    monkeypatch.setattr(adapter, "_parameterize_topology", incomplete)
    with pytest.raises(StructuralInconsistencyError, match="rigid water"):
        build(water, {}, water_model="TIP3P", rigid_water=True, constraints="none")
