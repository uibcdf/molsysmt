"""Check parameterized AMBER import through the public API."""

import numpy as np
import pytest

import molsysmt as msm


@pytest.fixture(autouse=True)
def _isolate_amber_journals(monkeypatch, tmp_path):
    """Keep AMBER test receipts out of the developer's Recorda history."""
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "journals"))


def test_v1_map_digest_uses_source_size_and_ordered_integer_indices():
    from molsysmt._private.atom_maps import map_sha256

    mapping = dict(n_source_atoms=5, output_to_source_atom_indices=np.array([3, 0, 2]))
    expected = "105aa25aa040ede286aec31c687f543a139622bed8694016d476f8bd49c106a6"
    assert map_sha256(mapping) == expected
    assert map_sha256(dict(mapping, n_source_atoms=6)) != expected
    mapping["output_to_source_atom_indices"] = np.array([0, 3, 2])
    assert map_sha256(mapping) != expected


@pytest.fixture
def dry_amber(dry_pentalanine):
    pytest.importorskip("openmm")
    path, parameters = dry_pentalanine
    carrier, atom_map = _mapped_carrier(path)
    return path, carrier, atom_map, parameters


def _mapped_carrier(path):
    carrier = msm.convert(path)
    n_atoms = msm.get(carrier, n_atoms=True)
    carrier.structures.coordinates = msm.pyunitwizard.quantity(
        np.zeros((3, n_atoms, 3)), "nm"
    )
    indices = np.arange(n_atoms)
    atom_map = dict(
        schema="molsysmt.atom_map@1",
        n_source_atoms=n_atoms,
        n_output_atoms=n_atoms,
        output_to_source_atom_indices=indices.copy(),
        source_to_output_atom_indices=indices.copy(),
    )
    return carrier, atom_map


@pytest.mark.parametrize("key", ["a", "b"])
def test_amber_rejects_lost_pair_and_accepts_retained_table(
    leap_peptide, tmp_path, key
):
    """A pair-specific coefficient must survive compilation even below 1e-6."""
    import re
    from hashlib import sha256

    openmm = pytest.importorskip("openmm")
    parmed = pytest.importorskip("parmed")
    import recorda

    from molsysmt._private.smonitor import StructuralInconsistencyError

    leap_peptide("ACE ALA NME")
    original = tmp_path / "oracle.prmtop"
    carrier, mapping = _mapped_carrier(original)
    receive = msm.third_party.openmm.amber.import_amber_model
    report = receive(carrier, original, mapping)["report"]["lennard_jones"]
    assert report["representation"] == "lorentz-berthelot"
    assert 0 < report[key]["max_error_fraction"] <= 1

    raw = parmed.amber.AmberFormat(str(original))
    data = raw.parm_data
    name = f"LENNARD_JONES_{key.upper()}COEF"
    slot = data["NONBONDED_PARM_INDEX"][1] - 1
    coefficient = data[name][slot]
    changed = tmp_path / "changed.prmtop"
    data[name][slot] = coefficient * (1 + 5e-7)
    raw.write_parm(str(changed))
    journal = tmp_path / "lost.jsonl"
    policy = recorda.CapturePolicy(profiles=["molecular_mechanics"], outputs=True)
    with recorda.session("lost", path=journal, capture_policy=policy):
        with pytest.raises(
            StructuralInconsistencyError, match="allowed precision"
        ) as failure:
            receive(carrier, changed, mapping, return_recorda=True)
    oid = re.search(r"operation_id=([0-9a-f-]+)", str(failure.value.__notes__))[1]
    rejection = recorda.inspect_operation(journal, oid).operations[0]["outputs"][
        "rejection"
    ]
    assert rejection["topology_sha256"] == sha256(changed.read_bytes()).hexdigest()
    assert rejection["reason"] == "changed_coefficients"
    evidence = rejection["lennard_jones"][key]
    assert evidence["amber_type_ids"] == [1, 2]
    assert 4.9e-7 < evidence["max_relative_error"] < 5.1e-7
    assert evidence["max_error_fraction"] > 1

    data[name][slot] = coefficient * (1 + 5e-5)
    raw.write_parm(str(changed))
    model = receive(carrier, changed, mapping)
    lj = model["report"]["lennard_jones"]
    assert lj["representation"] == "tabulated"
    assert lj[key]["max_relative_error"] < 1e-14
    # Inspect the actual coefficient at the edited slot in OpenMM units.
    (force,) = [
        f
        for f in model["system"].getForces()
        if isinstance(f, openmm.CustomNonbondedForce)
    ]
    table = force.getTabulatedFunction(0 if key == "a" else 1)
    value = table.getFunctionParameters()[2][1]
    observed = value**2 / (4.184e-12) if key == "a" else value / (4.184e-6)
    assert observed == pytest.approx(float(f"{data[name][slot]:16.8E}"), rel=1e-14)


