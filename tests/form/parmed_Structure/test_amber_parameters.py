"""Read the effective AMBER particle table independently of an energy engine."""

from collections import Counter

import numpy as np
import pytest

from molsysmt import pyunitwizard as puw
from molsysmt.form.parmed_Structure._amber_parameters import read_amber_parameters


def test_amber_terms_keep_order_multiplicity_and_zero_amplitude_carriers(
    leap_peptide, monkeypatch
):
    parm = leap_peptide("ACE ALA NME")

    def unexpected_engine(*args, **kwargs):
        pytest.fail("Reading parameter columns must not create an engine System.")

    monkeypatch.setattr(parm, "createSystem", unexpected_engine)
    original = np.array(parm.coordinates, copy=True)
    table = read_amber_parameters(parm)
    np.testing.assert_array_equal(table["atom_to_particle"], np.arange(22))
    np.testing.assert_array_equal(table["particle_to_atom"], np.arange(22))
    assert len(table["harmonic_bonds"]["particle_indices"]) == 21
    assert len(table["harmonic_angles"]["particle_indices"]) == 36
    assert table["virtual_sites"] == []
    assert table["distance_constraints"]["particle_indices"].shape == (0, 2)

    torsions = table["periodic_torsions"]
    assert Counter(torsions["kind"]) == {"proper": 63, "improper": 4}
    assert np.count_nonzero(puw.get_value(torsions["amplitude"])) == 42
    for i, t in enumerate(parm.dihedrals):
        assert torsions["kind"][i] == ("improper" if t.improper else "proper")
        np.testing.assert_array_equal(
            torsions["particle_indices"][i],
            [t.atom1.idx, t.atom2.idx, t.atom3.idx, t.atom4.idx],
        )
        assert torsions["periodicity"][i] == t.type.per
    np.testing.assert_allclose(
        puw.get_value(torsions["phase"], to_unit="degree"),
        [t.type.phase for t in parm.dihedrals],
        rtol=0,
        atol=1e-12,
    )

    exceptions = table["exceptions"]
    assert exceptions["particle_pairs"].shape == (98, 2)
    indices = {tuple(pair): i for i, pair in enumerate(exceptions["particle_pairs"])}
    products = puw.get_value(
        exceptions["charge_product"], to_unit="elementary_charge**2"
    )
    assert np.count_nonzero(products) == 41
    zeros = [t for t in parm.dihedrals if not t.ignore_end and t.type.phi_k == 0]
    assert len(zeros) == 17
    for t in zeros:
        pair = tuple(sorted((t.atom1.idx, t.atom4.idx)))
        assert products[indices[pair]] == pytest.approx(
            t.atom1.charge * t.atom4.charge / 1.2
        )
    table["charge"][0] += puw.quantity(1.0, "elementary_charge")
    assert parm.atoms[0].charge == pytest.approx(0.1123)
    np.testing.assert_array_equal(parm.coordinates, original)


def test_direct_reader_takes_effective_values_without_rounding(leap_peptide):
    parm = leap_peptide("ACE ALA NME")
    parm.atoms[0].charge = -0.123456789012
    term = next(t for t in parm.dihedrals if not t.ignore_end and t.type.phi_k == 0)
    term.type.scee, term.type.scnb = 1.6, 3.0
    table = read_amber_parameters(parm)
    assert (
        puw.get_value(table["charge"], to_unit="elementary_charge")[0]
        == parm.atoms[0].charge
    )
    block = table["exceptions"]
    pair = sorted([term.atom1.idx, term.atom4.idx])
    i = block["particle_pairs"].tolist().index(pair)
    assert puw.get_value(block["charge_product"], to_unit="elementary_charge**2")[
        i
    ] == pytest.approx(term.atom1.charge * term.atom4.charge / 1.6)
    assert puw.get_value(block["epsilon"], to_unit="kcal/mol")[i] == pytest.approx(
        np.sqrt(term.atom1.epsilon_14 * term.atom4.epsilon_14) / 3.0
    )


