import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import StructuralInconsistencyError

openmm = pytest.importorskip("openmm")


def _quartic_model(source, initial):
    system = openmm.System()
    for _ in initial:
        system.addParticle(1)
    force = openmm.CustomExternalForce("x^4+2*y^2+z^2")
    for index in range(len(initial)):
        force.addParticle(index, [])
    system.addForce(force)
    order = np.array([2, 1, 0, 3])
    atom_map = {
        "schema": "molsysmt.atom_map@1",
        "n_source_atoms": 4,
        "n_output_atoms": 4,
        "source_to_output_atom_indices": order,
        "output_to_source_atom_indices": order,
        "source_atom_ids": source.topology.atoms.atom_id.to_numpy(),
    }
    return dict(
        system=system,
        coordinates=puw.quantity(initial[order], "nm"),
        report={"atom_map": atom_map},
    )


@pytest.fixture
def quartic_system():
    source = msm.extract(msm.build.build_peptide("Ala"), selection=[0, 1, 2, 3])
    start = np.array([[2.0, 1.0, 0.2], [0, 3, 1], [4, 0, 2], [1, 2, 0]])
    source.structures.set_coordinates(value=puw.quantity(start[None], "nm"))
    return source, start, _quartic_model(source, start)


@pytest.mark.parametrize("method", ["L-BFGS", "FIRE"])
def test_rejects_one_ulp_fixed_particle_motion_before_writeback(
    quartic_system, monkeypatch, method
):
    from molsysmt.molecular_mechanics import _fire_minimization, _openmm_minimization

    source, start, model = quartic_system
    module, name = (
        (_fire_minimization, "minimize_fire")
        if method == "FIRE"
        else (_openmm_minimization, "run_lbfgs")
    )
    optimize = getattr(module, name)

    def move_fixed_particle(context, *args, **kwargs):
        report = optimize(context, *args, **kwargs)
        state = context.getState(getPositions=True)
        xyz = state.getPositions(asNumpy=True).value_in_unit(openmm.unit.nanometer)
        # Atom 0 moves on particle 2. Particle 1 must remain exactly fixed.
        assert not np.array_equal(xyz[2], start[0])
        xyz[1, 1] = np.nextafter(xyz[1, 1], np.inf)
        context.setPositions(xyz * openmm.unit.nanometer)
        return report

    monkeypatch.setattr(module, name, move_fixed_particle)
    with pytest.raises(StructuralInconsistencyError, match="changed fixed coordinates"):
        msm.molecular_mechanics.potential_energy_minimization(
            source,
            method=method,
            mobile_selection=[0],
            prepared_model=model,
            max_iterations=1,
            platform="Reference",
            in_place=True,
            return_report=True,
        )
    np.testing.assert_array_equal(
        puw.get_value(source.structures.get_coordinates(), to_unit="nm")[0], start
    )


def test_same_endpoint_uses_distinct_mobile_and_context_rms(quartic_system):
    source, _, model = quartic_system
    minimize = msm.molecular_mechanics.potential_energy_minimization
    options = dict(max_iterations=1, return_report=True, platform="Reference")
    local = minimize(
        source,
        mobile_selection=[0],
        prepared_model=model,
        force_tolerance="2 kJ/(mol*nm)",
        **options,
    )
    report = local["report"]
    system = msm.third_party.openmm.build_system_with_fixed_particles(
        model["system"], report["fixed_particle_indices"]
    )
    context = openmm.Context(
        system,
        openmm.VerletIntegrator(0.001),
        openmm.Platform.getPlatformByName("Reference"),
    )
    context.setPositions(
        puw.get_value(model["coordinates"], to_unit="nm") * openmm.unit.nanometer
    )
    full = minimize(
        context,
        in_place=True,
        force_tolerance=report["engine_force_tolerance"],
        **options,
    )["report"]
    state = context.getState(getPositions=True, getForces=True)
    xyz = state.getPositions(asNumpy=True).value_in_unit(openmm.unit.nanometer)
    native = puw.get_value(
        local["molecular_system"].structures.get_coordinates(), to_unit="nm"
    )
    np.testing.assert_array_equal(xyz[[2, 1, 0, 3]], native[0])
    forces = puw.get_value(state.getForces(asNumpy=True), to_unit="kJ/(mol*nm)")
    # Three nonzero forces on fixed particles must contribute to neither norm.
    assert np.all(np.linalg.norm(forces[[0, 1, 3]], axis=1) > 0)
    assert report["force_measure"] == "final_mobile_physical_force_rms"
    assert full["force_measure"] == "final_physical_force_rms"
    for result, denominator in ((report, 3), (full, 12)):
        rms = puw.get_value(result["force_rms"], to_unit="kJ/(mol*nm)")
        assert rms == pytest.approx(np.linalg.norm(forces[2]) / np.sqrt(denominator))


