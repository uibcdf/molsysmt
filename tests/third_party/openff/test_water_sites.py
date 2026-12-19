"""Check SMIRNOFF water sites against the OFFXML data and two OpenMM routes."""

from itertools import combinations, product
from typing import NamedTuple

import numpy as np
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError
from tests.third_party._particle_checks import _measure, _transport

pytest.importorskip("openff.interchange", minversion="0.5.5")
toolkit = pytest.importorskip("openff.toolkit")
unit = pytest.importorskip("openff.units").unit
read = msm.third_party.openff.get_particle_parameters
value = msm.pyunitwizard.get_value


_COULOMB = 1.602176634e-19**2 * 6.02214076e23 * 1e6 / (4 * np.pi * 8.8541878128e-12)


class Water(NamedTuple):
    """Literal force field data in nm, kJ/mol, elementary charge and degrees."""

    name: str
    h_charge: float
    sigma: float
    epsilon: float
    offset: float
    tilt: float = 0.0
    oh: float = 0.09572
    hh: float = 0.15139006545247014


TIP4P_EW = Water("tip4p_ew-1.0.0.offxml", 0.52422, 0.316435, 0.680946, 0.0125)
TIP4P_FB = Water(
    "tip4p_fb-1.0.1.offxml",
    0.5258681106763,
    0.3165552430462,
    0.7492790213533,
    0.010527445756662016,
)
OPC = Water(
    "opc-1.0.2.offxml",
    0.679142,
    2 * 0.1777167268 / 2 ** (1 / 6),
    0.212800813 * 4.184,
    0.015939833,
    oh=0.087243313,
    hh=0.13712051,
)
TIP5P = Water(
    "tip5p-1.0.0.offxml", 0.241, 0.312, 0.16 * 4.184, -0.07, 54.735, hh=0.15139006545
)
MODELS = [TIP4P_EW, TIP4P_FB, OPC, TIP5P]
ORDER = np.array([3, 0, 4, 1, 5, 2])


def _pair(data, *, oxygen_first=True):
    if data.name not in toolkit.get_available_force_fields():
        pytest.skip(f"Missing optional force field {data.name}.")
    water = (
        toolkit.Molecule.from_smiles("O")
        if oxygen_first
        else toolkit.Molecule.from_mapped_smiles("[H:1][O:2][H:3]")
    )
    topology = toolkit.Topology.from_molecules([water, water])
    model = toolkit.ForceField(data.name).create_interchange(topology)
    return msm.permute_atoms(msm.convert(topology), ORDER), model


@pytest.fixture(params=MODELS, ids=[m.name for m in MODELS])
def saved_pair(request, tmp_path):
    source, model = _pair(request.param)
    table, report = read(source, model, atom_to_particle=ORDER, return_report=True)
    assert source.topology.n_atoms == 6
    assert source.molecular_mechanics.n_particles is None
    assert source.molecular_mechanics.partial_charge is None
    assert msm.get(source, n_bonds=True) == 4
    return request.param, model, _transport(source, table, tmp_path), report


def _members(data):
    if data.tilt:
        return [0, 1, 2, 6, 7], [3, 4, 5, 8, 9]
    return [0, 1, 2, 6], [3, 4, 5, 7]


def test_site_and_atom_axes_after_transport(saved_pair):
    data, _, table, report = saved_pair
    first, second = _members(data)
    count = len(first) - 3
    np.testing.assert_array_equal(table["atom_to_particle"], ORDER)
    np.testing.assert_array_equal(
        table["particle_to_atom"], [1, 3, 5, 0, 2, 4] + [-1] * (2 * count)
    )
    assert report["n_mapped_atoms"] == report["n_distance_constraints"] == 6
    assert report["n_virtual_sites"] == report["n_extra_particles"] == 2 * count
    assert report["n_particles"] == 6 + 2 * count
    assert (
        report["n_harmonic_bonds"]
        == report["n_harmonic_angles"]
        == report["n_periodic_torsions"]
        == 0
    )
    assert report["virtual_site_kind_counts"] == {"local_coordinates": 2 * count}
    assert report["charge_source"] == "library_charges_and_site_increments"
    assert report["n_preset_charge_atoms"] == 0
    assert report["n_library_charge_atoms"] == 6
    assert report["virtual_site_exclusion_policy"] == "parents"
    (group,) = table["virtual_sites"]
    np.testing.assert_array_equal(group["site_indices"], first[3:] + second[3:])
    parents = (
        [[0, 1, 2], [3, 4, 5]]
        if count == 1
        else [[0, 1, 2], [0, 2, 1], [3, 4, 5], [3, 5, 4]]
    )
    np.testing.assert_array_equal(group["parent_indices"], parents)
    charges = value(table["charge"], to_unit="elementary_charge")
    masses = value(table["mass"], to_unit="Da")
    for water in (first, second):
        assert np.all(masses[water[:3]] > 0)
        np.testing.assert_array_equal(masses[water[3:]], 0)
        np.testing.assert_allclose(
            charges[water],
            [0, data.h_charge, data.h_charge] + [-2 * data.h_charge / count] * count,
            rtol=0,
            atol=1e-15,
        )
    pairs = table["exceptions"]
    expected = set(combinations(first, 2)) | set(combinations(second, 2))
    assert set(map(tuple, pairs["particle_pairs"])) == expected
    assert report["n_exceptions"] == len(expected)
    np.testing.assert_array_equal(
        value(pairs["charge_product"], to_unit="elementary_charge**2"), 0
    )
    np.testing.assert_array_equal(value(pairs["epsilon"], to_unit="kJ/mol"), 0)