@pytest.mark.parametrize("override", [False, True])
def test_amber_extra_inverse_fourth_term_does_not_hide_12_6_pairs(
    leap_peptide, tmp_path, override
):
    pytest.importorskip("openmm")
    parmed = pytest.importorskip("parmed")

    leap_peptide("ACE ALA NME")
    path = tmp_path / "oracle.prmtop"
    carrier, mapping = _mapped_carrier(path)
    raw = parmed.amber.AmberFormat(str(path))
    data = raw.parm_data
    c = [0.0] * len(data["LENNARD_JONES_ACOEF"])
    c[0] = 0.05
    raw.add_flag("LENNARD_JONES_CCOEF", "5E16.8", data=c)
    if override:
        data["LENNARD_JONES_ACOEF"][data["NONBONDED_PARM_INDEX"][1] - 1] *= 1.05
    changed = tmp_path / "changed.prmtop"
    raw.write_parm(str(changed))
    model = msm.third_party.openmm.amber.import_amber_model(carrier, changed, mapping)
    lj = model["report"]["lennard_jones"]
    assert lj["representation"] == ("tabulated" if override else "lorentz-berthelot")
    assert lj["a"]["max_error_fraction"] <= 1


def test_incorrect_explicit_coefficient_is_rejected(dry_amber, monkeypatch):
    import openmm
    from openmm import app

    from molsysmt._private.smonitor import StructuralInconsistencyError

    path, carrier, mapping, _ = dry_amber
    create = app.AmberPrmtopFile.createSystem

    def change_diagonal(self, *args, **kwargs):
        system = create(self, *args, **kwargs)
        (force,) = [
            f for f in system.getForces() if isinstance(f, openmm.CustomNonbondedForce)
        ]
        table = force.getTabulatedFunction(1)
        width, height, values = table.getFunctionParameters()
        changed = np.array(values)
        i = np.flatnonzero(changed.reshape(width, height).diagonal())[0]
        changed[i * (width + 1)] *= 1 + 1e-10
        table.setFunctionParameters(width, height, changed)
        return system

    monkeypatch.setattr(app.AmberPrmtopFile, "createSystem", change_diagonal)
    with pytest.raises(
        StructuralInconsistencyError, match="allowed precision"
    ) as failure:
        msm.third_party.openmm.amber.import_amber_model(carrier, path, mapping)
    lj = failure.value.extra["amber_lj_rejection"]["lennard_jones"]
    assert lj["representation"] == "tabulated"
    assert lj["b"]["max_relative_error"] == pytest.approx(1e-10, rel=1e-4)


def test_unavailable_openmm_amber_reader_evidence_is_rejected(dry_amber, monkeypatch):
    from openmm import app

    from molsysmt._private.smonitor import StructuralInconsistencyError

    path, carrier, mapping, _ = dry_amber
    create = app.AmberPrmtopFile.createSystem

    def drop_loader(self, *args, **kwargs):
        system = create(self, *args, **kwargs)
        del self._prmtop
        return system

    monkeypatch.setattr(app.AmberPrmtopFile, "createSystem", drop_loader)
    with pytest.raises(StructuralInconsistencyError, match="Cannot verify") as failure:
        msm.third_party.openmm.amber.import_amber_model(carrier, path, mapping)
    assert isinstance(failure.value.__cause__, AttributeError)
    assert (
        failure.value.extra["amber_lj_rejection"]["reason"]
        == "unverifiable_coefficients"
    )


def test_received_parameters_and_file_backed_structure_order(dry_amber, tmp_path):
    import json
    from hashlib import sha256

    import openmm
    from openmm import unit

    path, carrier, atom_map, source = dry_amber
    file = tmp_path / "carrier.h5msm"
    msm.h5msm.write(carrier, file)
    result = msm.molecular_mechanics.import_amber_model(
        file, path, atom_map, structure_indices=[2, 0, 2]
    )
    model, report = result["system"], result["report"]
    effective = report["effective"]
    assert report["structure_indices"] == [2, 0, 2]
    assert report["chemical_state_index"] == 0
    assert report["topology_sha256"] == sha256(path.read_bytes()).hexdigest()
    payload = [len(source.atoms), list(range(len(source.atoms)))]
    assert report["atom_map_sha256"] == sha256(json.dumps(payload).encode()).hexdigest()
    assert model.getNumParticles() == len(source.atoms) == effective["n_particles"]
    assert model.getNumConstraints() == 0
    assert not model.usesPeriodicBoundaryConditions()
    assert any(
        isinstance(force, openmm.CustomNonbondedForce) for force in model.getForces()
    )
    assert (
        len({force.getForceGroup() for force in model.getForces()})
        == model.getNumForces()
    )
    gb = model.getForce(report["gbsa_group"])
    assert isinstance(gb, openmm.GBSAOBCForce)
    assert gb.getNonbondedMethod() == gb.NoCutoff
    assert (gb.getSoluteDielectric(), gb.getSolventDielectric()) == (1.0, 78.5)
    coeff = gb.getSurfaceAreaEnergy().value_in_unit(
        unit.kilojoule_per_mole / unit.nanometer**2
    )
    assert coeff == pytest.approx(2.25936, abs=1e-10)
    np.testing.assert_allclose(
        effective["gb_charge_e"], source.parm_data["CHARGE"], atol=1e-8, rtol=0
    )
    np.testing.assert_allclose(
        effective["gb_radius_nm"],
        np.asarray(source.parm_data["RADII"]) / 10,
        atol=1e-15,
        rtol=0,
    )
    np.testing.assert_array_equal(effective["gb_screen"], source.parm_data["SCREEN"])
    for direction in ("output_to_source_atom_indices", "source_to_output_atom_indices"):
        np.testing.assert_array_equal(
            result["atom_map"][direction], atom_map[direction]
        )
        assert not np.shares_memory(result["atom_map"][direction], atom_map[direction])


