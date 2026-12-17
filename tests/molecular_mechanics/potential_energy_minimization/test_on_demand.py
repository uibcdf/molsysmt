"""Distinguish a calculation's physical model from the stored native data."""

import h5py
import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import UnusedMechanicalParametersWarning

pytest.importorskip("openmm")
mm = msm.molecular_mechanics


@pytest.fixture
def peptide():
    return msm.convert(msm.systems["trialanine"]["ala3.pdb"], to_form="molsysmt.MolSys")


def _positions(source):
    return puw.get_value(source.structures.coordinates, to_unit="nm").copy()


def _check_empty(source):
    assert not msm.has_attribute(source, "forcefield")
    assert not msm.has_attribute(source, "partial_charge")
    assert not msm.has_attribute(source, "atom_ff_type")
    assert not msm.has_attribute(source, "particle_parameters")
    assert source.molecular_mechanics.n_parameter_sets == 0


@pytest.mark.parametrize("in_place", [False, True])
def test_pdb_minimization_updates_positions_without_storing_parameters(
    peptide, tmp_path, in_place
):
    _check_empty(peptide)
    start = _positions(peptide)
    before = mm.get_potential_energy(peptide, platform="Reference")
    result = mm.potential_energy_minimization(
        peptide, in_place=in_place, platform="Reference", return_report=True
    )
    assert result["report"]["converged"]
    if in_place:
        assert result["molecular_system"] is None
        output = peptide
    else:
        output = result["molecular_system"]
        assert output is not peptide
        np.testing.assert_array_equal(_positions(peptide), start)
    _check_empty(peptide)
    _check_empty(output)
    assert not np.allclose(_positions(output), start)
    after = mm.get_potential_energy(output, platform="Reference")
    assert puw.get_value(after, to_unit="kJ/mol") < puw.get_value(
        before, to_unit="kJ/mol"
    )

    path = tmp_path / "minimized.h5msm"
    msm.h5msm.write(output, path)
    with h5py.File(path) as handle:
        assert "molecular_mechanics" not in handle
    reopened = msm.h5msm.read(path)
    _check_empty(reopened)
    np.testing.assert_allclose(_positions(reopened), _positions(output))


def test_recorda_observes_the_compiled_model_without_installing_it(
    peptide, tmp_path, monkeypatch
):
    pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "journal"))
    recipe = mm.get_model_recipe(peptide)
    assert recipe["requested"]["forcefield"]["origin"] == "molsysmt_default"
    output, receipt = mm.potential_energy_minimization(
        peptide, platform="Reference", max_iterations=2, return_recorda=True
    )
    (model,) = (
        leg["openmm_parameterization"]
        for operation in receipt.operations
        for leg in operation["outputs"].get("conversion_path", [])
        if "openmm_parameterization" in leg
    )
    assert model["forcefield"] == recipe["requested"]["forcefield"]["value"]
    assert model["n_particles"] == peptide.get_n_atoms()
    assert model["n_constraints"] == recipe["effective"]["n_constraints"] > 0
    _check_empty(peptide)
    _check_empty(output)


def test_mapped_recipe_uses_charmm_without_replacing_saved_amber_request(
    peptide, tmp_path
):
    import openmm
    from openmm import app, unit

    msm.set(peptide, forcefield="AMBER14")
    peptide.save_mechanical_parameters()
    original = _positions(peptide)
    result = mm.potential_energy_minimization(
        peptide,
        mobile_selection="all",
        recipe={"forcefield": "CHARMM36", "constraints": None},
        platform="Reference",
        max_iterations=5,
        return_report=True,
    )
    report = result["report"]
    assert report["parameterization"]["forcefield"] == "CHARMM36"

    # Calculate the starting energy from the PDB independently of MolSysMT.
    pdb = app.PDBFile(str(msm.systems["trialanine"]["ala3.pdb"]))
    system = app.ForceField("charmm36.xml").createSystem(
        pdb.topology, nonbondedMethod=app.NoCutoff, constraints=None, rigidWater=False
    )
    context = openmm.Context(
        system,
        openmm.VerletIntegrator(0.001),
        openmm.Platform.getPlatformByName("Reference"),
    )
    context.setPositions(pdb.positions)
    energy = context.getState(getEnergy=True).getPotentialEnergy()
    assert puw.get_value(report["initial_energy"], to_unit="kJ/mol") == pytest.approx(
        energy.value_in_unit(unit.kilojoule_per_mole), abs=1e-8
    )
    np.testing.assert_array_equal(_positions(peptide), original)
    output = result["molecular_system"]
    assert not np.allclose(_positions(output), original)
    path = tmp_path / "stored-request.h5msm"
    msm.h5msm.write(output, path)
    for item in (peptide, output, msm.h5msm.read(path)):
        assert msm.get(item, forcefield=True) == "AMBER14"
        assert item.molecular_mechanics.n_parameter_sets == 1
        assert item.get_mechanical_parameters().forcefield == "AMBER14"
        assert not msm.has_attribute(item, "particle_parameters")