@pytest.mark.parametrize(
    "case, message",
    [
        ("charge", "charge assignment"),
        ("lj", "Lennard-Jones parameters"),
        ("bond", "bonded parameters"),
        ("deleted_angle", "term counts"),
        ("deleted_torsion", "term counts"),
        ("no_exclusions", "exclusion counts"),
        ("multiple", "individual Fourier terms"),
        ("scale", "scaling divisors"),
        ("missing_14", "dihedrals"),
        ("missing_pair", "exclusions disagree"),
        ("duplicate", "exclusions disagree"),
        ("pair_override", "without pair overrides"),
        ("12-6-4", "without pair overrides"),
        ("cmap", "cmaps"),
        ("box", "nonperiodic"),
    ],
)
def test_incomplete_or_unsupported_input_never_yields_a_partial_model(
    leap_peptide, case, message
):
    parm = leap_peptide("ACE ALA NME")
    if case == "charge":
        parm.atoms[0].charge = None
        parm.atoms[0].atom_type.charge = None
    elif case == "lj":
        parm.atoms[0].atom_type.epsilon = None
    elif case == "bond":
        parm.bonds[0].type = None
    elif case == "deleted_angle":
        parm.angles.pop()
    elif case == "deleted_torsion":
        parm.dihedrals.remove(next(t for t in parm.dihedrals if t.ignore_end))
    elif case == "no_exclusions":
        del parm.parm_data["EXCLUDED_ATOMS_LIST"]
    elif case == "multiple":
        from parmed.topologyobjects import DihedralTypeList

        parm.dihedrals[0].type = DihedralTypeList([parm.dihedrals[0].type])
    elif case in {"scale", "missing_14"}:
        term = next(t for t in parm.dihedrals if not t.ignore_end and t.type.phi_k == 0)
        if case == "scale":
            term.type.scnb = 0
        else:
            term.ignore_end = True
    elif case == "missing_pair":
        counts = parm.parm_data["NUMBER_EXCLUDED_ATOMS"]
        counts[0] -= 1
        parm.parm_data["EXCLUDED_ATOMS_LIST"].pop(0)
    elif case == "duplicate":
        entries = parm.parm_data["EXCLUDED_ATOMS_LIST"]
        entries[1] = entries[0]
    elif case == "pair_override":
        data = parm.parm_data
        pair = data["NONBONDED_PARM_INDEX"][1] - 1
        data["LENNARD_JONES_ACOEF"][pair] *= 1.5
    elif case == "12-6-4":
        parm.parm_data["LENNARD_JONES_CCOEF"] = [1.0] * len(
            parm.parm_data["LENNARD_JONES_ACOEF"]
        )
    elif case == "cmap":
        from parmed.topologyobjects import Cmap

        parm.cmaps.append(Cmap(*parm.atoms[:5]))
    elif case == "box":
        parm.box = np.array([20.0, 20.0, 20.0, 90.0, 90.0, 90.0])
    with pytest.raises(ValueError, match=message):
        read_amber_parameters(parm)


def test_mapped_table_checks_the_selected_state_and_survives_coordinate_edits(
    leap_peptide, tmp_path
):
    import molsysmt as msm

    parm = leap_peptide("ACE ALA ALA NME")
    original = msm.build.build_peptide("AceAlaAlaNme")
    # The unpermuted construction has the same order here. Use an independent
    # non-self-inverse permutation to detect a reversed map or sorted groups.
    assert [(a.residue.idx, a.name) for a in parm.atoms] == [
        (a.group_index, a.atom_name) for a in original.topology.atoms.itertuples()
    ]
    order = np.roll(np.arange(len(parm.atoms)), 5)
    source = msm.permute_atoms(original, order)
    before = puw.get_value(source.structures.coordinates, to_unit="nm").copy()
    states = source.chemical_states
    second = states.append_state()
    endpoints = states.get_bonds(chemical_state=0)[["atom1_index", "atom2_index"]]
    states.add_bonds(endpoints.to_numpy(dtype=int), chemical_state=second)
    states.remove_bonds([0], chemical_state=0)
    with pytest.raises(ValueError, match="bond"):
        read_amber_parameters(parm, reference=source, chemical_state=0)
    table = read_amber_parameters(parm, reference=source, chemical_state=second)
    assert source.molecular_mechanics.n_particles is None
    np.testing.assert_array_equal(
        before, puw.get_value(source.structures.coordinates, to_unit="nm")
    )
    np.testing.assert_array_equal(table["atom_to_particle"], order)
    np.testing.assert_array_equal(table["particle_to_atom"], np.argsort(order))
    np.testing.assert_array_equal(
        puw.get_value(table["charge"], to_unit="elementary_charge")[order],
        [parm.atoms[i].charge for i in order],
    )

    msm.set(source, particle_parameters=table)
    index = source.save_mechanical_parameters(chemical_state=second)
    msm.set(source, particle_parameters=None)
    msm.set(source, coordinates=puw.quantity(before + 2, "nm"))
    path = tmp_path / "mapped.h5msm"
    msm.convert(source, to_form=path)
    reopened = msm.h5msm.read(path)
    saved, report = reopened.get_mechanical_parameters(index, return_report=True)
    assert report["chemical_state_index"] == second and report["status"] == "matched"
    np.testing.assert_array_equal(saved.particle_parameters["atom_to_particle"], order)
    msm.set(reopened, chemical_state=second, selection=[1], formal_charge=[1])
    missing, report = reopened.get_mechanical_parameters(index, return_report=True)
    assert missing is None and report["reason"] == "changed_formal_charge"