def test_inconsistent_mapped_particle_labels_are_rejected(dry_amber):
    path, carrier, atom_map, _ = dry_amber
    for direction in ("output_to_source_atom_indices", "source_to_output_atom_indices"):
        indices = atom_map[direction]
        indices[[0, 1]] = indices[[1, 0]]
    with pytest.raises(
        msm.StructuralInconsistencyError, match="particle names or elements"
    ):
        msm.molecular_mechanics.import_amber_model(carrier, path, atom_map)


def test_import_uses_the_assigned_state_graph(dry_amber):
    path, carrier, atom_map, parameters = dry_amber
    assigned = carrier.chemical_states.append_state()
    carrier.chemical_states.add_bonds(
        [[bond.atom1.idx, bond.atom2.idx] for bond in parameters.bonds][1:],
        chemical_state=assigned,
    )
    msm.set(carrier, structure_chemical_state_index=[0, 1, None])
    with pytest.raises(msm.StructuralInconsistencyError, match="one chemical state"):
        msm.molecular_mechanics.import_amber_model(carrier, path, atom_map)
    with pytest.raises(
        msm.StructuralInconsistencyError, match="assigned carrier graph"
    ):
        msm.molecular_mechanics.import_amber_model(
            carrier, path, atom_map, structure_indices=[1]
        )


@pytest.mark.parametrize(
    "family", ["charge", "gb", "bond", "cross_lj", "exclusion", "scaled_14", "improper"]
)
def test_parameter_inheritance_reports_changed_terms(dry_amber, tmp_path, family):
    from itertools import combinations

    import openmm
    from parmed.amber import AmberFormat
    from parmed.constants import PrmtopPointers

    path, carrier, atom_map, _ = dry_amber
    receive = msm.molecular_mechanics.import_amber_model
    compare = msm.molecular_mechanics.compare_amber_parameter_inheritance
    reference = receive(carrier, path, atom_map)
    unchanged = compare(reference, receive(carrier, path, atom_map))
    assert unchanged["inherited"]
    assert unchanged["checked"]["n_accessible_lj_pairs"] > 1
    raw = AmberFormat(str(path))
    data = raw.parm_data
    if family == "charge":
        data["CHARGE"][0] += 0.02
        expected = "particle_parameters"
    elif family == "gb":
        data["RADII"][0] += 0.02
        data["SCREEN"][0] += 0.01
        expected = "particle_parameters"
    elif family == "bond":
        data["BOND_EQUIL_VALUE"][0] += 0.02
        expected = "bond"
    elif family in {"cross_lj", "exclusion"}:
        nb = next(
            f
            for f in reference["system"].getForces()
            if isinstance(f, openmm.NonbondedForce)
        )
        excluded = {
            frozenset(nb.getExceptionParameters(i)[:2])
            for i in range(nb.getNumExceptions())
        }
        types = data["ATOM_TYPE_INDEX"]
        first, second = next(
            (i, j)
            for i, j in combinations(range(len(types)), 2)
            if types[i] != types[j] and {i, j} not in excluded
        )
        if family == "cross_lj":
            n_types = data["POINTERS"][PrmtopPointers.NTYPES]
            offset = (types[first] - 1) * n_types + types[second] - 1
            parameter = data["NONBONDED_PARM_INDEX"][offset] - 1
            data["LENNARD_JONES_ACOEF"][parameter] *= 1.1
            expected = "lennard_jones_12_6"
        else:
            excluded_counts = data["NUMBER_EXCLUDED_ATOMS"]
            position = sum(excluded_counts[: first + 1])
            data["EXCLUDED_ATOMS_LIST"].insert(position, second + 1)
            excluded_counts[first] += 1
            data["POINTERS"][PrmtopPointers.NEXT] += 1
            expected = "exclusion"
    elif family == "scaled_14":
        size = len(data["DIHEDRAL_FORCE_CONSTANT"])
        if "SCEE_SCALE_FACTOR" not in data:
            raw.add_flag("SCEE_SCALE_FACTOR", "5E16.8", data=[1.2] * size)
        data["SCEE_SCALE_FACTOR"][:] = [1.7] * size
        expected = "scaled_14"
    else:
        terms = data["DIHEDRALS_INC_HYDROGEN"] + data["DIHEDRALS_WITHOUT_HYDROGEN"]
        index = next(
            i
            for i in range(0, len(terms), 5)
            if terms[i + 2] < 0 and terms[i + 3] < 0 and terms[i] and terms[i + 1]
        )
        terms[index], terms[index + 1] = terms[index + 1], terms[index]
        split = len(data["DIHEDRALS_INC_HYDROGEN"])
        data["DIHEDRALS_INC_HYDROGEN"] = terms[:split]
        data["DIHEDRALS_WITHOUT_HYDROGEN"] = terms[split:]
        expected = "improper"
    changed = tmp_path / "changed.prmtop"
    raw.write_parm(str(changed))
    verdict = compare(reference, receive(carrier, changed, atom_map))
    differences = [d for d in verdict["differences"] if d["kind"] == expected]
    assert not verdict["inherited"] and differences
    if family == "improper":
        assert len(verdict["differences"]) == 1
        detail = differences[0]
        assert (
            detail["reference"][0]["atom_indices"]
            != detail["partner"][0]["atom_indices"]
        )
        assert (
            detail["reference"][0]["parameters"] == detail["partner"][0]["parameters"]
        )


