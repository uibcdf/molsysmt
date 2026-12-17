"""Check prepared-to-particle correspondence and independently supplied templates."""

from hashlib import sha256
from pathlib import Path

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import UnusedMechanicalParametersWarning

pytest.importorskip("openmm")


def test_181l_with_declared_benzene_template():
    from openmm import CustomNonbondedForce, HarmonicBondForce, NonbondedForce, unit

    from molsysmt.build._openmm_hydrogen_lineage import capture_source, report

    path = msm.systems["T4 lysozyme L99A"]["181l.pdb"]
    observed = msm.convert(
        path, selection="molecule_type=='protein' or group_name=='BNZ'"
    )
    fixed = msm.build.add_missing_terminal_cappings(
        observed,
        attribute_policy={"occupancy": "preserve", "b_factor": "preserve"},
        return_report=True,
    )
    source = fixed["molecular_system"]
    modeller = msm.convert(source, to_form="openmm.Modeller")
    source_keys = capture_source(source, modeller)
    (ligand,) = [group for group in modeller.topology.residues() if group.name == "BNZ"]
    variants = [None] * modeller.topology.getNumResidues()
    # The six deposited carbons each get one explicitly specified hydrogen.
    variants[ligand.index] = [
        (f"H{atom.name[1:]}", atom.name) for atom in ligand.atoms()
    ]
    selected = modeller.addHydrogens(pH=7.4, variants=variants)
    prepared = msm.convert(modeller)
    hydrogen_map = report(
        source,
        prepared,
        modeller,
        source_keys,
        selected,
        7.4,
        placement_policy={
            "method": "openmm_default",
            "random_seed": None,
            "platform_selection": "openmm_default",
        },
    )["atom_map"]
    ligand_atoms = msm.select(prepared, selection="group_name=='BNZ'")
    carbons = msm.select(prepared, selection="group_name=='BNZ' and atom_type=='C'")
    ring_edges = [
        index
        for index, (first, second) in enumerate(
            msm.get(prepared, bonded_atom_pairs=True)
        )
        if first in carbons and second in carbons
    ]
    assert len(ring_edges) == 6
    assert len(ligand_atoms) == 12
    msm.set(prepared, selection=ligand_atoms, formal_charge=[0] * 12)
    msm.set(prepared, selection=carbons, atom_is_aromatic=[True] * 6)
    msm.set(prepared, element="bond", selection=ring_edges, bond_is_aromatic=[True] * 6)

    assemble = msm.third_party.openmm.build_parameterized_system
    result = assemble(
        prepared,
        {ligand.index: "BENZ"},
        forcefield="CHARMM36",
        atom_maps=[fixed["report"], hydrogen_map],
    )
    check = msm.third_party.openmm.verify_parameterized_system(prepared, result)
    assert check["status"] == "verified"
    assert result["report"]["chemical_state_index"] == 0
    assert result["report"]["recipe_files"] == ("charmm36.xml",)
    assert result["report"]["group_templates"] == {ligand.index: "BENZ"}
    assert result["system"].getNumParticles() == prepared.get_n_atoms() == 2615

    mapping = result["report"]["source_atom_map"]
    anchors = msm.select(observed, selection="atom_name=='CA' or group_name=='BNZ'")
    mapped = mapping["source_to_output_atom_indices"][anchors]
    assert len(set(mapped)) == 162 + 6
    np.testing.assert_array_equal(
        puw.get_value(result["coordinates"], to_unit="nm")[:, mapped],
        puw.get_value(observed.structures.coordinates, to_unit="nm")[:, anchors],
    )
    assert (
        np.count_nonzero(mapping["output_to_source_atom_indices"][ligand_atoms] == -1)
        == 6
    )

    forces = result["system"].getForces()
    electrostatics = next(
        force for force in forces if isinstance(force, NonbondedForce)
    )
    vdw = next(force for force in forces if isinstance(force, CustomNonbondedForce))
    bonds = next(force for force in forces if isinstance(force, HarmonicBondForce))
    assert electrostatics.getNumParticles() == vdw.getNumParticles() == 2615
    ligand_bonds = set()
    for index in range(bonds.getNumBonds()):
        first, second, length, _ = bonds.getBondParameters(index)
        if (
            first in carbons
            and second in carbons
            and length.value_in_unit(unit.nanometer) < 0.15
        ):
            ligand_bonds.add(tuple(sorted((first, second))))
    assert ligand_bonds == {
        tuple(msm.get(prepared, bonded_atom_pairs=True)[index]) for index in ring_edges
    }
    constraints = [
        result["system"].getConstraintParameters(index)[:2]
        for index in range(result["system"].getNumConstraints())
    ]
    assert (
        sum(
            first in ligand_atoms and second in ligand_atoms
            for first, second in constraints
        )
        == 6
    )
    context = msm.convert(
        result["system"],
        to_form="openmm.Context",
        coordinates=result["coordinates"],
        platform="Reference",
    )
    energy = context.getState(getEnergy=True).getPotentialEnergy()
    assert np.isfinite(puw.get_value(energy, to_unit="kJ/mol"))

    with pytest.raises(ValueError, match="do not match group indices") as failure:
        assemble(prepared, {ligand.index: "ALA"}, forcefield="CHARMM36")
    assert any("chemical state" in note for note in failure.value.__notes__)


