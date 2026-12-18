"""Compare SMIRNOFF collections with Interchange's independent OpenMM export."""

import re
from itertools import combinations

import numpy as np
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError
from molsysmt.native import _particle_parameters
from molsysmt.third_party.openff._interchange import read_particle_block
from tests.third_party._particle_checks import _measure, _transport

pytest.importorskip("openff.interchange", minversion="0.5.5")
toolkit = pytest.importorskip("openff.toolkit")
unit = pytest.importorskip("openff.units").unit
read = msm.third_party.openff.get_particle_parameters


def _force_field(name):
    if name not in toolkit.get_available_force_fields():
        pytest.skip(f"Missing optional OpenFF force field {name}.")
    return toolkit.ForceField(name)


@pytest.fixture(scope="module")
def force_field():
    return _force_field("openff_unconstrained-2.3.0.offxml")


@pytest.fixture(scope="module")
def constrained_field():
    return _force_field("openff-2.3.0.offxml")


def _assign(ff, molecule, charges):
    molecule.partial_charges = charges * unit.elementary_charge
    return ff.create_interchange(
        molecule.to_topology(), charge_from_molecules=[molecule]
    )


def _methanol_input():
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
    return molecule, charges, np.array([first, second])


@pytest.fixture()
def methanol(force_field):
    molecule, charges, poses = _methanol_input()
    return molecule, _assign(force_field, molecule, charges), charges, poses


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


def _compare(model, table, poses, order, *, n_constraints=0):
    mm = pytest.importorskip("openmm")
    reference = model.to_openmm_system(
        combine_nonbonded_forces=True, add_constrained_forces=bool(n_constraints)
    )
    rebuilt = msm.third_party.openmm.build_system_from_particle_parameters(
        table, non_bonded_method="no cutoff"
    )
    assert reference.getNumParticles() == rebuilt.getNumParticles() == len(order)
    assert reference.getNumConstraints() == rebuilt.getNumConstraints() == n_constraints
    for k in range(n_constraints):
        assert reference.getConstraintParameters(k) == rebuilt.getConstraintParameters(
            k
        )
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


@pytest.mark.parametrize("read_after_permutation", [True, False])
def test_two_poses_after_permutation_and_native_transport(
    methanol, tmp_path, read_after_permutation
):
    molecule, model, charges, poses = methanol
    native = msm.convert(molecule)
    order = [4, 3, 0, 1, 5, 2]
    if read_after_permutation:
        moved = msm.permute_atoms(native, order)
        table = read(moved, model, atom_to_particle=order)
        assert moved.molecular_mechanics.n_particles is None
    else:
        msm.set(
            native,
            particle_parameters=_particle_parameters.public_values(
                read_particle_block(model)
            ),
        )
        moved = msm.permute_atoms(native, order)
        table = msm.get(moved, particle_parameters=True)
    saved = _transport(moved, table, tmp_path)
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
        with pytest.raises(
            StructuralInconsistencyError, match="different charge at atom"
        ) as exc:
            read(msm.convert(methanol[0]), model, atom_to_particle=np.arange(6))
        assert exc.value.extra["openff_transfer"]["reason"] == "charge_disagreement"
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


def test_equivalent_methyl_hydrogens_require_a_caller_decision(methanol):
    recorda = pytest.importorskip("recorda")
    molecule, model, charges, _ = methanol
    source = msm.convert(molecule)
    identity = np.arange(6)
    _, first = read(source, model, atom_to_particle=identity, return_report=True)
    order = np.array([3, 1, 2, 0, 4, 5])
    (table, report), view = read(
        source, model, atom_to_particle=order, return_report=True, return_recorda=True
    )
    journal = recorda.inspect_operation(view.journal_path, view.operation_id)
    op = next(op for op in journal.operations if op["id"] == view.operation_id)
    assert op["outputs"]["particle_transfer"] == report
    assert report["map_source"] == "caller"
    assert report["chemical_graph_sha256"] == first["chemical_graph_sha256"]
    assert report["interchange_graph_sha256"] == first["interchange_graph_sha256"]
    assert report["atom_map_sha256"] != first["atom_map_sha256"]
    assert report["particle_parameters_sha256"] != first["particle_parameters_sha256"]
    assert first["working_partial_charges"]["n_different"] == 0
    assert report["working_partial_charges"] == dict(
        n_compared=6, n_different=2, tolerance_e=1e-12
    )
    assert report["n_mapped_atoms"] == report["n_particles"] == 6
    assert report["n_exceptions"] == 15
    assert report["n_distance_constraints"] == 0
    assert (
        report["n_constrained_harmonic_bonds"]
        == report["n_constrained_harmonic_angles"]
        == 0
    )
    assert report["lj_scale_14"] == 0.5
    assert report["coulomb_scale_14"] == pytest.approx(0.8333333333)
    assert "model_recipe" in report["omitted_fields"]
    mapped = msm.pyunitwizard.get_value(table["charge"], to_unit="elementary_charge")[
        order
    ]
    np.testing.assert_array_equal(mapped, charges[order])
    np.testing.assert_array_equal(source.molecular_mechanics.partial_charge, charges)
    assert source.molecular_mechanics.n_particles is None
    table["atom_to_particle"][:] = 0
    table["charge"] *= 2
    np.testing.assert_array_equal(order, [3, 1, 2, 0, 4, 5])
    np.testing.assert_array_equal(read_particle_block(model)["charge"], charges)


