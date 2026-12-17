"""Qualify the water-template geometry, retained domains and persisted evidence."""

import h5py
import numpy as np
import pandas as pd
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import (
    ArgumentChoiceError,
    ArgumentError,
    StructuralAttributeDropWarning,
    StructuralInconsistencyError,
)

openmm = pytest.importorskip("openmm")
app = pytest.importorskip("openmm.app")
unit = openmm.unit

WATER = np.array([[0.3, 0.4, 0.5], [0.396, 0.4, 0.5], [0.276, 0.492, 0.5]])


def _water_input(with_ligand=False):
    topology = app.Topology()
    chain = topology.addChain(id="W")
    water = topology.addResidue("HOH", chain, id="water-9")
    atoms = [
        topology.addAtom(name, element, water, id=identifier)
        for name, element, identifier in [
            ("OW", app.element.oxygen, "17"),
            ("HW1", app.element.hydrogen, "18"),
            ("HW2", app.element.hydrogen, "19"),
        ]
    ]
    topology.addBond(atoms[0], atoms[1], order=1)
    topology.addBond(atoms[0], atoms[2], order=1)
    xyz = WATER.copy()
    if with_ligand:
        ligand = topology.addResidue("LIG", topology.addChain(id="S"), id="ligand-5")
        topology.addAtom("C1", app.element.carbon, ligand, id="C-x", formalCharge=1)
        xyz = np.vstack((xyz, [0.6, 0.5, 0.4]))
    return app.Modeller(topology, unit.Quantity(xyz, unit.nanometer))


def _positions(system):
    return puw.get_value(system.structures.coordinates, to_unit="nm")


def _tip5p_positions(xyz):
    first, second = xyz[1:] - xyz[0]
    bisector = (first + second) / np.linalg.norm(first + second)
    normal = np.cross(first, second)
    normal /= np.linalg.norm(normal)
    base = xyz[0] - 0.04041512765608711 * bisector
    return base + np.array([[1], [-1]]) * 0.057154330164408206 * normal


@pytest.mark.parametrize(
    "forcefield, model, names, site_class",
    [
        ("AMBER14", "TIP4P-EW", ["M"], openmm.ThreeParticleAverageSite),
        ("CHARMM36", "TIP5P", ["LP1", "LP2"], openmm.LocalCoordinatesSite),
    ],
)
@pytest.mark.parametrize("standard_units", [["nm", "ps"], ["pm", "fs"]])
def test_prepares_and_recovers_the_actual_engine_sites(
    tmp_path, forcefield, model, names, site_class, standard_units
):
    source = _water_input()
    with puw.context(standard_units=standard_units):
        result = msm.build.add_missing_virtual_sites(
            source, model, forcefield=forcefield, return_report=True
        )
        output, report = result["molecular_system"], result["report"]
        generated = report["generated_output_atom_indices"]
        assert output.topology.atoms.iloc[generated].atom_name.tolist() == names
        assert output.topology.atoms.iloc[generated].atom_type.isna().all()
        assert (
            output.chemical_states._get_component_indices().iloc[generated].isna().all()
        )
        assert output.chemical_states._get_chemical_state_bonds().shape[0] == 2
        assert report["atom_map"]["introduced_bond_atom_pairs"].shape == (0, 2)
        np.testing.assert_array_equal(
            report["atom_map"]["source_to_output_atom_indices"], [0, 1, 2]
        )
        np.testing.assert_array_equal(
            report["atom_map"]["output_to_source_atom_indices"],
            [0, 1, 2] + [-1] * len(names),
        )
        assert output.topology.atoms.atom_id.iloc[:3].tolist() == ["17", "18", "19"]
        assert source.topology.getNumAtoms() == 3
        np.testing.assert_array_equal(_positions(output)[0, :3], WATER)
        expected = (
            np.array([[0.786646558, 0.106676721, 0.106676721]]) @ WATER
            if model == "TIP4P-EW"
            else _tip5p_positions(WATER)
        )
        np.testing.assert_allclose(
            _positions(output)[0, generated], expected, atol=1e-14, rtol=0
        )

        path = tmp_path / "prepared-water.h5msm"
        msm.h5msm.write(output, path)
        with h5py.File(path, "r") as handle:
            assert handle.attrs["version"] == "1.0"
        restored = msm.convert(path, to_form="molsysmt.MolSys")
        np.testing.assert_array_equal(_positions(restored), _positions(output))
        history = restored.chemical_states.get_preparation_history()
        original_report = history[-1]["report"]
        assert original_report["schema"] == "molsysmt.water_virtual_site_preparation@1"
        assert original_report["software"] == report["software"]
        assert (
            original_report["scientific_attribution"]
            == report["scientific_attribution"]
        )
        np.testing.assert_array_equal(
            original_report["generated_output_atom_indices"], generated
        )
        system = msm.convert(
            restored, to_form="openmm.System", forcefield=forcefield, water_model=model
        )
        assert [
            i for i in range(system.getNumParticles()) if system.isVirtualSite(i)
        ] == generated.tolist()
        for index in generated:
            site = system.getVirtualSite(int(index))
            assert isinstance(site, site_class)
            assert [site.getParticle(i) for i in range(site.getNumParticles())] == [
                0,
                1,
                2,
            ]
            assert system.getParticleMass(int(index)).value_in_unit(unit.dalton) == 0.0

        integrator = openmm.VerletIntegrator(0.001)
        context = openmm.Context(
            system, integrator, openmm.Platform.getPlatformByName("Reference")
        )
        context.setPositions(unit.Quantity(_positions(restored)[0], unit.nanometer))
        context.computeVirtualSites()
        engine_xyz = context.getState(getPositions=True).getPositions(asNumpy=True)
        np.testing.assert_allclose(
            engine_xyz.value_in_unit(unit.nanometer)[generated],
            expected,
            rtol=0,
            atol=1e-14,
        )