def test_mobile_axis_budget_and_exact_fixed_coordinates(quartic_system):
    minimize = msm.molecular_mechanics.potential_energy_minimization
    source, start, model = quartic_system

    result = minimize(
        source,
        mobile_selection=[0],
        prepared_model=model,
        max_iterations=1,
        force_tolerance="2 kJ/(mol*nm)",
        return_report=True,
        platform="Reference",
    )
    report = result["report"]
    assert report["stop_reason"] == "iteration_budget"
    assert not report["converged"]
    assert report["mobile_particle_indices"].tolist() == [2]
    after = puw.get_value(
        result["molecular_system"].structures.get_coordinates(), to_unit="nm"
    )[0]
    np.testing.assert_array_equal(after[1:], start[1:])
    x, y, z = after[0]
    rms = np.sqrt(((4 * x**3) ** 2 + (4 * y) ** 2 + (2 * z) ** 2) / 3)
    assert puw.get_value(report["force_rms"], to_unit="kJ/(mol*nm)") == pytest.approx(
        rms
    )
    assert rms > 2
    assert puw.get_value(report["final_energy"], to_unit="kJ/mol") < puw.get_value(
        report["initial_energy"], to_unit="kJ/mol"
    )
    np.testing.assert_array_equal(
        puw.get_value(source.structures.get_coordinates(), to_unit="nm")[0], start
    )
    assert model["system"].getParticleMass(0).value_in_unit(openmm.unit.dalton) == 1

    model["coordinates"] = puw.quantity(start, "nm")
    with pytest.raises(StructuralInconsistencyError, match="source structure"):
        minimize(source, mobile_selection=[0], prepared_model=model, in_place=True)
    np.testing.assert_array_equal(
        puw.get_value(source.structures.get_coordinates(), to_unit="nm")[0], start
    )
    valid_model = _quartic_model(source, start)
    assert (
        minimize(
            source,
            mobile_selection=[0],
            prepared_model=valid_model,
            max_iterations=1,
            force_tolerance="2 kJ/(mol*nm)",
            platform="Reference",
            in_place=True,
        )
        is None
    )
    inplace = puw.get_value(source.structures.get_coordinates(), to_unit="nm")[0]
    np.testing.assert_array_equal(inplace[1:], start[1:])
    np.testing.assert_allclose(inplace[0], after[0])


def test_explicit_recipe_matches_parameterized_model(alanine_molsys):
    minimize = msm.molecular_mechanics.potential_energy_minimization
    source = alanine_molsys
    before = puw.get_value(source.structures.get_coordinates(), to_unit="nm").copy()
    recipe = dict(
        forcefield="AMBER14",
        non_bonded_method="CutoffNonPeriodic",
        cutoff_distance="1 nm",
        rigid_water=False,
        remove_cm_motion=False,
        constraints=None,
    )
    prepared = msm.third_party.openmm.build_parameterized_system(source, {}, **recipe)
    results = [
        minimize(
            source,
            mobile_selection=[0, 1],
            platform="Reference",
            return_report=True,
            max_iterations=3,
            **model,
        )
        for model in ({"recipe": recipe}, {"prepared_model": prepared})
    ]
    values = [
        puw.get_value(r["molecular_system"].structures.get_coordinates(), to_unit="nm")
        for r in results
    ]
    np.testing.assert_array_equal(values[0], values[1])
    np.testing.assert_array_equal(values[0][:, 2:], before[:, 2:])
    report = results[0]["report"]
    assert report["physical_model"]["nonbonded"][0]["method"] == "cutoff_nonperiodic"
    assert "CMMotionRemover" not in report["physical_model"]["provider_force_types"]


def test_local_recipe_checks_stored_physical_controls(alanine_molsys):
    minimize = msm.molecular_mechanics.potential_energy_minimization
    source = alanine_molsys
    source.molecular_mechanics.implicit_solvent = "OBC2"
    source.molecular_mechanics.cutoff_distance = puw.quantity(0.8, "nm")
    source.molecular_mechanics.non_bonded_method = "CutoffNonPeriodic"
    source.molecular_mechanics.solute_dielectric = 2.0
    opts = dict(
        mobile_selection=[0], platform="Reference", max_iterations=1, return_report=True
    )
    recipe = {"forcefield": "AMBER14"}
    with pytest.raises(
        msm.UnsupportedMechanicalControlError, match="solute_dielectric"
    ):
        minimize(source, recipe=recipe, **opts)

    source.molecular_mechanics.solute_dielectric = None
    for override, expected in (({}, 0.8), ({"cutoff_distance": "0.9 nm"}, 0.9)):
        rep = minimize(source, recipe={**recipe, **override}, **opts)["report"]
        assert rep["parameterization"]["implicit_solvent"] == "OBC2"
        nonbonded = rep["physical_model"]["nonbonded"][0]
        assert nonbonded["method"] == "cutoff_nonperiodic"
        assert puw.get_value(
            nonbonded["cutoff_distance"], to_unit="nm"
        ) == pytest.approx(expected)