def test_changed_imported_system_is_rejected(dry_amber):
    from openmm import unit

    path, carrier, atom_map, _ = dry_amber
    receive = msm.molecular_mechanics.import_amber_model
    reference, partner = (receive(carrier, path, atom_map) for _ in range(2))
    partner["system"].setParticleMass(0, 100 * unit.dalton)
    with pytest.raises(msm.StructuralInconsistencyError, match="changed since import"):
        msm.molecular_mechanics.compare_amber_parameter_inheritance(reference, partner)


def test_parameter_inheritance_refuses_covalent_projection(dry_amber, tmp_path):
    path, carrier, atom_map, parameters = dry_amber
    receive = msm.molecular_mechanics.import_amber_model
    reference = receive(carrier, path, atom_map)
    removed = [atom.residue.idx != 0 for atom in parameters.atoms]
    keep = np.flatnonzero(np.logical_not(removed))
    parameters.strip(removed)
    subset_file = tmp_path / "subset.prmtop"
    parameters.save(str(subset_file))
    inverse = np.full(atom_map["n_source_atoms"], -1, dtype=int)
    inverse[keep] = np.arange(len(keep))
    subset_map = dict(
        atom_map,
        n_output_atoms=len(keep),
        source_to_output_atom_indices=inverse,
        output_to_source_atom_indices=keep,
    )
    partner = receive(carrier, subset_file, subset_map)
    with pytest.raises(msm.StructuralInconsistencyError, match="cuts a covalent"):
        msm.molecular_mechanics.compare_amber_parameter_inheritance(reference, partner)


@pytest.fixture
def amber_pair(dry_amber, tmp_path):
    """Two disconnected capped peptides, with a reversed carrier axis."""
    _, _, _, source = dry_amber
    path = tmp_path / "complex.prmtop"
    (source * 2).save(str(path))
    carrier = msm.convert(path)
    n = 2 * len(source.atoms)
    carrier.structures.coordinates = msm.pyunitwizard.quantity(
        np.zeros((3, n, 3)), "nm"
    )
    axis = np.arange(n)[::-1].copy()
    carrier = msm.permute_atoms(carrier, axis)
    mapping = dict(
        schema="molsysmt.atom_map@1",
        n_source_atoms=n,
        n_output_atoms=n,
        output_to_source_atom_indices=axis.copy(),
        source_to_output_atom_indices=axis.copy(),
    )
    parent = msm.molecular_mechanics.import_amber_model(
        carrier, path, mapping, structure_indices=[2, 0, 2]
    )
    return carrier, parent, axis.reshape(2, -1)


def test_partner_files_maps_inheritance_and_recorda(amber_pair, tmp_path):
    from hashlib import sha256
    from pathlib import Path

    import openmm
    import recorda

    carrier, parent, axes = amber_pair
    before = openmm.XmlSerializer.serialize(parent["system"])
    original = Path(parent["source_filename"]).read_bytes()
    target = tmp_path / "partners"
    amber = msm.third_party.openmm.amber
    result, view = amber.derive_amber_partner_models(
        carrier,
        parent,
        axes[1][::-1],
        f"atom_index >= {len(axes[0])}",
        output_directory=target,
        return_recorda=True,
    )
    assert Path(parent["source_filename"]).read_bytes() == original
    assert openmm.XmlSerializer.serialize(parent["system"]) == before
    assert recorda.inspect_operation(view.journal_path, view.operation_id) == view
    report = result["report"]
    assert (
        view.operations[0]["name"]
        == "molsysmt.molecular_mechanics.derive_amber_partner_models"
    )
    assert report["schema"] == "molsysmt.amber_partner_derivation@1"
    facts = view.operations[0]["outputs"]["amber_partner_derivation"]
    assert facts["source_system_sha256"] == parent["report"]["system_sha256"]
    assert facts["partner_atom_map_sha256"] == report["partner_atom_map_sha256"]
    assert len(result["models"]) == len(report["inheritance"]) == 2
    for i, (partner, expected, check) in enumerate(
        zip(result["models"], axes[::-1], report["inheritance"], strict=True)
    ):
        path = Path(partner["source_filename"])
        assert path == target / f"partner_{i + 1}.prmtop"
        assert (
            sha256(path.read_bytes()).hexdigest()
            == partner["report"]["topology_sha256"]
        )
        assert partner["report"]["structure_indices"] == [2, 0, 2]
        assert partner["report"]["chemical_state_index"] == 0
        np.testing.assert_array_equal(
            partner["atom_map"]["output_to_source_atom_indices"], expected
        )
        inverse = np.full(axes.size, -1, dtype=int)
        inverse[expected] = np.arange(len(expected))
        np.testing.assert_array_equal(
            partner["atom_map"]["source_to_output_atom_indices"], inverse
        )
        assert amber.compare_amber_parameter_inheritance(parent, partner) == check
        assert check["inherited"] and not check["differences"]
        assert check["checked"]["bonded_terms"]["improper"] == 12
        assert check["checked"]["n_scaled_14"] == 141
        assert check["checked"]["n_accessible_lj_pairs"] == 1581
    with pytest.raises(msm.ArgumentError, match="new directory"):
        amber.derive_amber_partner_models(
            carrier, parent, *axes, output_directory=target
        )
    assert len(list(target.iterdir())) == 2