def test_repeated_molecules_keep_separate_global_particle_axes(methanol, force_field):
    molecule, _, charges, _ = methanol
    topology = toolkit.Topology.from_molecules([molecule, molecule])
    model = force_field.create_interchange(topology, charge_from_molecules=[molecule])
    source = msm.convert(topology)
    assert source.topology.atoms["atom_id"].duplicated().any()
    order = np.roll(np.arange(12), 6)
    table, report = read(source, model, atom_to_particle=order, return_report=True)
    assert report["n_molecules"] == 2
    assert report["n_exceptions"] == 30
    np.testing.assert_array_equal(table["atom_to_particle"], order)
    np.testing.assert_array_equal(
        msm.pyunitwizard.get_value(table["charge"], to_unit="elementary_charge"),
        np.tile(charges, 2),
    )
    order[[0, 6]] = order[[6, 0]]
    with pytest.raises(StructuralInconsistencyError, match="molecule membership"):
        read(source, model, atom_to_particle=order)


def test_same_elements_and_charge_do_not_establish_connectivity(force_field):
    ethanol = toolkit.Molecule.from_smiles("CCO")
    model = _assign(force_field, ethanol, np.zeros(ethanol.n_atoms))
    ether = toolkit.Molecule.from_smiles("COC")
    order = [0, 2, 1, 3, 4, 5, 6, 7, 8]
    assert [atom.symbol for atom in ether.atoms] == [
        ethanol.atom(i).symbol for i in order
    ]
    with pytest.raises(StructuralInconsistencyError, match="atom[12]_index"):
        read(msm.convert(ether), model, atom_to_particle=order)


@pytest.mark.parametrize(
    "first,other", [("F[C@H](Cl)Br", "F[C@@H](Cl)Br"), ("F/C=C/F", r"F/C=C\F")]
)
def test_stereo_under_endpoint_reversal_and_opposite_isomers(force_field, first, other):
    molecule = toolkit.Molecule.from_smiles(first)
    model = _assign(force_field, molecule, np.zeros(molecule.n_atoms))
    order = np.arange(molecule.n_atoms)[::-1]
    source = msm.permute_atoms(msm.convert(molecule), order)
    _, report = read(source, model, atom_to_particle=order, return_report=True)
    assert report["n_formal_charges_checked"] == molecule.n_atoms
    assert report["n_bonds_checked"] == molecule.n_bonds
    assert report["n_atom_stereo_checked"] == int("@" in first)
    assert report["n_bond_stereo_checked"] == int("/" in first)
    opposite = msm.convert(toolkit.Molecule.from_smiles(other))
    with pytest.raises(StructuralInconsistencyError, match="stereochemistry"):
        read(opposite, model, atom_to_particle=np.arange(molecule.n_atoms))


