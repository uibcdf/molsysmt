"""Check a SMIRNOFF potential with a solute between two site-bearing waters."""

from itertools import combinations

import numpy as np
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import StructuralInconsistencyError
from tests.third_party._particle_checks import _measure, _transport
from tests.third_party.openff.test_water_sites import (
    MODELS,
    OPC,
    TIP4P_EW,
    TIP5P,
    _literal,
    _members,
    _poses,
)
from tests.third_party.test_openff_interchange import (
    _methanol_input,
    _methanol_reference,
)

toolkit = pytest.importorskip("openff.toolkit")
unit = pytest.importorskip("openff.units").unit
read = msm.third_party.openff.get_particle_parameters
ORDER = np.array([5, 10, 1, 2, 11, 4, 7, 3, 6, 8, 9, 0])


def _mixture(data, *, preset_water=False):
    from openff.interchange.warnings import PresetChargesAndVirtualSitesWarning

    files = ["openff-2.3.0.offxml", data.name]
    if not set(files).issubset(toolkit.get_available_force_fields()):
        pytest.skip(f"Missing optional force fields for {data.name}.")
    solute, charges, poses = _methanol_input()
    solute.partial_charges = charges * unit.elementary_charge
    water = toolkit.Molecule.from_smiles("O")
    presets = [solute]
    if preset_water:
        water.partial_charges = np.zeros(3) * unit.elementary_charge
        presets.append(water)
    topology = toolkit.Topology.from_molecules([water, solute, water])
    ff = toolkit.ForceField(*files)
    with pytest.warns(PresetChargesAndVirtualSitesWarning):
        model = ff.create_interchange(topology, charge_from_molecules=presets)
    native = msm.permute_atoms(msm.convert(topology), ORDER)
    return native, model, charges, poses


@pytest.fixture(scope="module", params=MODELS, ids=[m.name for m in MODELS])
def mixture(request):
    return request.param, *_mixture(request.param)


def test_preset_solute_charges_and_water_site_increments(mixture):
    data, molsys, model, charges, _ = mixture
    table, report = read(molsys, model, atom_to_particle=ORDER, return_report=True)
    assert report["charge_source"] == "preset_and_library_charges_with_site_increments"
    assert report["n_preset_charge_atoms"] == report["n_library_charge_atoms"] == 6
    assert report["working_partial_charges"]["n_compared"] == 6
    assert report["working_partial_charges"]["n_different"] == 0
    assert report["n_harmonic_bonds"] == report["n_harmonic_angles"] == 9
    assert report["n_constrained_harmonic_bonds"] == 8
    assert report["n_constrained_harmonic_angles"] == 2
    assert report["n_distance_constraints"] == 10
    assert report["n_periodic_torsions"] == 3
    assert msm.get(molsys, n_bonds=True) == 9
    assert molsys.molecular_mechanics.n_particles is None

    n = 2 if data.tilt else 1
    assert report["n_particles"] == 12 + 2 * n
    value = msm.pyunitwizard.get_value
    q = value(table["charge"], to_unit="elementary_charge")
    np.testing.assert_array_equal(q[3:9], charges)
    np.testing.assert_allclose(
        q[[0, 1, 2, 9, 10, 11]],
        [0, data.h_charge, data.h_charge] * 2,
        rtol=0,
        atol=1e-15,
    )
    np.testing.assert_allclose(q[12:], -2 * data.h_charge / n, rtol=0, atol=1e-15)

    first = [0, 1, 2, *range(12, 12 + n)]
    second = [9, 10, 11, *range(12 + n, 12 + 2 * n)]
    excluded = set(combinations(first, 2)) | set(combinations(second, 2))
    exceptions = table["exceptions"]
    pairs = list(map(tuple, exceptions["particle_pairs"]))
    assert set(pairs) == excluded | set(combinations(range(3, 9), 2))
    products = value(exceptions["charge_product"], to_unit="elementary_charge**2")
    epsilon = value(exceptions["epsilon"], to_unit="kJ/mol")
    scaled = {(3, 4), (4, 6), (4, 8)}
    for k, (i, j) in enumerate(pairs):
        if (i, j) in scaled:
            assert products[k] == pytest.approx(0.8333333333 * q[i] * q[j], rel=1e-13)
            expected = 4.184 * 0.5 * np.sqrt(0.01891997418601 * 1.232058709465e-5)
            assert epsilon[k] == pytest.approx(expected, rel=1e-13)
        else:
            assert epsilon[k] == products[k] == 0