def test_additional_parameters_are_consumed_and_fingerprinted(tmp_path, alanine_molsys):
    from xml.etree import ElementTree

    from openmm import app

    # Reuse the supplied Amber protein parameters under an explicit new template name.
    source = Path(app.__file__).parent / "data/amber14/protein.ff14SB.xml"
    root = ElementTree.parse(source)
    residue = root.find("./Residues/Residue[@name='ALA']")
    residue.set("name", "DECLARED_ALA")
    field = ElementTree.Element("ForceField")
    ElementTree.SubElement(field, "Residues").append(residue)
    parameter_file = tmp_path / "declared.xml"
    ElementTree.ElementTree(field).write(parameter_file, encoding="UTF-8")
    molecule = msm.extract(alanine_molsys, structure_indices=0)
    result = msm.third_party.openmm.build_parameterized_system(
        molecule,
        {1: "DECLARED_ALA"},
        parameter_files=[parameter_file],
    )
    assert result["report"]["parameter_files"] == (
        {
            "filename": parameter_file.name,
            "sha256": sha256(parameter_file.read_bytes()).hexdigest(),
        },
    )


def test_mapped_builder_takes_charges_and_forces_from_the_declared_force_field():
    import openmm
    from openmm import app, unit

    path = msm.systems["trialanine"]["ala3.pdb"]
    source = msm.convert(path)
    n = source.get_n_atoms()
    msm.set(source, partial_charge=np.zeros(n))
    with pytest.warns(UnusedMechanicalParametersWarning, match="partial_charge"):
        model = msm.third_party.openmm.build_parameterized_system(
            source, {}, forcefield="AMBER14", constraints=None, rigid_water=False
        )
    assert model["report"]["unused_stored_parameters"] == ["partial_charge"]
    pdb = app.PDBFile(str(path))
    expected = app.ForceField("amber14-all.xml").createSystem(
        pdb.topology, nonbondedMethod=app.NoCutoff, constraints=None, rigidWater=False
    )

    def evaluate(system, positions):
        (force,) = [
            f for f in system.getForces() if isinstance(f, openmm.NonbondedForce)
        ]
        charges = [
            force.getParticleParameters(i)[0].value_in_unit(unit.elementary_charge)
            for i in range(n)
        ]
        context = openmm.Context(
            system,
            openmm.VerletIntegrator(0.001),
            openmm.Platform.getPlatformByName("Reference"),
        )
        context.setPositions(positions)
        state = context.getState(getEnergy=True, getForces=True)
        return (
            np.asarray(charges),
            state.getPotentialEnergy().value_in_unit(unit.kilojoule_per_mole),
            state.getForces(asNumpy=True).value_in_unit(
                unit.kilojoule_per_mole / unit.nanometer
            ),
        )

    xyz = puw.get_value(model["coordinates"], to_unit="nm")[0]
    observed = evaluate(model["system"], xyz * unit.nanometer)
    reference = evaluate(expected, pdb.positions)
    assert abs(observed[0].sum()) < 1e-10
    assert np.max(np.abs(observed[0])) > 0.5
    for actual, expected in zip(observed, reference, strict=True):
        np.testing.assert_allclose(actual, expected, rtol=1e-10, atol=1e-8)
    np.testing.assert_array_equal(msm.get(source, partial_charge=True), np.zeros(n))