@pytest.mark.parametrize(
    "fault, reason",
    [
        ("duplicate", "duplicate atom names"),
        ("element", "elements"),
        ("different_group", "group"),
        ("wrong_endpoint", "bond"),
        ("dative", "covalent"),
        ("isotope", "isotope"),
        ("formal_charge", "formal charge"),
        ("stale_names", "inventory"),
        ("stale_group", "inventory"),
        ("stale_element", "inventory"),
        ("no_element", "inventory"),
        ("wrong_lj_index", "inventory"),
        ("stale_angle", "angles"),
        ("stale_torsion", "dihedrals"),
    ],
)
def test_amber_mapping_rejects_mismatches_without_editing_the_carrier(
    leap_peptide, fault, reason
):
    import molsysmt as msm
    from molsysmt._private.smonitor import StructuralInconsistencyError

    parm = leap_peptide("ACE ALA NME")
    source = msm.build.build_peptide("AceAlaNme")
    atoms = source.topology.atoms
    if fault == "duplicate":
        atoms.loc[0, "atom_name"] = atoms.loc[2, "atom_name"]
    elif fault == "element":
        atoms.loc[0, "atom_type"] = "C"
    elif fault == "different_group":
        source.topology.groups.loc[1, "group_name"] = "GLY"
    elif fault == "wrong_endpoint":
        source.chemical_states.remove_bonds([0])
        source.chemical_states.add_bonds([[0, 4]])
    elif fault == "dative":
        bonds = source.chemical_states.get_bonds()
        bonds["bond_type"] = "covalent"
        bonds.loc[0, "bond_type"] = "dative"
        source.chemical_states._set_chemical_state_bonds(bonds)
    elif fault == "isotope":
        atoms.loc[0, "isotope"] = 2
    elif fault == "formal_charge":
        parm.atoms[0].formal_charge = 0
        msm.set(source, selection=[0], formal_charge=[1])
    elif fault == "stale_names":
        # Two equivalent methyl H atoms have the same element and bonds.
        parm.atoms[0].name, parm.atoms[2].name = parm.atoms[2].name, parm.atoms[0].name
    elif fault == "stale_group":
        parm.parm_data["RESIDUE_POINTER"][1] += 1
    elif fault == "stale_element":
        parm.parm_data["ATOMIC_NUMBER"][0] = 6
    elif fault == "no_element":
        del parm.parm_data["ATOMIC_NUMBER"]
    elif fault == "wrong_lj_index":
        parm.atoms[0].nb_idx = parm.atoms[1].nb_idx
    elif fault == "stale_angle":
        parm.angles[0].atom1 = parm.atoms[-1]
    elif fault == "stale_torsion":
        parm.dihedrals[0].atom2 = parm.atoms[-1]
    with pytest.raises((ValueError, StructuralInconsistencyError), match=reason):
        read_amber_parameters(parm, reference=source, chemical_state=0)
    assert source.molecular_mechanics.n_particles is None
    assert source.molecular_mechanics.n_parameter_sets == 0