def _cross_energy(data, methanol, charges, waters, *, per_water=False):
    """Evaluate every solute-water pair using the literal OFFXML values."""
    # Methanol n3, n12, n16 and n19. Convert Rmin/2 from angstroms to nm.
    radii = np.array([1.435967812686, 0.2991902460601, 1.901434475347, 1.697006198763])
    depth = np.array(
        [0.01891997418601, 1.232058709465e-5, 0.1205698919337, 0.1353608645661]
    )
    types = [0, 1, 2, 0, 3, 0]
    rmin = radii[types] / 10 + data.sigma * 2 ** (1 / 6) / 2
    epsilon = np.sqrt(depth[types] * 4.184 * data.epsilon)
    distances = np.linalg.norm(methanol[:, None] - waters[None, :], axis=-1)
    z = (rmin[:, None] / distances[:, [0, 3]]) ** 6
    lj = np.sum(epsilon[:, None] * z * (z - 2), axis=0)
    sites = len(waters) - 6
    q = [0.0, data.h_charge, data.h_charge] * 2 + [-4 * data.h_charge / sites] * sites
    coulomb = 1.602176634e-19**2 * 6.02214076e23 * 1e6 / (4 * np.pi * 8.8541878128e-12)
    terms = coulomb * np.outer(charges, q) / distances
    if per_water:
        return lj + [terms[:, members].sum() for members in _members(data)]
    return lj.sum() + terms.sum()


def _water_bonded(data):
    """Include the assigned stretches and bend on one constrained water."""
    angle = 2 * np.arcsin(data.hh / (2 * data.oh))
    stretch = 1141.303841414 * (10 * data.oh - 0.9711625418245) ** 2
    bend = 208.3323698809 * (angle - np.deg2rad(108.6776125931)) ** 2 / 2
    return 4.184 * (stretch + bend)


def test_combined_potential_after_transport(mixture, tmp_path):
    pytest.importorskip("openmm")
    data, molsys, model, charges, poses = mixture
    table = read(molsys, model, atom_to_particle=ORDER)
    saved = _transport(molsys, table, tmp_path)
    reference = model.to_openmm_system(
        combine_nonbonded_forces=True, add_constrained_forces=True
    )
    rebuilt = msm.third_party.openmm.build_system_from_particle_parameters(
        saved, non_bonded_method="no cutoff"
    )
    assert reference.getNumConstraints() == rebuilt.getNumConstraints() == 10
    for i in range(10):
        assert reference.getConstraintParameters(i) == rebuilt.getConstraintParameters(
            i
        )

    parents = saved["atom_to_particle"]
    np.testing.assert_array_equal(parents, ORDER)
    raw = np.zeros((len(poses), rebuilt.getNumParticles(), 3))
    expected = []
    for i, (solute, waters) in enumerate(zip(poses, _poses(data), strict=True)):
        solute = solute + [0.03, -0.36, 0.1]
        atoms = np.vstack([waters[:3], solute, waters[3:]])
        raw[i, parents] = atoms[ORDER]
        sites, water_energy = _literal(data, waters)
        solute_energy, _ = _methanol_reference(solute, charges)
        expected.append(
            solute_energy
            + water_energy
            + 2 * _water_bonded(data)
            + _cross_energy(data, solute, charges, sites)
        )

    energy, forces, gradient = _measure(
        reference, raw, finite_difference=True, parents=parents
    )
    actual, mapped, _ = _measure(rebuilt, raw, parents=parents)
    np.testing.assert_allclose(actual, expected, atol=1e-10, rtol=0)
    np.testing.assert_allclose(actual, energy, atol=1e-10, rtol=0)
    np.testing.assert_allclose(mapped, forces, atol=1e-9, rtol=0)
    np.testing.assert_allclose(
        mapped[:, parents], -gradient[:, parents], atol=1e-5, rtol=0
    )