def test_only_requested_state_and_present_working_charges_are_compared(methanol):
    molecule, model, charges, _ = methanol
    source = msm.convert(molecule)
    states = source.chemical_states
    other = states._append_state(states.copy()._states[0])
    msm.set(source, selection=[0, 1], formal_charge=[1, -1], chemical_state=0)
    msm.set(source, partial_charge=None)
    updated = charges[1:].copy()
    updated[0] += 0.01
    msm.set(source, selection=[1, 2, 3, 4, 5], partial_charge=updated)
    with pytest.raises(StructuralInconsistencyError, match="formal_charge"):
        read(source, model, atom_to_particle=np.arange(6))
    _, report = read(
        source,
        model,
        atom_to_particle=np.arange(6),
        chemical_state=other,
        return_report=True,
    )
    assert report["chemical_state_index"] == other == 1
    assert report["working_partial_charges"] == dict(
        n_compared=5, n_different=1, tolerance_e=1e-12
    )
    assert states.reference_chemical_state_index == 0


@pytest.mark.parametrize(
    "field",
    [
        "isotope",
        "is_aromatic",
        "n_implicit_hydrogens",
        "n_explicit_hydrogens",
        "n_unpaired_electrons",
        "allows_implicit_hydrogens",
        "bond_order",
        "fractional_bond_order",
    ],
)
def test_explicit_conflicts_are_rejected(methanol, field):
    molecule, model, _, _ = methanol
    source = msm.convert(molecule)
    state = source.chemical_states._states[0]
    if field == "isotope":
        source.topology.atoms.loc[0, field] = 2
    elif field == "bond_order":
        state.bonds.loc[0, field] = 2
    elif field == "fractional_bond_order":
        state.bonds[field] = [1.1] * 5
    else:
        value = True if field in ("is_aromatic", "allows_implicit_hydrogens") else 1
        source.chemical_states._set_chemical_state_atom_attribute(field, [value] * 6)
    with pytest.raises(StructuralInconsistencyError, match=f"(?i){field}"):
        read(source, model, atom_to_particle=np.arange(6))


def test_reject_incomplete_or_ambiguous_arguments(methanol):
    molecule, model, _, _ = methanol
    source = msm.convert(molecule)
    for order in (
        None,
        [0, 1],
        [-1, 1, 2, 3, 4, 5],
        [1, 1, 2, 3, 4, 5],
        [0, 1, 2, 3, 4, 6],
        [False, 1, 2, 3, 4, 5],
        np.arange(6.0),
        np.ma.array(np.arange(6), mask=[1, 0, 0, 0, 0, 0]),
    ):
        with pytest.raises(ArgumentError) as exc:
            read(source, model, atom_to_particle=order)
        assert exc.value.extra["argument"] == "atom_to_particle"
    water = msm.convert(toolkit.Molecule.from_smiles("O"))
    with pytest.raises(StructuralInconsistencyError, match="atom count"):
        read(water, model, atom_to_particle=np.arange(3))
    for invalid in (
        dict(chemical_state="structure"),
        dict(chemical_state=True),
        dict(return_report=1),
        dict(return_recorda="yes"),
    ):
        with pytest.raises(ArgumentError):
            read(source, model, atom_to_particle=np.arange(6), **invalid)
    with pytest.raises(ArgumentError):
        read(source, molecule, atom_to_particle=np.arange(6))
    with pytest.raises(ArgumentError):
        read(source.topology, model, atom_to_particle=np.arange(6))
    with pytest.raises(StructuralInconsistencyError, match="atom_type"):
        read(source, model, atom_to_particle=[0, 1, 4, 3, 2, 5])
    source.chemical_states._states[0].connectivity_completeness = "partial"
    with pytest.raises(StructuralInconsistencyError, match="complete"):
        read(source, model, atom_to_particle=np.arange(6))


@pytest.mark.parametrize("capture", [True, False])
def test_recorda_rejection_respects_output_policy(methanol, tmp_path, capture):
    molecule, model, _, _ = methanol
    _check_rejection(
        msm.convert(molecule),
        model,
        [1, 0, 2, 3, 4, 5],
        "correspondence",
        tmp_path,
        capture,
    )


def _check_rejection(source, model, order, reason, tmp_path, capture):
    recorda = pytest.importorskip("recorda")
    path = tmp_path / "rejection.jsonl"
    policy = recorda.CapturePolicy(profiles=["molecular_mechanics"], outputs=capture)
    with recorda.session("refused", path=path, capture_policy=policy):
        with pytest.raises(StructuralInconsistencyError) as exc:
            read(source, model, atom_to_particle=order, return_recorda=True)
    assert exc.value.extra["openff_transfer"]["reason"] == reason
    oid = re.search(r"operation_id=([0-9a-f-]+)", str(exc.value.__notes__))[1]
    journal = recorda.inspect_operation(path, oid)
    assert journal.status == "failed"
    op = next(op for op in journal.operations if op["id"] == oid)
    if capture:
        refusal = op["outputs"]["rejection"]
        assert refusal["reason"] == reason
        assert refusal["source"] == "openff_interchange"
        assert refusal["chemical_state_index"] == 0
    else:
        assert op["outputs"] == {}
    assert source.molecular_mechanics.n_particles is None


