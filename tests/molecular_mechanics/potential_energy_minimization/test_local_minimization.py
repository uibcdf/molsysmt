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


def test_mobile_axis_budget_and_exact_fixed_coordinates():
    minimize = msm.molecular_mechanics.potential_energy_minimization
    source = msm.extract(msm.build.build_peptide("Ala"), selection=[0, 1, 2, 3])
    start = np.array([[2.0, 1.0, 0.2], [0, 3, 1], [4, 0, 2], [1, 2, 0]])
    source.structures.set_coordinates(value=puw.quantity(start[None], "nm"))
    model = _quartic_model(source, start)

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


def test_local_model_matches_prepared_and_upstream_atoms_after_hydrogenation(
    alanine_molsys,
):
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
        before = puw.get_value(source.structures.get_coordinates(), to_unit="nm")
        after = puw.get_value(
            result["molecular_system"].structures.get_coordinates(), to_unit="nm"
        )
        fixed = np.arange(source.topology.n_atoms) != atom
        np.testing.assert_array_equal(after[:, fixed], before[:, fixed])
        assert not np.array_equal(after[:, atom], before[:, atom])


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
