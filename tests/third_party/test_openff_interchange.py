"""Compare SMIRNOFF collections with Interchange's independent OpenMM export."""

from itertools import combinations

import numpy as np
import pytest

import molsysmt as msm
from molsysmt.native import _particle_parameters
from molsysmt.third_party._openff_interchange import read_particle_block
from tests.third_party._particle_checks import _measure, _transport

pytest.importorskip("openff.interchange", minversion="0.5.5")
toolkit = pytest.importorskip("openff.toolkit")
unit = pytest.importorskip("openff.units").unit


@pytest.fixture(scope="module")
def force_field():
    name = "openff_unconstrained-2.3.0.offxml"
    if name not in toolkit.get_available_force_fields():
        pytest.skip(f"Missing optional OpenFF force field {name}.")
    return toolkit.ForceField(name)


def _assign(ff, molecule, charges):
    molecule.partial_charges = charges * unit.elementary_charge
    return ff.create_interchange(
        molecule.to_topology(), charge_from_molecules=[molecule]
    )


@pytest.fixture()
def methanol(force_field):
    molecule = toolkit.Molecule.from_mapped_smiles("[H:2][O:5][C:3]([H:6])([H:1])[H:4]")
    assert [atom.symbol for atom in molecule.atoms] == list("HHCHOH")
    first = np.array(
        [
            [-0.036, 0.103, 0],
            [0.175, 0.090, 0],
            [0, 0, 0],
            [-0.036, -0.0515, 0.089],
            [0.143, 0, 0],
            [-0.036, -0.0515, -0.089],
        ]
    )
    second = first.copy()
    second[1] = [0.175, 0, 0.090]
    for pose in (first, second):
        molecule.add_conformer(pose * unit.nanometer)
    # Distinguish the three methyl hydrogens even when the total charge is unchanged.
    charges = np.array([0.06, 0.40, 0.05, 0.05, -0.63, 0.07])
    model = _assign(force_field, molecule, charges)
    return molecule, model, charges, np.array([first, second])


def test_explicit_methanol_assignments_and_one_four_terms(methanol):
    molecule, model, charges, _ = methanol
    native = msm.convert(molecule)
    assert native.molecular_mechanics.n_particles is None
    np.testing.assert_array_equal(native.molecular_mechanics.partial_charge, charges)
    block = read_particle_block(model)
    np.testing.assert_array_equal(block["charge"], charges)
    np.testing.assert_array_equal(block["atom_to_particle"], np.arange(6))
    np.testing.assert_allclose(
        block["mass"], [a.mass.m_as("dalton") for a in molecule.atoms], rtol=0, atol=0
    )
    assert len(block["harmonic_bonds"]["length"]) == 5
    assert len(block["harmonic_angles"]["angle"]) == 7
    assert not len(block["distance_constraints"]["distance"])
    assert block["virtual_sites"] == []
    torsions = block["periodic_torsions"]
    assert torsions["kind"].tolist() == ["proper"] * 3
    assert torsions["periodicity"].tolist() == [3] * 3
    # t93 is split across three ordered quartets. The OFFXML lists kcal/mol.
    np.testing.assert_allclose(
        torsions["amplitude"], 1.270955113618 * 4.184 / 3, rtol=1e-13, atol=0
    )
    pairs = block["exceptions"]
    rows = {tuple(pair): i for i, pair in enumerate(pairs["particle_pairs"])}
    assert set(rows) == set(combinations(range(6), 2))
    for (i, j), row in rows.items():
        if (i, j) in {(0, 1), (1, 3), (1, 5)}:
            assert pairs["charge_product"][row] == pytest.approx(
                charges[i] * charges[j] * 0.8333333333, rel=1e-13
            )
            assert pairs["epsilon"][row] == pytest.approx(
                0.5 * np.sqrt(block["epsilon"][i] * block["epsilon"][j]), rel=1e-13
            )
        else:
            assert pairs["charge_product"][row] == pairs["epsilon"][row] == 0