def test_local_selection_refuses_masked_entries_without_writeback(alanine_molsys):
    source = alanine_molsys
    before = puw.get_value(source.structures.get_coordinates(), to_unit="nm")
    selection = np.ma.array(np.arange(source.topology.n_atoms) < 2, mask=False)
    selection.mask[1] = True
    with pytest.raises(msm.ArgumentError, match="mobile_selection"):
        msm.molecular_mechanics.potential_energy_minimization(
            source,
            mobile_selection=selection,
            recipe={"forcefield": "AMBER14"},
            platform="Reference",
            max_iterations=1,
            in_place=True,
        )
    np.testing.assert_array_equal(
        puw.get_value(source.structures.get_coordinates(), to_unit="nm"), before
    )


@pytest.fixture
def hydrogenated(alanine_molsys):
    heavy = msm.remove(alanine_molsys, selection="atom_type == 'H'")
    added = msm.build.add_missing_hydrogens(heavy, return_report=True)
    prepared = added["molecular_system"]
    hydrogen = int(added["report"]["generated_output_atom_indices"][0])
    model = msm.third_party.openmm.build_parameterized_system(
        prepared,
        {},
        atom_maps=[added["report"]["atom_map"]],
        constraints=None,
        rigid_water=False,
    )
    return heavy, prepared, hydrogen, model


def test_local_model_matches_prepared_and_upstream_atoms_after_hydrogenation(
    hydrogenated,
):
    heavy, prepared, hydrogen, model = hydrogenated
    for source, atom, map_name in (
        (prepared, hydrogen, "atom_map"),
        (heavy, 0, "source_atom_map"),
    ):
        mapping = model["report"][map_name]["source_to_output_atom_indices"]
        result = msm.molecular_mechanics.potential_energy_minimization(
            source,
            mobile_selection=[atom],
            prepared_model=model,
            platform="Reference",
            max_iterations=1,
            return_report=True,
        )
        assert result["report"]["mobile_particle_indices"].tolist() == [mapping[atom]]
        checked = result["report"]["parameterization_check"]
        assert checked["map_name"] == map_name
        if source is prepared:
            assert checked["status"] == "verified" and checked["reason"] is None
            assert checked["unchecked_fields"] == []
            assert len(checked["observed"]) == 9
        else:
            assert checked["status"] == "partial"
            assert checked["stored_parameters"] is None
            assert checked["reason"] == "prepared_source_unavailable"
            assert checked["unchecked_fields"] == [
                "chemistry_sha256",
                "source_coordinates_nm_sha256",
                "scope_sha256",
            ]
            assert len(checked["observed"]) == 6
        for key, value in checked["observed"].items():
            assert model["report"]["identity"][key] == value
        before = puw.get_value(source.structures.get_coordinates(), to_unit="nm")
        after = puw.get_value(
            result["molecular_system"].structures.get_coordinates(), to_unit="nm"
        )
        fixed = np.arange(source.topology.n_atoms) != atom
        np.testing.assert_array_equal(after[:, fixed], before[:, fixed])
        assert not np.array_equal(after[:, atom], before[:, atom])


def test_upstream_carrier_cannot_hide_a_moved_generated_atom(hydrogenated):
    heavy, _, hydrogen, model = hydrogenated
    xyz = puw.get_value(model["coordinates"], to_unit="nm").copy()
    particle = model["report"]["atom_map"]["source_to_output_atom_indices"][hydrogen]
    xyz[0, particle, 0] += 0.01
    model["coordinates"] = puw.quantity(xyz, "nm")
    with pytest.raises(StructuralInconsistencyError, match="changed_coordinates_nm"):
        msm.molecular_mechanics.potential_energy_minimization(
            heavy,
            mobile_selection=[0],
            prepared_model=model,
            max_iterations=1,
            platform="Reference",
        )