def _poses(data):
    theta = 2 * np.arcsin(data.hh / (2 * data.oh))
    water = np.array(
        [
            [0.0, 0, 0],
            [data.oh, 0, 0],
            [data.oh * np.cos(theta), data.oh * np.sin(theta), 0],
        ]
    )
    return np.array(
        [
            np.vstack([water, water[:, [2, 0, 1]] + shift])
            for shift in ([0.31, 0.05, -0.08], [0.42, 0.0, 0.02])
        ]
    )


def _literal(data, atoms):
    """Evaluate the intermolecular Coulomb sum and the single O-O 12-6 pair."""
    coordinates = list(atoms)
    angle = np.deg2rad(data.tilt)
    for oxygen, a, b in atoms.reshape(2, 3, 3):
        midpoint = (a + b) / 2 - oxygen
        axis = midpoint / np.linalg.norm(midpoint)
        normal = np.cross(b - oxygen, a - oxygen)
        normal /= np.linalg.norm(normal)
        center = oxygen + data.offset * np.cos(angle) * axis
        if data.tilt:
            displacement = abs(data.offset) * np.sin(angle) * normal
            coordinates.extend([center + displacement, center - displacement])
        else:
            coordinates.append(center)
    first, second = _members(data)
    n = len(first) - 3
    charges = [0.0, data.h_charge, data.h_charge] * 2 + [-2 * data.h_charge / n] * (
        2 * n
    )
    energy = _COULOMB * sum(
        charges[i] * charges[j] / np.linalg.norm(coordinates[i] - coordinates[j])
        for i, j in product(first, second)
    )
    x = (data.sigma / np.linalg.norm(atoms[0] - atoms[3])) ** 6
    return np.array(coordinates), energy + 4 * data.epsilon * x * (x - 1)


def test_two_water_energies_and_forces_on_parents(saved_pair):
    mm = pytest.importorskip("openmm")
    data, model, table, _ = saved_pair
    reference = model.to_openmm_system(combine_nonbonded_forces=True)
    rebuilt = msm.third_party.openmm.build_system_from_particle_parameters(
        table, non_bonded_method="no cutoff"
    )
    assert reference.getNumConstraints() == rebuilt.getNumConstraints() == 6
    assert msm.molecular_mechanics.get_degrees_of_freedom(rebuilt) == 12
    for i in range(6):
        assert reference.getConstraintParameters(i) == rebuilt.getConstraintParameters(
            i
        )
    poses = _poses(data)
    expected = np.zeros(len(poses))
    raw = np.zeros((len(poses), rebuilt.getNumParticles(), 3))
    context = mm.Context(
        rebuilt, mm.VerletIntegrator(0.001), mm.Platform.getPlatformByName("Reference")
    )
    for i, atoms in enumerate(poses):
        literal, expected[i] = _literal(data, atoms)
        model.positions = atoms * unit.nanometer
        np.testing.assert_allclose(
            model.get_positions().m_as("nanometer"), literal, atol=1e-14, rtol=0
        )
        raw[i, table["atom_to_particle"]] = atoms[ORDER]
        context.setPositions(raw[i])
        context.computeVirtualSites()
        observed = (
            context.getState(getPositions=True)
            .getPositions(asNumpy=True)
            .value_in_unit(mm.unit.nanometer)
        )
        np.testing.assert_allclose(observed, literal, atol=1e-14, rtol=0)
    del context
    parents = table["atom_to_particle"]
    energy, forces, gradient = _measure(
        reference, raw, finite_difference=True, parents=parents
    )
    actual, mapped, _ = _measure(rebuilt, raw, parents=parents)
    np.testing.assert_allclose(actual, expected, rtol=0, atol=1e-10)
    np.testing.assert_allclose(actual, energy, rtol=0, atol=1e-10)
    np.testing.assert_allclose(mapped, forces, rtol=0, atol=1e-9)
    np.testing.assert_allclose(
        mapped[:, parents], -gradient[:, parents], rtol=0, atol=1e-5
    )
    np.testing.assert_allclose(mapped[:, parents].sum(axis=1), 0, atol=1e-9)