def _compare(model, table, poses, order):
    mm = pytest.importorskip("openmm")
    reference = model.to_openmm_system(combine_nonbonded_forces=True)
    rebuilt = msm.third_party.openmm.build_system_from_particle_parameters(
        table, non_bonded_method="no cutoff"
    )
    assert reference.getNumParticles() == rebuilt.getNumParticles() == len(order)
    assert reference.getNumConstraints() == rebuilt.getNumConstraints() == 0
    for i in range(len(order)):
        assert reference.getParticleMass(i) == rebuilt.getParticleMass(i)
    assert any(isinstance(f, mm.CMMotionRemover) for f in reference.getForces())
    assert not any(isinstance(f, mm.CMMotionRemover) for f in rebuilt.getForces())
    e, f, gradient = _measure(reference, poses, finite_difference=True)
    source_positions = poses[:, order]
    actual, forces, _ = _measure(
        rebuilt, source_positions[:, table["particle_to_atom"]]
    )
    mapped = forces[:, table["atom_to_particle"]]
    assert np.isfinite(actual).all() and np.isfinite(mapped).all()
    np.testing.assert_allclose(actual, e, atol=1e-10, rtol=0)
    np.testing.assert_allclose(mapped, f[:, order], atol=1e-9, rtol=0)
    np.testing.assert_allclose(mapped, -gradient[:, order], atol=1e-5, rtol=0)
    return actual, mapped


def _methanol_reference(xyz, charges):
    """Evaluate just these six atoms from the 2.3.0 OFFXML, independent of both exports."""
    from numpy.linalg import norm

    def angle(u, v):
        return np.arccos((u @ v) / (norm(u) * norm(v)))

    def energy(pose):
        # Work in angstroms and kcal/mol, with explicit harmonic prefactors.
        x = pose * 10
        carbon, oxygen, hydroxyl = x[2], x[4], x[1]
        co, oh = oxygen - carbon, hydroxyl - oxygen
        axis = co / norm(co)
        v = oh - axis * (oh @ axis)
        bonds = 394.308606076 * (norm(co) - 1.422597694743) ** 2
        bonds += 1141.303841414 * (norm(oh) - 0.9711625418245) ** 2
        angles = 208.3323698809 * (angle(-co, oh) - np.deg2rad(108.6776125931)) ** 2
        torsions = lj = electrostatic = 0.0
        methyl = [0, 3, 5]
        for i in methyl:
            ch = x[i] - carbon
            bonds += 680.7664447835 * (norm(ch) - 1.092445809108) ** 2
            angles += 99.69215181429 * (angle(ch, co) - np.deg2rad(109.6505556522)) ** 2
            # cos(3 phi) from projections perpendicular to the C-O bond.
            u = ch - axis * (ch @ axis)
            c = (u @ v) / (norm(u) * norm(v))
            torsions += 1.270955113618 * (1 + 4 * c**3 - 3 * c) / 3
            # Only these three H-H pairs interact. Use the two Rmin/2 values.
            r = norm(x[i] - hydroxyl)
            z = ((1.435967812686 + 0.2991902460601) / r) ** 6
            lj += 0.5 * np.sqrt(0.01891997418601 * 1.232058709465e-5) * (z**2 - 2 * z)
            electrostatic += charges[i] * charges[1] * 0.8333333333 / r
        for i, j in combinations(methyl, 2):
            theta = angle(x[i] - carbon, x[j] - carbon)
            angles += 39.43190954937 * (theta - np.deg2rad(108.0050010884)) ** 2
        # Coulomb factor in kJ angstrom / (mol e^2).
        coulomb = (
            1.602176634e-19**2 * 6.02214076e23 * 1e7 / (4 * np.pi * 8.8541878128e-12)
        )
        return 4.184 * ((bonds + angles) / 2 + torsions + lj) + coulomb * electrostatic

    step = 1e-5  # nm
    gradient = np.empty_like(xyz)
    for index in np.ndindex(xyz.shape):
        delta = np.zeros_like(xyz)
        delta[index] = step
        gradient[index] = (
            energy(xyz - 2 * delta)
            - 8 * energy(xyz - delta)
            + 8 * energy(xyz + delta)
            - energy(xyz + 2 * delta)
        ) / (12 * step)
    return energy(xyz), gradient