def test_mixed_system_preserves_solute_and_selects_the_original_structure(tmp_path):
    source = msm.convert(_water_input(with_ligand=True), to_form="molsysmt.MolSys")
    original = _positions(source)
    source.structures.coordinates = puw.quantity(
        np.concatenate((original, original + 0.2)), "nm"
    )
    source.structures.box = puw.quantity(
        np.repeat(np.eye(3)[None] * 2, 2, axis=0), "nm"
    )
    source.structures.set_time(value=puw.quantity([4.0, 5.0], "ps"))
    source.interactions = {
        "existing": msm.Interactions.from_records(
            [],
            n_atoms=4,
            n_structures=2,
            evaluated_structure_indices=[0, 1],
            method="control",
        )
    }
    path = tmp_path / "mixed.h5msm"
    msm.h5msm.write(source, path)

    with pytest.raises(ArgumentError, match="Select exactly one"):
        msm.build.add_missing_virtual_sites(path, "TIP4P-EW")
    result = msm.build.add_missing_virtual_sites(
        path, "TIP4P-EW", structure_indices=[1], return_report=True
    )
    output, report = result["molecular_system"], result["report"]
    np.testing.assert_array_equal(report["source_structure_indices"], [1])
    np.testing.assert_array_equal(report["evaluated_source_group_indices"], [0])
    np.testing.assert_array_equal(report["generated_source_group_indices"], [0])
    mapping = report["atom_map"]["source_to_output_atom_indices"]
    np.testing.assert_array_equal(mapping, [0, 1, 2, 4])
    np.testing.assert_array_equal(
        _positions(output)[:, mapping], _positions(source)[[1]]
    )
    np.testing.assert_array_equal(
        puw.get_value(output.structures.box, to_unit="nm"),
        puw.get_value(source.structures.box, to_unit="nm")[[1]],
    )
    np.testing.assert_array_equal(
        puw.get_value(output.structures.time, to_unit="ps"), [5.0]
    )
    pd.testing.assert_frame_equal(
        output.topology.groups, source.topology.groups, check_dtype=False
    )
    pd.testing.assert_frame_equal(
        output.topology.chains, source.topology.chains, check_dtype=False
    )
    assert (
        output.chemical_states._get_chemical_state_atom_attribute("formal_charge").iloc[
            4
        ]
        == 1
    )
    assert output.interactions["existing"].evaluated_structure_indices.size == 0
    assert output.interactions["existing"].atom_source_indices.tolist() == [
        0,
        1,
        2,
        -1,
        3,
    ]
    assert source.interactions["existing"].evaluated_structure_indices.tolist() == [
        0,
        1,
    ]


def test_partial_tip5p_placement_retains_compatible_site_and_rejects_stale_geometry():
    prepared = msm.build.add_missing_virtual_sites(
        _water_input(), "TIP5P", forcefield="CHARMM36"
    )
    partial = msm.extract(prepared, selection=[0, 1, 2, 4])
    result = msm.build.add_missing_virtual_sites(
        partial, "TIP5P", forcefield="CHARMM36", return_report=True
    )
    output = result["molecular_system"]
    assert output.topology.atoms.atom_name.tolist() == [
        "OW",
        "HW1",
        "HW2",
        "LP2",
        "LP1",
    ]
    np.testing.assert_array_equal(
        _positions(output), _positions(prepared)[:, [0, 1, 2, 4, 3]]
    )
    assert result["report"]["generated_output_atom_indices"].tolist() == [4]
    with pytest.raises(
        StructuralInconsistencyError, match="template's elementless sites"
    ):
        msm.build.add_missing_virtual_sites(prepared, "TIP4P-EW")

    stale = _positions(partial).copy()
    stale[0, -1, 0] += 0.01
    partial.structures.coordinates = puw.quantity(stale, "nm")
    with pytest.raises(StructuralInconsistencyError, match="does not agree"):
        msm.build.add_missing_virtual_sites(partial, "TIP5P", forcefield="CHARMM36")
    np.testing.assert_array_equal(_positions(partial), stale)