def test_two_readers_of_dry_pentalanine_require_explicit_cap_matching(dry_pentalanine):
    import molsysmt as msm
    from molsysmt._private.smonitor import StructuralInconsistencyError

    pytest.importorskip("openmm")
    parmed = pytest.importorskip("parmed")
    path, _ = dry_pentalanine
    parm = parmed.load_file(str(path))
    original = msm.convert(path)
    assert original.structures.n_structures == 0
    raw = [a.name for a in parm.atoms]
    native = original.topology.atoms.atom_name.tolist()
    assert [
        (i, a, b) for i, (a, b) in enumerate(zip(raw, native, strict=True)) if a != b
    ] == [
        (0, "HH31", "H1"),
        (2, "HH32", "H2"),
        (3, "HH33", "H3"),
        (58, "CH3", "C"),
        (59, "HH31", "H1"),
        (60, "HH32", "H2"),
        (61, "HH33", "H3"),
    ]
    order = np.roll(np.arange(62), 11)
    # Exchange two equivalent H sites within a methyl to defeat a positional guess.
    order[[11, 13]] = order[[13, 11]]
    source = msm.permute_atoms(original, order)
    with pytest.raises(StructuralInconsistencyError, match="atom-name sets differ"):
        read_amber_parameters(parm, reference=source)
    table = read_amber_parameters(parm, reference=source, match_terminal_caps=True)
    np.testing.assert_array_equal(table["atom_to_particle"], order)
    assert [a.name for a in parm.atoms] == raw
    assert source.topology.atoms.atom_name.tolist() == [native[i] for i in order]
    from molsysmt.native import MolecularMechanics

    model = MolecularMechanics(particle_parameters=table)
    term = next(
        t
        for t in parm.dihedrals
        if not t.ignore_end and 0 in (t.atom1.idx, t.atom4.idx)
    )
    pair = [term.atom1.idx, term.atom4.idx]
    query = np.argsort(order)[pair].tolist()
    report = msm.molecular_mechanics.get_non_bonded_pair_parameters(
        model, atom_pairs=[query]
    )
    (row,) = report["pairs"]
    assert row["particle_indices"] == pair and row["classification"] == "modified"
    assert row["charge_product_e2"] == pytest.approx(
        term.atom1.charge * term.atom4.charge / term.type.scee
    )

    # A mixed layout has the same atoms and edges but no catalogue entry.
    source.topology.atoms.loc[np.argsort(order)[0], "atom_name"] = "HH31"
    with pytest.raises(ValueError, match="complete catalogued ACE"):
        read_amber_parameters(parm, reference=source, match_terminal_caps=True)


def test_mapped_native_caps_and_saved_record_use_the_actual_atom_order(
    leap_peptide, tmp_path, monkeypatch
):
    import molsysmt as msm
    from molsysmt._private.smonitor import StructuralInconsistencyError

    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "journals"))
    parm = leap_peptide("ACE ALA GLY NME")
    peptide = msm.build.build_peptide("AG")
    msm.set(peptide, atom_ff_type=None)
    source = msm.build.add_missing_terminal_cappings(
        peptide, N_terminal="ACE", C_terminal="NME"
    )
    with pytest.raises(StructuralInconsistencyError, match="atom-name sets differ"):
        read_amber_parameters(parm, reference=source)
    table = read_amber_parameters(parm, reference=source, match_terminal_caps=True)
    names = source.topology.atoms.atom_name.to_numpy()
    for label, expected in [("HH31", "H1"), ("HH32", "H2"), ("HH33", "H3")]:
        (atom,) = np.flatnonzero(names == label)
        particle = parm.atoms[table["atom_to_particle"][atom]]
        assert particle.name == expected and particle.residue.idx == 0

    msm.set(source, particle_parameters=table)
    index, receipt = source.save_mechanical_parameters(
        chemical_state=0, return_recorda=True
    )
    journal = recorda.inspect_operation(receipt.journal_path, receipt.operation_id)
    facts = journal.operations[0]["outputs"]["mechanical_parameter_set"]
    saved, report = source.get_mechanical_parameters(index, return_report=True)
    assert facts["chemical_state_index"] == 0
    assert facts["binding_sha256"] == report["binding_sha256"]
    assert facts["parameters_sha256"] == report["parameters_sha256"]
    np.testing.assert_array_equal(
        saved.particle_parameters["atom_to_particle"], table["atom_to_particle"]
    )
    # A later edit invalidates the saved binding, while the snapshot is intact.
    source.chemical_states.remove_bonds([0])
    (missing, stale), receipt = source.get_mechanical_parameters(
        index, return_report=True, return_recorda=True
    )
    assert missing is None and stale["reason"] == "changed_chemical_graph"
    journal = recorda.inspect_operation(receipt.journal_path, receipt.operation_id)
    rejected = journal.operations[0]["outputs"]["mechanical_parameter_set"]
    assert (
        rejected["binding_sha256"] == facts["binding_sha256"]
        and rejected["status"] == "stale"
    )


def test_mapped_amber_accepts_coefficient_edits_and_rejects_reassignment(leap_peptide):
    import molsysmt as msm

    parm = leap_peptide("ACE ALA NME")
    source = msm.build.build_peptide("AceAlaNme")
    term = parm.angles[0]
    term.type.k += 1.0
    parm.angles.reverse()
    table = read_amber_parameters(parm, reference=source)
    constants = puw.get_value(
        table["harmonic_angles"]["force_constant"], to_unit="kcal/mol/radian**2"
    )
    assert constants[-1] == pytest.approx(2 * term.type.k)
    term.type = next(t for t in parm.angle_types if t is not term.type)
    with pytest.raises(ValueError, match="angles"):
        read_amber_parameters(parm, reference=source)