def test_two_poses_after_permutation_and_native_transport(methanol, tmp_path):
    molecule, model, charges, poses = methanol
    native = msm.convert(molecule)
    table = _particle_parameters.public_values(read_particle_block(model))
    msm.set(native, particle_parameters=table)
    order = [4, 3, 0, 1, 5, 2]
    moved = msm.permute_atoms(native, order)
    saved = _transport(moved, msm.get(moved, particle_parameters=True), tmp_path)
    np.testing.assert_array_equal(saved["atom_to_particle"], order)
    np.testing.assert_array_equal(saved["particle_to_atom"], np.argsort(order))
    np.testing.assert_array_equal(msm.get(moved, partial_charge=True), charges[order])
    np.testing.assert_allclose(
        msm.pyunitwizard.get_value(moved.structures.coordinates, to_unit="nm"),
        poses[:, order],
        rtol=0,
        atol=1e-14,
    )
    energies, forces = _compare(model, saved, poses, order)
    assert np.ptp(energies) > 1.0
    for xyz, energy, force in zip(poses, energies, forces, strict=True):
        expected, gradient = _methanol_reference(xyz, charges)
        assert energy == pytest.approx(expected, abs=1e-10, rel=0)
        np.testing.assert_allclose(force, -gradient[order], atol=1e-7, rtol=0)


def test_acetamide_keeps_improper_order_and_multiple_fourier_terms(force_field):
    mol = toolkit.Molecule.from_smiles("CC(=O)N")
    model = _assign(force_field, mol, np.linspace(-0.125, 0.125, 9))
    table = _particle_parameters.public_values(read_particle_block(model))
    torsions = table["periodic_torsions"]
    assert torsions["kind"].tolist() == ["proper"] * 20 + ["improper"] * 6
    np.testing.assert_array_equal(
        torsions["particle_indices"][-6:],
        [key.atom_indices for key in model["ImproperTorsions"].key_map],
    )
    xyz = np.array(
        [
            [0.0, 0, 0],
            [0.15, 0, 0],
            [0.21, 0.108, 0.012],
            [0.21, -0.13, -0.003],
            [-0.043, 0.05, 0.085],
            [-0.04, 0.045, -0.09],
            [-0.036, -0.103, 0],
            [0.304, -0.125, 0.03],
            [0.161, -0.224, -0.01],
        ]
    )
    _compare(model, table, xyz[None], np.arange(9))


def test_separate_molecules_have_global_atom_indices_and_ordinary_cross_pairs(
    methanol, force_field
):
    molecule, _, charges, poses = methanol
    other = toolkit.Molecule.from_smiles("C=O")
    extra = np.array([0.33, -0.5, 0.07, 0.10])
    other.partial_charges = extra * unit.elementary_charge
    topology = toolkit.Topology.from_molecules([molecule, other])
    model = force_field.create_interchange(
        topology, charge_from_molecules=[molecule, other]
    )
    table = _particle_parameters.public_values(read_particle_block(model))
    np.testing.assert_array_equal(
        msm.pyunitwizard.get_value(table["charge"], to_unit="elementary_charge"),
        np.concatenate((charges, extra)),
    )
    expected = set(combinations(range(6), 2)) | set(combinations(range(6, 10), 2))
    assert set(map(tuple, table["exceptions"]["particle_pairs"])) == expected
    xyz = np.array(
        [
            [0.63, 0.1, 0.01],
            [0.75, 0.09, 0.015],
            [0.58, 0.194, 0.02],
            [0.56, 0.027, -0.02],
        ]
    )
    combined = np.array([np.vstack((pose, xyz)) for pose in poses])
    _compare(model, table, combined, np.arange(10))


def test_shorter_paths_win_over_torsion_endpoints_in_a_ring(force_field):
    mol = toolkit.Molecule.from_smiles("C1CC1")
    model = _assign(force_field, mol, np.linspace(-0.125, 0.125, 9))
    block = read_particle_block(model)
    pairs = block["exceptions"]
    rows = {tuple(pair): i for i, pair in enumerate(pairs["particle_pairs"])}
    # H-C-C-C is a proper path, but the last carbon also bonds to the first carbon.
    assert any(
        {a, d} == {3, 2}
        for a, b, c, d in block["periodic_torsions"]["particle_indices"]
    )
    assert pairs["epsilon"][rows[2, 3]] == pairs["charge_product"][rows[2, 3]] == 0
    assert pairs["epsilon"][rows[3, 5]] > 0