def test_combined_force_field_changes_the_energy_of_one_rigid_opc_water():
    pytest.importorskip("openmm")
    files = ["openff-2.3.0.offxml", OPC.name]
    if not set(files).issubset(toolkit.get_available_force_fields()):
        pytest.skip("Missing optional OPC or solute force field.")
    water = toolkit.Molecule.from_smiles("O")
    model = toolkit.ForceField(*files).create_interchange(water.to_topology())
    parents = np.arange(3)
    table, report = read(
        msm.convert(water), model, atom_to_particle=parents, return_report=True
    )
    assert report["n_preset_charge_atoms"] == 0
    assert report["n_library_charge_atoms"] == 3
    assert report["n_constrained_harmonic_bonds"] == 2
    assert report["n_constrained_harmonic_angles"] == 1
    raw = np.zeros((1, 4, 3))
    raw[0, :3] = _poses(OPC)[0, :3]
    default = model.to_openmm_system(combine_nonbonded_forces=True)
    rebuilt = msm.third_party.openmm.build_system_from_particle_parameters(
        table, non_bonded_method="no cutoff"
    )
    omitted, _, _ = _measure(default, raw, parents=parents)
    assigned, _, _ = _measure(rebuilt, raw, parents=parents)
    np.testing.assert_array_equal(omitted, 0)
    np.testing.assert_allclose(assigned, _water_bonded(OPC), atol=1e-10, rtol=0)
    assert assigned[0] == pytest.approx(49.9707233934, abs=1e-10, rel=0)


def test_mixture_recorda_evidence():
    recorda = pytest.importorskip("recorda")
    molsys, model, _, _ = _mixture(TIP5P)
    (_, report), view = read(
        molsys, model, atom_to_particle=ORDER, return_report=True, return_recorda=True
    )
    journal = recorda.inspect_operation(view.journal_path, view.operation_id)
    operation = next(op for op in journal.operations if op["id"] == view.operation_id)
    assert operation["outputs"]["particle_transfer"] == report
    assert report["n_virtual_sites"] == 4
    assert report["n_exceptions"] == 35
    assert report["n_library_charge_atoms"] == report["n_preset_charge_atoms"] == 6


@pytest.mark.parametrize(
    "invalid",
    [
        "preset_water",
        "library_solute",
        "no_valence",
        "missing_angle",
        "missing_bond",
        "missing_torsion",
        "linked_water",
        "missing_water",
    ],
)
def test_reject_unsupported_combinations(invalid):
    molsys, model, _, _ = _mixture(TIP4P_EW, preset_water=invalid == "preset_water")
    if invalid == "library_solute":
        electrostatics = model["Electrostatics"]
        key = next(k for k in electrostatics.key_map if k.atom_indices == (3,))
        original = electrostatics.key_map[key]
        library = original.model_copy(update={"associated_handler": "LibraryCharges"})
        electrostatics.key_map[key] = library
        electrostatics.potentials[library] = electrostatics.potentials[original]
    elif invalid == "no_valence":
        for name in ("Bonds", "Angles", "ProperTorsions", "ImproperTorsions"):
            del model.collections[name]
    elif invalid == "missing_angle":
        del model.collections["Angles"]
    elif invalid == "missing_bond":
        bonds = model["Bonds"].key_map
        del bonds[next(k for k in bonds if 5 in k.atom_indices)]
    elif invalid == "missing_torsion":
        model["ProperTorsions"].key_map.popitem()
    elif invalid == "linked_water":
        distances = model["Constraints"].key_map
        key = next(iter(distances))
        distances[key.model_copy(update={"atom_indices": (2, 3)})] = distances[key]
    elif invalid == "missing_water":
        sites = model["VirtualSites"]
        key, _ = sites.key_map.popitem()
        del sites.virtual_site_key_topology_index_map[key]
    with pytest.raises(StructuralInconsistencyError) as exc:
        read(molsys, model, atom_to_particle=ORDER)
    assert exc.value.extra["openff_transfer"]["reason"] == "invalid_assignment"
    assert molsys.molecular_mechanics.n_particles is None