def test_partner_partition_and_source_guards(amber_pair, tmp_path):
    carrier, parent, (a, b) = amber_pair
    target = tmp_path / "models"

    def derive(left, right):
        return msm.molecular_mechanics.derive_amber_partner_models(
            carrier, parent, left, right, output_directory=target
        )

    for left, right in (
        ([], b),
        (a[:-1], b),
        (a, np.append(b, a[0])),
        (np.append(a, a[0]), b),
        ([True, 1], b),
        (a.astype(float), b),
    ):
        with pytest.raises(msm.ArgumentError):
            derive(left, right)
    with pytest.raises(msm.StructuralInconsistencyError, match="cuts a covalent"):
        derive(a[:-1], np.append(b, a[-1]))
    msm.set(carrier, element="atom", selection=[0], atom_id=["relabelled"])
    with pytest.raises(msm.StructuralInconsistencyError, match="carrier"):
        derive(a, b)
    assert not target.exists()


def test_failed_second_projection_leaves_no_output(amber_pair, tmp_path, monkeypatch):
    import parmed

    carrier, parent, axes = amber_pair
    destination = tmp_path / "models"
    previous = set(tmp_path.iterdir())
    save = parmed.amber.AmberParm.save

    def corrupt(self, filename, *args, **kwargs):
        if filename.endswith("partner_2.prmtop"):
            self.atoms[0].charge += 0.5
        return save(self, filename, *args, **kwargs)

    monkeypatch.setattr(parmed.amber.AmberParm, "save", corrupt)
    with pytest.raises(msm.StructuralInconsistencyError, match="Partner 2 changed"):
        msm.molecular_mechanics.derive_amber_partner_models(
            carrier, parent, *axes, output_directory=destination
        )
    assert previous == set(tmp_path.iterdir())


def test_polar_profile_is_detached_and_round_trips(amber_pair, tmp_path):
    from copy import deepcopy

    import openmm
    import recorda

    carrier, parent, axes = amber_pair
    amber = msm.third_party.openmm.amber
    partner = amber.derive_amber_partner_models(
        carrier, parent, *axes, output_directory=tmp_path / "pair"
    )["models"][0]
    before = openmm.XmlSerializer.serialize(parent["system"])
    original = deepcopy(parent["report"])
    polar, view = amber.get_amber_polar_model(parent, return_recorda=True)
    child = amber.get_amber_polar_model(partner)
    report = polar["report"]
    assert (
        view.operations[0]["name"]
        == "molsysmt.molecular_mechanics.get_amber_polar_model"
    )
    assert report["schema"] == "molsysmt.amber_obc2_polar_model@1"
    assert (
        report["source_system_sha256"]
        == original["system_sha256"]
        != report["system_sha256"]
    )
    assert report["effective"] == dict(
        original["effective"],
        surface_model=None,
        surface_area_energy_kj_per_mol_nm2=0.0,
    )
    assert recorda.inspect_operation(view.journal_path, view.operation_id) == view
    assert (
        view.operations[0]["outputs"]["amber_polar_model"]["system_sha256"]
        == report["system_sha256"]
    )
    assert amber.compare_amber_parameter_inheritance(polar, child)["inherited"]
    with pytest.raises(msm.StructuralInconsistencyError, match="same OBC2 surface"):
        amber.compare_amber_parameter_inheritance(parent, child)
    with pytest.raises(msm.ArgumentError):
        amber.get_amber_polar_model(polar)
    report["schema"] = original["schema"]
    with pytest.raises(msm.StructuralInconsistencyError, match="solvent profile"):
        amber.compare_amber_parameter_inheritance(polar, partner)
    polar["atom_map"]["output_to_source_atom_indices"][0] = -1
    report["effective"]["gb_charge_e"][0] = 999
    np.testing.assert_array_equal(
        parent["atom_map"]["output_to_source_atom_indices"], axes.ravel()
    )
    assert parent["report"] == original
    assert openmm.XmlSerializer.serialize(parent["system"]) == before


@pytest.mark.parametrize("field", ["gb_charge_e", "gb_radius_nm"])
def test_polar_particle_changes_cannot_be_hidden_by_refreshing_digest(dry_amber, field):
    from openmm import unit

    from molsysmt.third_party.openmm._system_identity import system_sha256

    path, carrier, mapping, _ = dry_amber
    mm = msm.molecular_mechanics
    parent = mm.import_amber_model(carrier, path, mapping)
    polar = mm.get_amber_polar_model(parent)
    changed = mm.get_amber_polar_model(parent)
    report = changed["report"]
    gb = changed["system"].getForce(report["gbsa_group"])
    charge, radius, screen = gb.getParticleParameters(0)
    if field == "gb_charge_e":
        charge += 0.1 * unit.elementary_charge
        report["effective"][field][0] = charge.value_in_unit(unit.elementary_charge)
    else:
        radius += 0.01 * unit.nanometer
        report["effective"][field][0] = radius.value_in_unit(unit.nanometer)
    gb.setParticleParameters(0, charge, radius, screen)
    with pytest.raises(msm.StructuralInconsistencyError, match="changed since import"):
        mm.compare_amber_parameter_inheritance(polar, changed)
    report["system_sha256"] = system_sha256(changed["system"])
    with pytest.raises(msm.StructuralInconsistencyError, match="Restoring ACE"):
        mm.compare_amber_parameter_inheritance(polar, changed)