def test_upstream_carrier_rejects_conflicting_export_state(hydrogenated):
    heavy, _, _, model = hydrogenated
    model["report"]["chemical_state_index"] += 1
    with pytest.raises(StructuralInconsistencyError, match="invalid_export_scope"):
        msm.molecular_mechanics.potential_energy_minimization(
            heavy,
            mobile_selection=[0],
            prepared_model=model,
            max_iterations=1,
            platform="Reference",
        )


def test_local_verification_records_its_actual_scope(
    hydrogenated, monkeypatch, tmp_path
):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "journal"))
    heavy, prepared, _, model = hydrogenated
    for source in (prepared, heavy):
        result, view = msm.molecular_mechanics.potential_energy_minimization(
            source,
            mobile_selection=[0],
            prepared_model=model,
            max_iterations=1,
            platform="Reference",
            return_report=True,
            return_recorda=True,
        )
        report = result["report"]
        assert recorda.inspect_operation(view.journal_path, view.operation_id) == view
        outputs = view.operations[0]["outputs"]
        assert outputs["parameterization_check"] == report["parameterization_check"]
        assert "parameterization_verification" not in outputs
        assert (
            outputs["local_model"]["system_sha256"]
            == model["report"]["identity"]["system_sha256"]
        )
        report["parameterization"]["identity"].clear()
        assert (
            msm.third_party.openmm.verify_parameterized_system(prepared, model)[
                "status"
            ]
            == "verified"
        )


def test_legacy_map_without_identity_does_not_claim_verification(alanine_molsys):
    model = msm.third_party.openmm.build_parameterized_system(
        alanine_molsys, {}, constraints=None, rigid_water=False
    )
    del model["report"]["identity"]
    result = msm.molecular_mechanics.potential_energy_minimization(
        alanine_molsys,
        mobile_selection=[0],
        prepared_model=model,
        max_iterations=1,
        platform="Reference",
        return_report=True,
    )
    check = result["report"]["parameterization_check"]
    assert check["status"] == "unevaluated" and check["reason"] == "missing_identity"
    assert check["observed"] == {} and len(check["unchecked_fields"]) == 9


def test_local_model_refuses_two_different_maps_for_the_same_input():
    source = msm.extract(msm.build.build_peptide("Ala"), selection=[0, 1, 2, 3])
    start = np.array([[2.0, 1.0, 0.2], [0, 3, 1], [2.0, 1.0, 0.2], [1, 2, 0]])
    source.structures.set_coordinates(value=puw.quantity(start[None], "nm"))
    model = _quartic_model(source, start)
    model["report"]["source_atom_map"] = {
        **model["report"]["atom_map"],
        "source_to_output_atom_indices": np.arange(4),
        "output_to_source_atom_indices": np.arange(4),
    }

    with pytest.raises(StructuralInconsistencyError, match="conflicting maps"):
        msm.molecular_mechanics.potential_energy_minimization(
            source,
            mobile_selection=[0],
            prepared_model=model,
            in_place=True,
            max_iterations=1,
            platform="Reference",
        )
    np.testing.assert_array_equal(
        puw.get_value(source.structures.get_coordinates(), to_unit="nm")[0], start
    )


@pytest.mark.parametrize("method", ["L-BFGS", "FIRE"])
@pytest.mark.parametrize(
    "change", ["system", "chemistry", "recipe", "identity", "topology"]
)
def test_reject_changed_construction_before_local_minimization(
    alanine_molsys, method, change, monkeypatch
):
    source = alanine_molsys.copy()
    model = msm.third_party.openmm.build_parameterized_system(
        source, {}, constraints=None, rigid_water=False
    )
    if change == "system":
        model["system"].setParticleMass(0, 2.5)
    elif change == "chemistry":
        source.chemical_states.remove_bonds([0])
    elif change == "recipe":
        model["report"]["forcefield"] = "other"
    elif change == "topology":
        next(model["topology"].residues()).name = "other"
    else:
        model["report"]["identity"] = {}
    verification = msm.third_party.openmm.verify_parameterized_system(source, model)
    assert verification["status"] != "verified"
    before = puw.get_value(source.structures.coordinates, to_unit="nm").copy()

    def forbid(*args, **kwargs):
        pytest.fail("Changed construction reached the working System.")

    monkeypatch.setattr(
        msm.third_party.openmm, "build_system_with_fixed_particles", forbid
    )
    with pytest.raises(StructuralInconsistencyError, match=verification["reason"]):
        msm.molecular_mechanics.potential_energy_minimization(
            source,
            method=method,
            mobile_selection=[0],
            prepared_model=model,
            in_place=True,
            return_report=True,
            max_iterations=1,
            platform="Reference",
        )
    np.testing.assert_array_equal(
        puw.get_value(source.structures.coordinates, to_unit="nm"), before
    )