def test_constrained_export_policy_changes_off_constraint_energies(
    methanol, constrained_field
):
    """The same four distances can accompany one or five harmonic bonds."""
    mm = pytest.importorskip("openmm")
    molecule, _, charges, poses = methanol
    model = _assign(constrained_field, molecule, charges)
    assert len(model["Bonds"].key_map) == 5
    order = np.arange(6)
    table, report = read(
        msm.convert(molecule), model, atom_to_particle=order, return_report=True
    )
    assert (
        report["n_distance_constraints"] == report["n_constrained_harmonic_bonds"] == 4
    )
    assert report["n_harmonic_bonds"] == 5
    assert report["n_constrained_harmonic_angles"] == 0
    assert report["charge_source"] == "preset_molecular_charges"
    assert report["n_preset_charge_atoms"] == 6
    assert report["n_library_charge_atoms"] == 0
    assert report["virtual_site_exclusion_policy"] is None

    expected = {
        (0, 2): 0.1092445809108,
        (1, 4): 0.09711625418245,
        (2, 3): 0.1092445809108,
        (2, 5): 0.1092445809108,
    }
    default = model.to_openmm_system(combine_nonbonded_forces=True)
    retained = model.to_openmm_system(
        combine_nonbonded_forces=True, add_constrained_forces=True
    )
    for system, count in ((default, 1), (retained, 5)):
        assert system.getNumConstraints() == 4
        distances = {}
        for index in range(4):
            i, j, distance = system.getConstraintParameters(index)
            distances[tuple(sorted((i, j)))] = distance.value_in_unit(mm.unit.nanometer)
        assert distances == pytest.approx(expected, abs=1e-14, rel=0)
        bonds = next(
            force
            for force in system.getForces()
            if isinstance(force, mm.HarmonicBondForce)
        )
        assert bonds.getNumBonds() == count

    # Evaluate the same two geometries for both exports. Setting positions
    # in OpenMM alone does not project the input onto the constraint surface.
    context = mm.Context(
        default, mm.VerletIntegrator(0.001), mm.Platform.getPlatformByName("Reference")
    )
    context.setPositions(poses[0])
    context.applyConstraints(1e-12)
    projected = (
        context.getState(getPositions=True)
        .getPositions(asNumpy=True)
        .value_in_unit(mm.unit.nanometer)
    )
    del context
    points = np.array([poses[0], projected])
    energies, forces, _ = _measure(default, points)
    full, full_forces = _compare(model, table, points, order, n_constraints=4)
    literal, _ = _methanol_reference(poses[0], charges)
    assert full[0] == pytest.approx(literal, rel=0, abs=1e-10)

    # The OFFXML harmonic constants are in kcal/(mol angstrom**2).
    missing = 0.0
    for (i, j), target in expected.items():
        assert np.linalg.norm(projected[i] - projected[j]) == pytest.approx(
            target, rel=0, abs=1e-12
        )
        k = 1141.303841414 if (i, j) == (1, 4) else 680.7664447835
        stretch = 10 * (np.linalg.norm(poses[0, i] - poses[0, j]) - target)
        missing += 0.5 * 4.184 * k * stretch**2
    assert missing > 0.6
    np.testing.assert_allclose(full - energies, [missing, 0.0], rtol=0, atol=1e-10)
    assert np.max(np.abs(full_forces[0] - forces[0])) > 700
    np.testing.assert_allclose(full_forces[1], forces[1], rtol=0, atol=1e-6)


@pytest.fixture
def rigid_water(constrained_field):
    molecule = toolkit.Molecule.from_smiles("O")
    model = _assign(constrained_field, molecule, np.array([-0.834, 0.417, 0.417]))
    return msm.convert(molecule), model