def test_amber_recorda_binds_files_maps_and_negative_outcome(dry_amber, tmp_path):
    import recorda

    path, carrier, mapping, parameters = dry_amber
    amber = msm.third_party.openmm.amber
    parent, view = amber.import_amber_model(carrier, path, mapping, return_recorda=True)
    assert (
        view.operations[0]["name"] == "molsysmt.molecular_mechanics.import_amber_model"
    )
    assert parent["report"]["schema"] == "molsysmt.amber_obc2_ace_model@1"
    assert view.journal_path.parent == tmp_path / "journals"
    facts = recorda.inspect_operation(view.journal_path, view.operation_id).operations[
        0
    ]["outputs"]["amber_import"]
    assert facts["atom_map_sha256"] == parent["report"]["atom_map_sha256"]
    assert facts["effective"]["surface_model"] == "ACE"
    assert facts["lennard_jones"] == parent["report"]["lennard_jones"]
    assert facts["lennard_jones"]["representation"] == "tabulated"
    assert facts["lennard_jones"]["n_inert_1012_pairs"] == 1
    assert "gb_radius_nm" not in facts["effective"]
    parameters.atoms[0].charge += 0.2
    other = tmp_path / "changed.prmtop"
    parameters.save(str(other))
    changed = amber.import_amber_model(carrier, other, mapping)
    check, view = amber.compare_amber_parameter_inheritance(
        parent, changed, return_recorda=True
    )
    facts = recorda.inspect_operation(view.journal_path, view.operation_id).operations[
        0
    ]["outputs"]["amber_inheritance"]
    assert (
        view.operations[0]["name"]
        == "molsysmt.molecular_mechanics.compare_amber_parameter_inheritance"
    )
    assert check["schema"] == "molsysmt.amber_parameter_inheritance@1"
    assert not check["inherited"] and not facts["inherited"]
    assert facts["differences_by_kind"]["particle_parameters"] == 1
    assert facts["partner_topology_sha256"] == changed["report"]["topology_sha256"]


def test_legacy_amber_calls_preserve_keyword_only_options(dry_amber):
    from inspect import signature

    mm = msm.molecular_mechanics
    assert str(signature(mm.import_amber_model)) == (
        "(molecular_system, filename, atom_map, *, structure_indices='all', skip_digestion=False, return_recorda=False)"
    )
    assert str(signature(mm.compare_amber_parameter_inheritance)) == (
        "(reference_model, partner_model, *, skip_digestion=False, return_recorda=False)"
    )
    path, carrier, mapping, _ = dry_amber
    original = mm.import_amber_model(carrier, path, mapping)
    explicit = mm.import_amber_model(carrier, path, mapping, return_recorda=False)
    assert original["report"] == explicit["report"]
    assert original["report"]["schema"] == "molsysmt.amber_obc2_ace_model@1"
    result = mm.compare_amber_parameter_inheritance(original, explicit)
    assert result == mm.compare_amber_parameter_inheritance(
        original, explicit, return_recorda=False
    )
    assert result["inherited"]


def _one_amber_pose(dry_amber, reverse=False):
    path, carrier, mapping, _ = dry_amber
    carrier = msm.extract(carrier, structure_indices=[0])
    wet = msm.convert(
        msm.systems["pentalanine"]["pentalanine.inpcrd"], to_form="molsysmt.Structures"
    )
    count = mapping["n_source_atoms"]
    carrier.structures.coordinates = wet.get_coordinates(indices=np.arange(count))
    if reverse:
        axis = np.arange(count)[::-1].copy()
        carrier = msm.permute_atoms(carrier, axis)
        mapping = dict(
            mapping,
            source_to_output_atom_indices=axis,
            output_to_source_atom_indices=axis,
        )
    model = msm.molecular_mechanics.import_amber_model(carrier, path, mapping)
    return carrier, model