@pytest.mark.parametrize("constraints,count", [(None, 0), ("hbonds", 17)])
def test_same_trialanine_model_gives_same_energy_and_forces_before_minimization(
    peptide, constraints, count
):
    import openmm
    from openmm import unit

    # Compare the two constructors at identical positions before either
    # optimizer can move atoms or project them onto the constraints.
    controls = dict(forcefield="AMBER14", water_model="TIP3P", constraints=constraints)
    ordinary = msm.convert(
        peptide, to_form="openmm.Context", platform="Reference", **controls
    )
    prepared = msm.third_party.openmm.build_parameterized_system(
        peptide, {}, rigid_water=False, **controls
    )
    mapped = openmm.Context(
        prepared["system"],
        openmm.VerletIntegrator(0.001),
        openmm.Platform.getPlatformByName("Reference"),
    )
    mapped.setPositions(_positions(peptide)[0] * unit.nanometer)
    assert (
        ordinary.getSystem().getNumConstraints()
        == mapped.getSystem().getNumConstraints()
        == count
    )
    for operation, units in (
        (mm.get_potential_energy, "kJ/mol"),
        (mm.get_forces, "kJ/(mol*nm)"),
    ):
        np.testing.assert_allclose(
            puw.get_value(operation(ordinary), to_unit=units),
            puw.get_value(operation(mapped), to_unit=units),
            rtol=1e-10,
            atol=1e-8,
        )
    _check_empty(peptide)


@pytest.mark.parametrize("method", ["L-BFGS", "FIRE"])
def test_explicit_recipe_keeps_conflicting_assignments_and_saved_set(
    peptide, method, tmp_path
):
    n = peptide.get_n_atoms()
    start = _positions(peptide)
    recipe = dict(forcefield="AMBER14", constraints=None, rigid_water=False)
    options = dict(
        method=method,
        mobile_selection="all",
        recipe=recipe,
        platform="Reference",
        max_iterations=3,
        return_report=True,
    )
    msm.set(peptide, water_model="TIP3P")
    reference = mm.potential_energy_minimization(peptide, **options)
    msm.set(
        peptide,
        forcefield="CHARMM36",
        partial_charge=np.zeros(n),
        atom_ff_type=["CT"] * n,
    )
    peptide.save_mechanical_parameters()
    msm.set(peptide, selection=[0, 1], partial_charge=[0.4, -0.4])
    before = msm.get(peptide, partial_charge=True)
    with pytest.warns(
        UnusedMechanicalParametersWarning, match="partial_charge.*atom_ff_type"
    ) as warnings:
        result = mm.potential_energy_minimization(peptide, **options)
    assert len(warnings) == 1
    report = result["report"]
    choice = report["model_selection"]
    assert choice["source"] == "recipe"
    assert choice["control_origins"]["forcefield"] == "recipe"
    assert choice["control_origins"]["water_model"] == "stored"
    assert choice["unused_stored_parameters"] == ["partial_charge", "atom_ff_type"]
    assert warnings[0].message.extra["fields"] == choice["unused_stored_parameters"]
    assert report["parameterization"]["forcefield"] == "AMBER14"
    assert report["parameterization"]["water_model"] == "TIP3P"
    assert report["initial_energy"] == reference["report"]["initial_energy"]
    output = result["molecular_system"]
    np.testing.assert_array_equal(
        _positions(output), _positions(reference["molecular_system"])
    )
    np.testing.assert_array_equal(_positions(peptide), start)
    assert not np.array_equal(start, _positions(output))
    path = tmp_path / "charge.h5msm"
    msm.h5msm.write(output, path)
    for target in (peptide, output, msm.h5msm.read(path)):
        np.testing.assert_array_equal(msm.get(target, partial_charge=True), before)
        np.testing.assert_array_equal(msm.get(target, atom_ff_type=True), ["CT"] * n)
        assert msm.get(target, forcefield=True) == "CHARMM36"
        assert not msm.has_attribute(target, "constraints")
        assert not msm.has_attribute(target, "particle_parameters")
        assert target.molecular_mechanics.n_parameter_sets == 1
        np.testing.assert_array_equal(
            target.get_mechanical_parameters().partial_charge, np.zeros(n)
        )


@pytest.mark.parametrize(
    "mode", ["ordinary", "automatic_fire", "explicit_charge", "unsupported_setting"]
)
def test_recipe_exception_does_not_hide_a_requested_override(peptide, mode):
    charges = np.zeros(peptide.get_n_atoms())
    msm.set(peptide, partial_charge=charges)
    before = _positions(peptide)
    options = {}
    expected = ["partial_charge"]
    if mode == "automatic_fire":
        options["method"] = "FIRE"
    elif mode in ("explicit_charge", "unsupported_setting"):
        recipe = dict(forcefield="AMBER14")
        options.update(mobile_selection="all", recipe=recipe)
        if mode == "explicit_charge":
            recipe["partial_charge"] = charges
        else:
            msm.set(peptide, solute_dielectric=2.0)
            expected = ["solute_dielectric"]
    with pytest.raises(msm.UnsupportedMechanicalControlError) as exc:
        mm.potential_energy_minimization(
            peptide, platform="Reference", max_iterations=1, in_place=True, **options
        )
    assert exc.value.extra["arguments"] == expected
    np.testing.assert_array_equal(_positions(peptide), before)


def test_unused_parameters_are_visible_without_report_and_before_motion(peptide):
    import warnings

    msm.set(peptide, partial_charge=np.zeros(peptide.get_n_atoms()))
    before = _positions(peptide)
    options = dict(
        mobile_selection="all",
        recipe=dict(forcefield="AMBER14"),
        platform="Reference",
        max_iterations=1,
        in_place=True,
    )
    with warnings.catch_warnings():
        warnings.simplefilter("error", UnusedMechanicalParametersWarning)
        with pytest.raises(UnusedMechanicalParametersWarning, match="partial_charge"):
            mm.potential_energy_minimization(peptide, **options)
    np.testing.assert_array_equal(_positions(peptide), before)
    with pytest.warns(UnusedMechanicalParametersWarning, match="partial_charge"):
        assert mm.potential_energy_minimization(peptide, **options) is None
    assert not np.array_equal(_positions(peptide), before)