@pytest.fixture
def saved_water(rigid_water, tmp_path):
    source, model = rigid_water
    order = [1, 2, 0]
    moved = msm.permute_atoms(source, order)
    table, report = read(moved, model, atom_to_particle=order, return_report=True)
    assert moved.molecular_mechanics.n_particles is None
    return model, order, _transport(moved, table, tmp_path), report


def test_rigid_water_keeps_distances_and_distinct_equilibria(saved_water):
    _, order, saved, report = saved_water
    assert report["n_distance_constraints"] == 3
    assert report["n_constrained_harmonic_bonds"] == report["n_harmonic_bonds"] == 2
    assert report["n_constrained_harmonic_angles"] == report["n_harmonic_angles"] == 1
    assert report["n_bonds_checked"] == 2
    np.testing.assert_array_equal(saved["atom_to_particle"], order)
    distances = saved["distance_constraints"]
    targets = dict(
        zip(
            map(tuple, distances["particle_indices"]),
            msm.pyunitwizard.get_value(distances["distance"], to_unit="nm"),
            strict=True,
        )
    )
    oh, hh = 0.09572, 0.15139006545247014
    assert targets == pytest.approx(
        {(0, 1): oh, (0, 2): oh, (1, 2): hh}, rel=0, abs=1e-15
    )
    np.testing.assert_allclose(
        msm.pyunitwizard.get_value(saved["harmonic_bonds"]["length"], to_unit="nm"),
        [0.09711625418245] * 2,
        rtol=0,
        atol=1e-14,
    )
    np.testing.assert_allclose(
        msm.pyunitwizard.get_value(saved["harmonic_angles"]["angle"], to_unit="degree"),
        [108.6776125931],
        rtol=0,
        atol=1e-10,
    )


def _rigid_pose():
    """Construct the exact target triangle independently of a constraint solver."""
    oh, hh = 0.09572, 0.15139006545247014
    theta = 2 * np.arcsin(hh / (2 * oh))
    return np.array(
        [[0, 0, 0], [oh, 0, 0], [oh * np.cos(theta), oh * np.sin(theta), 0]]
    )


def test_rigid_water_offset_even_on_the_constraint_surface(saved_water):
    pytest.importorskip("openmm")
    model, order, saved, _ = saved_water
    poses = np.array([_rigid_pose(), [[0, 0, 0], [0.1, 0, 0], [-0.04, 0.091, 0]]])
    energies, forces = _compare(model, saved, poses, order, n_constraints=3)
    default = model.to_openmm_system(combine_nonbonded_forces=True)
    baseline, default_forces, _ = _measure(default, poses)
    np.testing.assert_array_equal(baseline, 0)
    np.testing.assert_array_equal(default_forces, 0)

    # Literal OFFXML constants in kcal/mol, angstroms and radians.
    # There are two identical OH stretches. All three pairs are excluded.
    for xyz, energy in zip(poses, energies, strict=True):
        u, v = (xyz[1:] - xyz[0]) * 10
        lengths = np.linalg.norm([u, v], axis=1)
        angle = np.arctan2(np.linalg.norm(np.cross(u, v)), u @ v)
        stretch = 1141.303841414 * np.sum((lengths - 0.9711625418245) ** 2)
        bend = 208.3323698809 * (angle - np.deg2rad(108.6776125931)) ** 2
        assert energy == pytest.approx(0.5 * 4.184 * (stretch + bend), rel=0, abs=1e-10)
    assert energies[0] == pytest.approx(3.2258269938, rel=0, abs=1e-10)
    # Cartesian gradients are large, yet translations and rotations do no work.
    assert np.max(np.abs(forces[0])) > 800
    np.testing.assert_allclose(forces[0].sum(axis=0), 0, atol=1e-10)
    np.testing.assert_allclose(
        np.cross(poses[0, order], forces[0]).sum(axis=0), 0, atol=1e-10
    )