@pytest.mark.parametrize("reverse", [False, True])
def test_minimize_imported_complex_matches_labelled_hydrogen_control(
    dry_amber, reverse
):
    import json

    import openmm
    import recorda

    mm = msm.molecular_mechanics
    carrier, model = _one_amber_pose(dry_amber, reverse)
    original = json.dumps(model["report"])
    xml = openmm.XmlSerializer.serialize(model["system"])
    xyz = msm.pyunitwizard.get_value(
        carrier.structures.coordinates, to_unit="nm"
    ).copy()
    axes = model["atom_map"]
    particles = axes["output_to_source_atom_indices"]
    n = len(particles)
    ids, names = msm.get(carrier, element="atom", atom_id=True, atom_name=True)
    labels = dict(
        schema="molsysmt.atom_map@1",
        n_source_atoms=n,
        n_output_atoms=n,
        source_atom_ids=ids,
        source_atom_names=names,
        source_to_output_atom_indices=np.arange(n),
        output_to_source_atom_indices=np.arange(n),
    )
    labelled = msm.element.atom.compose_atom_maps([labels, axes])
    # Independent historical input to the generic local minimizer.
    legacy = dict(
        system=model["system"],
        coordinates=msm.pyunitwizard.quantity(xyz[:, particles], "nm"),
        report={"atom_map": labelled},
    )
    options = dict(
        platform="Reference",
        force_tolerance="10 kJ/(mol*nm)",
        max_iterations=2,
        return_report=True,
        mobile_selection='atom_type=="H"',
    )
    previous = mm.potential_energy_minimization(
        carrier, prepared_model=legacy, **options
    )
    result, view = mm.potential_energy_minimization(
        carrier, prepared_model=model, return_recorda=True, **options
    )
    actual = msm.pyunitwizard.get_value(
        result["molecular_system"].structures.coordinates, to_unit="nm"
    )
    np.testing.assert_array_equal(
        actual,
        msm.pyunitwizard.get_value(
            previous["molecular_system"].structures.coordinates, to_unit="nm"
        ),
    )
    np.testing.assert_array_equal(
        xyz, msm.pyunitwizard.get_value(carrier.structures.coordinates, to_unit="nm")
    )
    fixed = msm.select(carrier, selection='atom_type!="H"')
    mobile = msm.select(carrier, selection='atom_type=="H"')
    np.testing.assert_array_equal(actual[:, fixed], xyz[:, fixed])
    assert np.any(actual[:, mobile] != xyz[:, mobile])
    report = result["report"]
    np.testing.assert_array_equal(report["fixed_atom_indices"], fixed)
    np.testing.assert_array_equal(report["mobile_atom_indices"], mobile)
    np.testing.assert_array_equal(
        report["mobile_particle_indices"], axes["source_to_output_atom_indices"][mobile]
    )
    np.testing.assert_array_equal(
        report["fixed_particle_indices"],
        np.sort(axes["source_to_output_atom_indices"][fixed]),
    )
    assert (
        report["max_iterations"] == 2
        and report["stop_reason"] == previous["report"]["stop_reason"]
    )
    assert report["force_rms"] == previous["report"]["force_rms"]
    assert model["report"] == report["parameterization"] == json.loads(original)
    assert openmm.XmlSerializer.serialize(model["system"]) == xml
    facts = recorda.inspect_operation(view.journal_path, view.operation_id).operations[
        0
    ]["outputs"]["local_model"]
    for field in (
        "topology_sha256",
        "atom_map_sha256",
        "carrier_sha256",
        "system_sha256",
        "chemical_state_index",
    ):
        assert facts[field] == model["report"][field]

    all_atoms = mm.potential_energy_minimization(
        carrier,
        prepared_model=model,
        **dict(options, mobile_selection="all", max_iterations=1),
    )
    assert len(all_atoms["report"]["fixed_particle_indices"]) == 0
    assert all_atoms["report"]["max_iterations"] == 1


def test_export_decoded_amber_partners_in_particle_order(amber_pair, tmp_path):
    import json
    from hashlib import sha256

    import parmed
    import recorda

    carrier, model, axis = amber_pair
    amber = msm.third_party.openmm.amber
    partners = amber.derive_amber_partner_models(
        carrier, model, axis[0], axis[1], output_directory=tmp_path / "partners"
    )["models"]
    original = np.linspace(-1.278912345, 2.6171234567, 9 * axis.size).reshape(
        3, axis.size, 3
    )
    carrier.structures.coordinates = msm.pyunitwizard.quantity(original.copy(), "nm")
    decoded = []
    for i, (m, indices) in enumerate(
        zip([model, *partners], [axis.ravel(), *axis], strict=True)
    ):
        target = tmp_path / f"role{i}.inpcrd"
        out, view = amber.export_amber_coordinates(
            carrier, m, target, structure_index=2, return_recorda=True
        )
        report = out["report"]
        json.dumps(report, allow_nan=False)
        assert (
            view.operations[0]["name"]
            == "molsysmt.molecular_mechanics.export_amber_coordinates"
        )
        assert report["schema"] == "molsysmt.amber_coordinates@1"
        observed = msm.pyunitwizard.get_value(out["coordinates"], to_unit="nm")
        assert observed.shape == (1, len(indices), 3)
        expected = original[2:3, indices]
        independent = parmed.amber.Rst7.open(str(target)).coordinates / 10
        np.testing.assert_allclose(observed, independent, rtol=0, atol=1e-15)
        np.testing.assert_allclose(observed, expected, rtol=0, atol=5.1e-9)
        assert report["output_to_source_atom_indices"] == indices.tolist()
        assert report["file_sha256"] == sha256(target.read_bytes()).hexdigest()
        assert (
            report["coordinates_nm_sha256"]
            == sha256(observed.astype("<f8").tobytes()).hexdigest()
        )
        assert report["structure_index"] == 2 and report["chemical_state_index"] == 0
        assert report["max_abs_error_nm"] == float(np.max(abs(observed - expected)))
        assert report["max_abs_error_nm"] > 0
        assert report["tolerance_nm"] == 5.1e-9
        assert report["file_unit"] == "angstrom"
        assert out["output_filename"] == str(target)
        assert not np.shares_memory(
            out["atom_map"]["output_to_source_atom_indices"],
            m["atom_map"]["output_to_source_atom_indices"],
        )
        facts = recorda.inspect_operation(
            view.journal_path, view.operation_id
        ).operations[0]["outputs"]["amber_export"]
        assert facts["file_sha256"] == report["file_sha256"]
        assert "output_to_source_atom_indices" not in facts
        decoded.append(observed)
    np.testing.assert_array_equal(decoded[0], np.concatenate(decoded[1:], axis=1))
    np.testing.assert_array_equal(
        msm.pyunitwizard.get_value(carrier.structures.coordinates, to_unit="nm"),
        original,
    )
    with pytest.raises(msm.StructuralInconsistencyError, match="scope"):
        amber.export_amber_coordinates(
            carrier, model, tmp_path / "outside.inpcrd", structure_index=1
        )
    with pytest.raises(msm.StructuralInconsistencyError, match="complete AMBER"):
        single = msm.extract(carrier, structure_indices=[0])
        partner = amber.import_amber_model(
            single, partners[0]["source_filename"], partners[0]["atom_map"]
        )
        msm.molecular_mechanics.potential_energy_minimization(
            single, prepared_model=partner, mobile_selection=axis[0], max_iterations=1
        )