@pytest.mark.parametrize("data", MODELS, ids=[m.name for m in MODELS])
def test_native_molecule_selections_and_live_particle_selections(data):
    mm = pytest.importorskip("openmm")
    from molsysmt.native import Structures

    source, model = _pair(data)
    assert source.topology.n_groups == 0
    assert msm.select(source, "molecule_index==0") == [1, 3, 5]
    assert msm.select(source, "molecule_index==1") == [0, 2, 4]
    table = read(source, model, atom_to_particle=ORDER)
    system = model.to_openmm_system(combine_nonbonded_forces=True)
    context = mm.Context(
        system, mm.VerletIntegrator(0.001), mm.Platform.getPlatformByName("Reference")
    )
    first, second = _members(data)
    query = msm.molecular_mechanics.get_non_bonded_potential_energy
    for atoms in _poses(data):
        xyz, expected = _literal(data, atoms)
        source.structures = Structures(
            coordinates=msm.pyunitwizard.quantity(atoms[None, ORDER], "nm")
        )
        msm.set(source, structure_chemical_state_index=[0])
        actual = query(
            source,
            "molecule_index==0",
            "molecule_index==1",
            particle_parameters=table,
            non_bonded_method="no cutoff",
            platform="Reference",
        )
        context.setPositions(xyz)
        context.computeVirtualSites()
        full = query(context, first, second)
        report = msm.molecular_mechanics.get_non_bonded_partition_energies(
            source,
            [1, 3, 5],
            [0, 2, 4],
            particle_parameters=table,
            non_bonded_method="no cutoff",
            return_cell_coverage=True,
        )
        assert report["particle_selection"] == [first]
        assert report["particle_selection_2"] == [second]
        assert report["n_atom_pairs"] == 9
        assert report["cell_coverage"]["n_evaluated"] == [[25 if data.tilt else 16]]
        assert (
            report["excluded_particle_pairs"]
            == report["exception_particle_pairs"]
            == []
        )
        assert report["totals"]["total_kj_mol"] == pytest.approx(
            expected, abs=1e-10, rel=0
        )
        x = (data.sigma / np.linalg.norm(atoms[0] - atoms[3])) ** 6
        assert report["totals"]["lennard_jones_kj_mol"] == pytest.approx(
            4 * data.epsilon * x * (x - 1), abs=1e-12, rel=0
        )
        for e in (actual, full):
            assert value(e, to_unit="kJ/mol") == pytest.approx(
                expected, abs=1e-10, rel=0
            )

        # Leaving out the negative sites retains only H-H Coulomb and O-O LJ.
        partial = query(context, first[:3], second[:3])
        hh = sum(
            1 / np.linalg.norm(atoms[i] - atoms[j]) for i, j in product((1, 2), (4, 5))
        )
        atom_only = _COULOMB * data.h_charge**2 * hh + 4 * data.epsilon * x * (x - 1)
        assert value(partial, to_unit="kJ/mol") == pytest.approx(
            atom_only, abs=1e-10, rel=0
        )
    assert source.molecular_mechanics.n_particles is None


def test_oxygen_between_hydrogens_and_different_site_counts_share_the_atom_map():
    reports = []
    for data in (TIP4P_EW, TIP5P):
        source, model = _pair(data, oxygen_first=False)
        table, report = read(source, model, atom_to_particle=ORDER, return_report=True)
        reports.append(report)
        parents = table["virtual_sites"][0]["parent_indices"]
        assert set(parents[:, 0]) == {1, 4}
        for o, h1, h2 in parents:
            assert {h1, h2} == {o - 1, o + 1}
        with pytest.raises(ArgumentError) as exc:
            read(source, model, atom_to_particle=[3, 0, 4, 1, 5, 6])
        assert exc.value.extra["argument"] == "atom_to_particle"
    assert reports[0]["atom_map_sha256"] == reports[1]["atom_map_sha256"]
    assert (
        reports[0]["particle_parameters_sha256"]
        != reports[1]["particle_parameters_sha256"]
    )