def test_charge_unit_disagreement_is_detected_even_at_zero_total(methanol):
    _, model, charges, _ = methanol
    electrostatic = model["Electrostatics"]
    for potential in electrostatic.potentials.values():
        params = potential.parameters
        params["charge"] = params["charge"].to(unit.coulomb)
    # A provider can fix its unit handling independently. Require the right
    # values when it agrees and refuse any disagreement, even at zero total.
    effective = np.empty_like(charges)
    for key, value in electrostatic.charges.items():
        effective[key.atom_indices[0]] = value.m_as("elementary_charge")
    assert abs(effective.sum()) < 1e-14
    if np.allclose(effective, charges, rtol=1e-14, atol=0):
        np.testing.assert_allclose(
            read_particle_block(model)["charge"], charges, rtol=1e-14, atol=0
        )
    else:
        with pytest.raises(ValueError, match="different charge at atom"):
            read_particle_block(model)
    assert all(
        p.parameters["charge"].units == unit.coulomb
        for p in electrostatic.potentials.values()
    )


def test_external_edits_do_not_mutate_an_earlier_table(methanol):
    molecule, model, charges, _ = methanol
    original = read_particle_block(model)
    electrostatic = model["Electrostatics"]
    for key, assignment in electrostatic.key_map.items():
        (i,) = key.atom_indices
        if i in (0, 5):
            electrostatic.potentials[assignment].parameters["charge"] = (
                charges[5 - i] * unit.elementary_charge
            )
    current = read_particle_block(model)
    np.testing.assert_array_equal(current["charge"], charges[[5, 1, 2, 3, 4, 0]])
    np.testing.assert_array_equal(original["charge"], charges)
    np.testing.assert_array_equal(molecule.partial_charges.m, charges)


@pytest.mark.parametrize(
    "name", ["Bonds", "Angles", "ProperTorsions", "Electrostatics", "vdW"]
)
def test_missing_assignments_do_not_become_zero_terms(methanol, name):
    _, model, _, _ = methanol
    model[name].key_map.popitem()
    with pytest.raises(ValueError, match="coverage"):
        read_particle_block(model)


@pytest.mark.parametrize(
    "family, field, wrong",
    [
        ("Angles", "angle", unit.dimensionless),
        ("Angles", "k", unit.kilocalorie_per_mole),
        ("ProperTorsions", "phase", unit.dimensionless),
        ("ProperTorsions", "k", unit.kilojoule_per_mole / unit.radian**2),
    ],
)
def test_dimensionally_compatible_quantities_can_have_the_wrong_role(
    methanol, family, field, wrong
):
    _, model, _, _ = methanol
    params = next(iter(model[family].potentials.values())).parameters
    params[field] = params[field].m * wrong
    with pytest.raises(ValueError, match="angular units"):
        read_particle_block(model)


@pytest.mark.parametrize(
    "feature",
    [
        "periodic",
        "constraints",
        "plugin",
        "expression",
        "scale",
        "divisor",
        "missing",
        "extra",
    ],
)
def test_unsupported_physics_requires_a_separate_policy(methanol, feature):
    _, model, _, _ = methanol
    if feature == "periodic":
        model.box = np.eye(3) * unit.nanometer
    elif feature == "constraints":
        model.topology.add_constraint(0, 2)
    elif feature == "plugin":
        model["Angles"].is_plugin = True
    elif feature == "expression":
        # Pydantic guards ordinary assignment. A model copy can carry unchecked updates.
        model.collections["Bonds"] = model["Bonds"].model_copy(
            update={"expression": "k*(r-length)**2"}
        )
    elif feature == "scale":
        model["vdW"].scale_13 = 0.5
    elif feature == "divisor":
        next(iter(model["ProperTorsions"].potentials.values())).parameters["idivf"] = (
            1.5 * unit.dimensionless
        )
    elif feature == "missing":
        del model.collections["ImproperTorsions"]
    elif feature == "extra":
        model.collections["External"] = model["Bonds"]
    with pytest.raises(ValueError):
        read_particle_block(model)