def test_two_rigid_waters_have_the_same_interaction_energy_change(constrained_field):
    pytest.importorskip("openmm")
    molecule = toolkit.Molecule.from_smiles("O")
    molecule.partial_charges = np.array([-0.834, 0.417, 0.417]) * unit.elementary_charge
    topology = toolkit.Topology.from_molecules([molecule, molecule])
    model = constrained_field.create_interchange(
        topology, charge_from_molecules=[molecule]
    )
    order = [3, 0, 4, 1, 5, 2]
    moved = msm.permute_atoms(msm.convert(topology), order)
    table, report = read(moved, model, atom_to_particle=order, return_report=True)
    assert report["n_constrained_harmonic_bonds"] == 4
    assert report["n_constrained_harmonic_angles"] == 2
    water = _rigid_pose()
    poses = np.stack([np.vstack([water, water + [x, 0.06, 0.08]]) for x in (0.33, 0.5)])
    energies, forces = _compare(model, table, poses, order, n_constraints=6)
    default = model.to_openmm_system(combine_nonbonded_forces=True)
    reference, raw, _ = _measure(default, poses)
    assert np.ptp(reference) > 7
    np.testing.assert_allclose(
        energies - reference, 2 * 3.225826993813909, rtol=0, atol=1e-10
    )
    # The retained internal forces sum to zero separately on each water.
    difference = forces[:, table["particle_to_atom"]] - raw
    np.testing.assert_allclose(
        difference.reshape(2, 2, 3, 3).sum(axis=2), 0, atol=1e-10
    )


def test_constraint_evidence_follows_live_assignments(rigid_water):
    recorda = pytest.importorskip("recorda")
    source, model = rigid_water
    args = dict(atom_to_particle=np.arange(3), return_report=True)
    (table, report), view = read(source, model, **args, return_recorda=True)
    journal = recorda.inspect_operation(view.journal_path, view.operation_id)
    op = next(op for op in journal.operations if op["id"] == view.operation_id)
    assert op["outputs"]["particle_transfer"] == report
    assert report["constraint_policy"] == "retain_all_assigned_terms"
    constraints = model["Constraints"]
    hh = next(k for k in constraints.key_map if k.atom_indices == (1, 2))
    params = constraints.potentials[constraints.key_map[hh]].parameters
    original = params["distance"]
    params["distance"] = original.to("nanometer")
    _, converted = read(source, model, **args)
    assert (
        converted["particle_parameters_sha256"] == report["particle_parameters_sha256"]
    )
    params["distance"] = 0.15 * unit.nanometer
    _, changed = read(source, model, **args)
    assert changed["particle_parameters_sha256"] != report["particle_parameters_sha256"]
    assert changed["chemical_graph_sha256"] == report["chemical_graph_sha256"]
    assert changed["n_constrained_harmonic_angles"] == 1
    assert 0.15 not in msm.pyunitwizard.get_value(
        table["distance_constraints"]["distance"], to_unit="nm"
    )
    del constraints.key_map[hh]
    _, partial = read(source, model, **args)
    assert (
        partial["n_distance_constraints"]
        == partial["n_constrained_harmonic_bonds"]
        == 2
    )
    assert partial["n_constrained_harmonic_angles"] == 0
    assert partial["n_harmonic_angles"] == 1


@pytest.mark.parametrize(
    "invalid",
    [
        None,
        0.15,
        1 * unit.picosecond,
        0 * unit.nanometer,
        -1 * unit.angstrom,
        np.nan * unit.angstrom,
        [1.5] * unit.angstrom,
    ],
)
def test_invalid_constraint_targets_are_rejected(rigid_water, invalid):
    source, model = rigid_water
    potential = next(iter(model["Constraints"].potentials.values()))
    potential.parameters["distance"] = invalid
    with pytest.raises(StructuralInconsistencyError) as exc:
        read(source, model, atom_to_particle=np.arange(3))
    assert exc.value.extra["openff_transfer"]["reason"] == "invalid_assignment"
    assert source.molecular_mechanics.n_particles is None


@pytest.fixture
def impossible_triangle(rigid_water):
    source, model = rigid_water
    constraints = model["Constraints"]
    key = next(k for k in constraints.key_map if k.atom_indices == (1, 2))
    constraints.potentials[constraints.key_map[key]].parameters["distance"] = (
        2 * unit.angstrom
    )
    return source, model


def test_impossible_harmonic_triangle_is_rejected_before_engine_use(
    impossible_triangle,
):
    with pytest.raises(StructuralInconsistencyError, match="triangle"):
        read(*impossible_triangle, atom_to_particle=np.arange(3))


@pytest.mark.parametrize("capture", [True, False])
def test_recorda_identifies_invalid_constraints(impossible_triangle, tmp_path, capture):
    _check_rejection(
        *impossible_triangle, np.arange(3), "invalid_constraints", tmp_path, capture
    )