@pytest.mark.parametrize(
    "change",
    [
        "system",
        "refreshed",
        "carrier",
        "state",
        "parameters",
        "file",
        "duplicate",
        "out_of_range",
        "missing",
        "nonfinite",
        "box",
    ],
)
def test_amber_frame_guards_precede_context_and_file_creation(
    dry_amber, tmp_path, monkeypatch, change
):
    from hashlib import sha256

    import openmm

    carrier, model = _one_amber_pose(dry_amber)
    mm = msm.molecular_mechanics
    mapping = model["atom_map"]
    if change in ("system", "refreshed"):
        model["system"].setParticleMass(0, 41.0)
        if change == "refreshed":
            model["report"]["system_sha256"] = sha256(
                openmm.XmlSerializer.serialize(model["system"]).encode()
            ).hexdigest()
    elif change == "carrier":
        carrier.topology.atoms.at[0, "atom_id"] = "different"
    elif change == "state":
        model["report"]["chemical_state_index"] = 1
    elif change == "parameters":
        model["report"]["effective"]["gb_charge_e"][0] += 0.1
    elif change == "file":
        with dry_amber[0].open("ab") as stream:
            stream.write(b"\n")
    elif change in ("duplicate", "out_of_range", "missing"):
        mapping["output_to_source_atom_indices"][0] = {
            "duplicate": 1,
            "out_of_range": mapping["n_source_atoms"],
            "missing": -1,
        }[change]
    elif change == "nonfinite":
        positions = carrier.structures.get_coordinates()
        positions[0, 0, 1] = msm.pyunitwizard.quantity(np.nan, "nm")
        carrier.structures.coordinates = positions
    else:
        carrier.structures.box = msm.pyunitwizard.quantity(np.eye(3)[None], "nm")
    monkeypatch.setattr(
        openmm,
        "Context",
        lambda *a, **kw: pytest.fail("invalid request reached OpenMM"),
    )
    dest = tmp_path / "bad.inpcrd"
    with pytest.raises((msm.ArgumentError, msm.StructuralInconsistencyError)):
        mm.export_amber_coordinates(carrier, model, dest)
    with pytest.raises((msm.ArgumentError, msm.StructuralInconsistencyError)):
        mm.potential_energy_minimization(
            carrier, prepared_model=model, mobile_selection="all", max_iterations=1
        )
    assert not dest.exists()


def test_inpcrd_atomic_publication_and_readback_guard(dry_amber, tmp_path, monkeypatch):
    import importlib

    writer = importlib.import_module(
        "molsysmt.third_party.openmm.amber.export_amber_coordinates"
    )
    carrier, model = _one_amber_pose(dry_amber)
    dest = tmp_path / "result.inpcrd"
    dest.write_bytes(b"original")
    with pytest.raises(FileExistsError):
        writer.export_amber_coordinates(carrier, model, dest)
    assert dest.read_bytes() == b"original"
    for index in (-1, 1, False):
        with pytest.raises(msm.ArgumentError):
            writer.export_amber_coordinates(
                carrier, model, tmp_path / "invalid.inpcrd", structure_index=index
            )
    target = tmp_path / "unverified.inpcrd"
    source = carrier.copy()
    positions = source.structures.get_coordinates()
    positions[0, 0, 0] = msm.pyunitwizard.quantity(-1234, "nm")
    source.structures.coordinates = positions
    with pytest.raises(msm.StructuralInconsistencyError, match="F12.7"):
        writer.export_amber_coordinates(source, model, target)
    write = writer._write_ascii

    def shifted(path, positions):
        write(path, positions + 0.001)

    monkeypatch.setattr(writer, "_write_ascii", shifted)
    with pytest.raises(msm.StructuralInconsistencyError, match="rounding"):
        writer.export_amber_coordinates(carrier, model, target)
    assert not target.exists() and not list(tmp_path.glob(".molsysmt-new-*"))