@pytest.mark.parametrize("coverage", ["unavailable", "partial", "complete"])
def test_unbonded_sites_preserve_chemical_connectivity_evidence(coverage):
    source = msm.convert(_water_input(), to_form="molsysmt.MolSys")
    source.chemical_states._resolve_chemical_state().connectivity_completeness = (
        coverage
    )
    prepared = msm.build.add_missing_virtual_sites(source, "TIP4P-EW")
    for system in (source, prepared):
        assert (
            system.chemical_states._resolve_chemical_state().connectivity_completeness
            == coverage
        )


def test_addition_is_explicit_about_losses_and_repeat_preserves_coverage():
    source = msm.convert(_water_input(), to_form="molsysmt.MolSys")
    source.structures.b_factor = np.ones((1, 3))
    source.molecular_mechanics.partial_charge_assignment = {"schema": "future@1"}
    with pytest.raises(StructuralInconsistencyError, match="partial_charge_assignment"):
        msm.build.add_missing_virtual_sites(
            source, "TIP4P-EW", attribute_policy="strict"
        )
    with pytest.warns(StructuralAttributeDropWarning) as captured:
        result = msm.build.add_missing_virtual_sites(
            source, "TIP4P-EW", return_report=True
        )
    assert len(captured) == 2
    output, report = result["molecular_system"], result["report"]
    assert report["atom_map"]["dropped_attributes"] == [
        "b_factor",
        "partial_charge_assignment",
    ]
    assert output.molecular_mechanics.partial_charge_assignment is None
    assert source.molecular_mechanics.partial_charge_assignment == {
        "schema": "future@1"
    }
    assert output.structures.b_factor is None
    np.testing.assert_array_equal(
        puw.get_value(source.structures.b_factor), np.ones((1, 3))
    )

    output.interactions = {
        "control": msm.Interactions.from_records(
            [],
            n_atoms=4,
            n_structures=1,
            evaluated_structure_indices=[0],
            method="control",
        )
    }
    repeated = msm.build.add_missing_virtual_sites(
        output, "TIP4P-EW", return_report=True
    )
    assert repeated["report"]["status"] == "unchanged"
    assert repeated["molecular_system"] is not output
    assert repeated["molecular_system"].interactions[
        "control"
    ].evaluated_structure_indices.tolist() == [0]
    np.testing.assert_array_equal(
        _positions(output), _positions(repeated["molecular_system"])
    )


def test_refuses_missing_bonds_split_periodic_water_and_wrong_model():
    source = msm.convert(_water_input(), to_form="molsysmt.MolSys")
    original_xyz = _positions(source).copy()
    with pytest.raises(ArgumentChoiceError, match="TIP4P-EW"):
        msm.build.add_missing_virtual_sites(source, "TIP3P")
    with pytest.raises(ArgumentError):
        msm.build.add_missing_virtual_sites(
            source, "TIP4P-EW", structure_indices=[True]
        )

    source.structures.box = puw.quantity(np.eye(3)[None], "nm")
    split = original_xyz.copy()
    split[0, 2, 0] += 1.0
    source.structures.coordinates = puw.quantity(split, "nm")
    with pytest.raises(
        StructuralInconsistencyError, match="Water is split across periodic images"
    ):
        msm.build.add_missing_virtual_sites(source, "TIP4P-EW")
    np.testing.assert_array_equal(_positions(source), split)

    source.structures.coordinates = puw.quantity(original_xyz, "nm")
    source.chemical_states._set_chemical_state_bonds(
        source.chemical_states._get_chemical_state_bonds().iloc[:1]
    )
    with pytest.raises(StructuralInconsistencyError, match="two declared O–H bonds"):
        msm.build.add_missing_virtual_sites(source, "TIP4P-EW")


def test_ackredit_attributes_the_executed_provider_and_geometry_definition():
    ackredit = pytest.importorskip("ackredit")
    with ackredit.capture("water-preparation") as capture:
        result = msm.build.add_missing_virtual_sites(
            _water_input(), "TIP4P-EW", return_report=True
        )
    report = result["report"]
    item_ids = {item["id"] for item in report["scientific_attribution"]["items"]}
    assert item_ids == {
        "doi:10.1063/1.1683075",
        f"software:openmm:{report['software']['openmm']}",
    }
    assert {item["id"] for item in capture.attribution.to_dict()["items"]} == item_ids