def test_native_queries_on_interleaved_solute_and_water(mixture, tmp_path):
    pytest.importorskip("openmm")
    from molsysmt._private.smonitor import UnusedMechanicalParametersWarning
    from molsysmt.native import Structures

    data, source, model, charges, poses = mixture
    molsys = source.copy()
    table = read(molsys, model, atom_to_particle=ORDER)
    waters = _poses(data)
    atoms = np.concatenate(
        [waters[:, :3], poses + [0.03, -0.36, 0.10], waters[:, 3:]], axis=1
    )
    molsys.structures = Structures(
        coordinates=msm.pyunitwizard.quantity(atoms[:, ORDER], "nm")
    )
    msm.set(molsys, structure_chemical_state_index=[0, 0], particle_parameters=table)
    index = molsys.save_mechanical_parameters()
    msm.set(molsys, particle_parameters=None)
    path = tmp_path / "poses.h5msm"
    msm.convert(molsys, to_form=path)
    reopened = msm.h5msm.read(path)
    reference = model.to_openmm_system(
        combine_nonbonded_forces=True, add_constrained_forces=True
    )
    raw = np.zeros((len(poses), reference.getNumParticles(), 3))
    raw[:, :12] = atoms
    expected, forces, _ = _measure(reference, raw, parents=np.arange(12))
    value = msm.pyunitwizard.get_value
    options = dict(platform="Reference", non_bonded_method="no cutoff")
    for kwargs in (dict(particle_parameters=table), dict(parameter_set_index=index)):
        with pytest.warns(UnusedMechanicalParametersWarning, match="partial_charge"):
            actual = msm.molecular_mechanics.get_forces(
                reopened, structure_indices=[1, 0], **kwargs, **options
            )
        np.testing.assert_allclose(
            value(actual, to_unit="kJ/mol/nm"), forces[::-1, ORDER], atol=1e-9, rtol=0
        )
        for i, e in enumerate(expected):
            pose = msm.extract(reopened, structure_indices=i)
            with pytest.warns(
                UnusedMechanicalParametersWarning, match="partial_charge"
            ):
                observed = msm.molecular_mechanics.get_potential_energy(
                    pose, **kwargs, **options
                )
            assert value(observed, to_unit="kJ/mol") == pytest.approx(
                e, abs=1e-10, rel=0
            )
            sites, _ = _literal(data, waters[i])
            expected_cross = _cross_energy(
                data, atoms[i, 3:9], charges, sites, per_water=True
            )
            with pytest.warns(
                UnusedMechanicalParametersWarning, match="partial_charge"
            ):
                matrix = msm.molecular_mechanics.get_non_bonded_potential_energy(
                    pose,
                    "molecule_index==1",
                    "all in molecules of molecule_index in [0,2]",
                    **kwargs,
                    **options,
                )
            np.testing.assert_allclose(
                value(matrix, to_unit="kJ/mol"),
                expected_cross[None],
                atol=1e-10,
                rtol=0,
            )
            with pytest.warns(
                UnusedMechanicalParametersWarning, match="partial_charge"
            ):
                report = msm.molecular_mechanics.get_non_bonded_partition_energies(
                    pose,
                    msm.select(pose, "molecule_index==1"),
                    msm.select(pose, "all in molecules of molecule_index in [0,2]"),
                    return_cell_coverage=True,
                    **kwargs,
                    non_bonded_method="no cutoff",
                )
            assert report["n_atom_pairs"] == 36
            assert report["cell_coverage"]["n_evaluated"] == [
                [30 if data.tilt else 24] * 2
            ]
            np.testing.assert_allclose(
                report["energies"]["total_kj_mol"],
                expected_cross[None],
                atol=1e-10,
                rtol=0,
            )
    assert reopened.molecular_mechanics.n_particles is None