def test_site_evidence_and_detached_geometry():
    recorda = pytest.importorskip("recorda")
    source, model = _pair(TIP5P)
    (table, report), view = read(
        source, model, atom_to_particle=ORDER, return_report=True, return_recorda=True
    )
    journal = recorda.inspect_operation(view.journal_path, view.operation_id)
    operation = next(op for op in journal.operations if op["id"] == view.operation_id)
    assert operation["outputs"]["particle_transfer"] == report
    assert report["n_virtual_sites"] == 4
    assert report["n_exceptions"] == 20
    assert report["working_partial_charges"]["n_compared"] == 0
    parameters = next(iter(model["VirtualSites"].potentials.values())).parameters
    parameters["distance"] = 0.08 * unit.nanometer
    other, changed = read(source, model, atom_to_particle=ORDER, return_report=True)
    assert changed["particle_parameters_sha256"] != report["particle_parameters_sha256"]
    for block, expected in ((table, 0.07), (other, 0.08)):
        offsets = value(block["virtual_sites"][0]["local_position"], to_unit="nm")
        np.testing.assert_allclose(
            np.linalg.norm(offsets, axis=1), expected, rtol=0, atol=1e-14
        )
    assert source.molecular_mechanics.n_particles is None


def _increments(model):
    return next(
        p.parameters
        for p in model["Electrostatics"].potentials.values()
        if "charge_increments" in p.parameters
    )


def test_check_increment_units_at_parents_and_site():
    source, model = _pair(TIP4P_EW)
    params = _increments(model)
    params["charge_increments"] = params["charge_increments"].to("coulomb")
    # Some provider versions relabel increment magnitudes at parent atoms.
    charges = model["Electrostatics"].charges
    observed = next(q for k, q in charges.items() if k.atom_indices == (1,))
    if np.isclose(
        observed.m_as("elementary_charge"), TIP4P_EW.h_charge, rtol=1e-14, atol=0
    ):
        table = read(source, model, atom_to_particle=ORDER)
        np.testing.assert_allclose(
            value(table["charge"], to_unit="elementary_charge")[6:],
            -1.04844,
            atol=1e-14,
        )
    else:
        with pytest.raises(
            StructuralInconsistencyError, match="different charge"
        ) as exc:
            read(source, model, atom_to_particle=ORDER)
        evidence = exc.value.extra["openff_transfer"]
        assert evidence["reason"] == "charge_disagreement"
        assert evidence["interchange_particle_index"] == 1
    assert params["charge_increments"].units == unit.coulomb


@pytest.mark.parametrize(
    "invalid",
    [
        "missing_index",
        "reordered_indices",
        "wrong_molecule",
        "missing_orientation",
        "missing_constraint",
        "flat_triangle",
        "exclusions",
        "angle_units",
        "site_units",
        "missing_site_lj",
        "extra_collection",
        "increment_shape",
        "increment_units",
    ],
)
def test_reject_inconsistent_site_assignments(invalid):
    source, model = _pair(TIP5P)
    sites = model["VirtualSites"]
    mapping = sites.virtual_site_key_topology_index_map
    key = next(iter(sites.key_map))
    parameters = sites.potentials[sites.key_map[key]].parameters
    if invalid == "missing_index":
        del mapping[key]
    elif invalid == "reordered_indices":
        mapping[key] = 7
    elif invalid == "wrong_molecule":
        wrong = key.model_copy(update={"orientation_atom_indices": (0, 1, 5)})
        sites.key_map[wrong] = sites.key_map.pop(key)
        mapping[wrong] = mapping.pop(key)
    elif invalid == "missing_orientation":
        del mapping[key]
        del sites.key_map[key]
    elif invalid == "missing_constraint":
        model["Constraints"].key_map.popitem()
    elif invalid == "flat_triangle":
        constraints = model["Constraints"]
        pair = next(k for k in constraints.key_map if k.atom_indices == (1, 2))
        constraints.potentials[constraints.key_map[pair]].parameters["distance"] = (
            0.2 * unit.nanometer
        )
    elif invalid == "exclusions":
        sites.exclusion_policy = "none"
    elif invalid == "angle_units":
        parameters["outOfPlaneAngle"] = 54.735 * unit.dimensionless
    elif invalid == "site_units":
        parameters["distance"] = 0.07 * unit.picosecond
    elif invalid == "missing_site_lj":
        del model["vdW"].key_map[key]
    elif invalid == "extra_collection":
        model.collections["Custom"] = sites
    elif invalid == "increment_shape":
        _increments(model)["charge_increments"] = np.zeros(2) * unit.elementary_charge
    elif invalid == "increment_units":
        _increments(model)["charge_increments"] = np.zeros(3) * unit.nanometer
    with pytest.raises(StructuralInconsistencyError) as exc:
        read(source, model, atom_to_particle=ORDER)
    assert exc.value.extra["openff_transfer"]["reason"] == "invalid_assignment"
    assert source.molecular_mechanics.n_particles is None
