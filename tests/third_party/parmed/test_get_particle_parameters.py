"""Check the source and binding evidence of explicit AMBER parameter reads."""

import re
from hashlib import sha256

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError

read = msm.third_party.parmed.get_particle_parameters


def test_file_and_live_assignments_have_separate_identities(dry_pentalanine):
    parmed = pytest.importorskip("parmed")
    path, _ = dry_pentalanine
    raw = path.read_bytes()
    parm = parmed.load_file(str(path))
    original = msm.build.build_peptide("AceAlaAlaAlaAlaAlaNme")
    order = np.roll(np.arange(62), 5)
    source = msm.permute_atoms(original, order)
    with pytest.raises(StructuralInconsistencyError, match="atom-name sets differ"):
        read(source, path)
    options = dict(match_terminal_caps=True, return_report=True)
    table, report = read(source, str(path), **options)
    assert report["source"] == "prmtop"
    assert report["file_sha256"] == sha256(raw).hexdigest()
    assert report["parmed_version"] == parmed.__version__
    assert report["chemical_state_index"] == report["n_formal_charges_checked"] == 0
    assert report["n_mapped_atoms"] == report["n_particles"] == 62
    assert report["n_harmonic_bonds"] == 61
    assert report["n_harmonic_angles"] == len(parm.angles)
    assert report["n_periodic_torsions"] == 184
    assert report["n_exceptions"] == 310
    lj = report["lennard_jones"]
    assert (lj["n_types"], lj["n_populated_types"]) == (9, 7)
    assert (lj["n_type_pairs"], lj["n_zero_pairs"], lj["n_inert_1012_pairs"]) == (
        45,
        9,
        1,
    )
    assert report["n_distance_constraints"] == report["n_virtual_sites"] == 0
    assert {"atom_ff_type", "formal_charge", "implicit_solvent"} <= set(
        report["omitted_fields"]
    )
    assert report["n_label_translations"] == 7
    assert report["label_translations"] == [
        dict(
            atom_index=i,
            particle_index=int(p),
            group_index=parm.atoms[p].residue.idx,
            amber_name=parm.atoms[p].name,
            native_name=source.topology.atoms.atom_name.iloc[i],
        )
        for i, p in enumerate(order)
        if p in (0, 2, 3, 58, 59, 60, 61)
    ]
    np.testing.assert_array_equal(table["atom_to_particle"], order)
    msm.set(source, coordinates=source.structures.coordinates + puw.quantity(1, "nm"))
    _, live = read(source, parm, **options)
    assert live["source"] == "live_amberparm" and "file_sha256" not in live
    assert live["chemical_graph_sha256"] == report["chemical_graph_sha256"]
    assert live["particle_parameters_sha256"] == report["particle_parameters_sha256"]
    parm.atoms[0].charge += 0.03
    changed, edited = read(source, parm, **options)
    assert "file_sha256" not in edited
    assert edited["particle_parameters_sha256"] != live["particle_parameters_sha256"]
    assert (
        puw.get_value(changed["charge"], to_unit="elementary_charge")[0]
        == parm.atoms[0].charge
    )
    assert (
        puw.get_value(table["charge"], to_unit="elementary_charge")[0]
        != parm.atoms[0].charge
    )
    assert path.read_bytes() == raw
    # Byte identity and effective particle identity answer different questions.
    path.write_bytes(raw.replace(b"\n", b"\r\n"))
    _, second = read(source, path, **options)
    assert second["file_sha256"] != report["file_sha256"]
    assert second["particle_parameters_sha256"] == report["particle_parameters_sha256"]
    assert source.molecular_mechanics.n_particles is None
    assert source.molecular_mechanics.n_parameter_sets == 0


def test_report_separates_evidence_for_formal_and_particle_charge(leap_peptide):
    parm = leap_peptide("ACE ALA NME")
    molsys = msm.build.build_peptide("AceAlaNme")
    parm.atoms[0].formal_charge = 0
    msm.set(molsys, selection=[0], formal_charge=[0])
    table, report = read(molsys, parm, return_report=True)
    assert report["n_formal_charges_checked"] == 1
    assert report["n_label_translations"] == 0
    assert puw.get_value(table["charge"], to_unit="elementary_charge")[
        0
    ] == pytest.approx(0.1123)
    assert molsys.molecular_mechanics.n_particles is None


def test_recorda_connects_the_file_to_an_optional_saved_set(
    dry_pentalanine, tmp_path, monkeypatch
):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "journal"))
    path, _ = dry_pentalanine
    source = msm.build.build_peptide("AceAlaAlaAlaAlaAlaNme")
    (table, report), view = read(
        source, path, return_report=True, return_recorda=True, match_terminal_caps=True
    )

    def output(receipt, field):
        journal = recorda.inspect_operation(receipt.journal_path, receipt.operation_id)
        op = next(op for op in journal.operations if op["id"] == receipt.operation_id)
        return op["outputs"][field]

    facts = output(view, "particle_transfer")
    assert facts == {k: v for k, v in report.items() if k != "label_translations"}
    assert facts["n_label_translations"] == 7
    assert str(path) not in str(facts)
    assert "atom_to_particle" not in facts
    _, update = source.molecular_mechanics.set_parameters(
        particle_parameters=table, return_recorda=True
    )
    working = output(update, "mechanics_update")["settings"]["particle_parameters"]
    assert working["particle_parameters_sha256"] == facts["particle_parameters_sha256"]
    index, saved = source.save_mechanical_parameters(
        chemical_state=0, return_recorda=True
    )
    binding = output(saved, "mechanical_parameter_set")
    assert binding["chemical_graph_sha256"] == facts["chemical_graph_sha256"]
    restored = source.get_mechanical_parameters(index)
    np.testing.assert_array_equal(
        restored.particle_parameters["atom_to_particle"], table["atom_to_particle"]
    )


@pytest.mark.parametrize("capture", [True, False])
def test_rejected_interactions_obey_recorda_policy(leap_peptide, tmp_path, capture):
    recorda = pytest.importorskip("recorda")
    source = msm.build.build_peptide("AceAlaNme")
    parm = leap_peptide("ACE ALA NME")
    parm.parm_data["IPOL"] = [1]
    path = tmp_path / "failed.jsonl"
    policy = recorda.CapturePolicy(profiles=["molecular_mechanics"], outputs=capture)
    with recorda.session("rejected", path=path, capture_policy=policy):
        with pytest.raises(StructuralInconsistencyError, match="additive") as error:
            read(source, parm, return_recorda=True)
    oid = re.search(r"operation_id=([0-9a-f-]+)", str(error.value.__notes__))[1]
    journal = recorda.inspect_operation(path, oid)
    assert journal.status == "failed"
    (op,) = journal.operations
    if capture:
        refusal = op["outputs"]["rejection"]
        assert refusal["source"] == "live_amberparm"
        assert (
            refusal["reason"] == "unsupported_terms"
            and refusal["family"] == "nonbonded"
        )
        assert "file_sha256" not in refusal
    else:
        assert op["outputs"] == {}
    assert source.molecular_mechanics.n_particles is None


@pytest.mark.parametrize("flag", ["SCNB_SCALE_FACTOR", "SCEE_SCALE_FACTOR"])
def test_no_silent_defaults_for_missing_14_scale_columns(leap_peptide, tmp_path, flag):
    leap_peptide("ACE ALA NME")
    path = tmp_path / "oracle.prmtop"
    text = path.read_text()
    start = text.index("%FLAG " + flag)
    path.write_text(text[:start] + text[text.index("%FLAG", start + 1) :])
    with pytest.raises(StructuralInconsistencyError, match=flag):
        read(msm.build.build_peptide("AceAlaNme"), path)


def test_local_parser_rejects_unknown_duplicate_and_invalid_sections(
    leap_peptide, tmp_path
):
    leap_peptide("ACE ALA NME")
    source = msm.build.build_peptide("AceAlaNme")
    path = tmp_path / "oracle.prmtop"
    text = path.read_text()
    for flag, message in [("NEW_POTENTIAL", "Unreviewed"), ("IPOL", "Repeated")]:
        path.write_text(text + f"%FLAG {flag}\n%FORMAT(10I8)\n       0\n")
        with pytest.raises(StructuralInconsistencyError, match=message):
            read(source, path)
    for data in [b"", b"%VERSION TEST\n%FLAG TITLE\n%FORMAT(20a4)\n"]:
        path.write_bytes(data)
        with pytest.raises(StructuralInconsistencyError, match="parse") as error:
            read(source, path)
        assert error.value.__cause__ is not None
    with pytest.raises(FileNotFoundError):
        read(source, tmp_path / "missing.prmtop")


def test_public_arguments_are_validated_before_reading(tmp_path):
    parmed = pytest.importorskip("parmed")
    source = msm.build.build_peptide("AceAlaNme")
    missing = tmp_path / "missing.prmtop"
    unparameterized = parmed.Structure()
    unparameterized.add_atom(parmed.Atom(name="CA", atomic_number=6), "ALA", 1)
    for value in [unparameterized, None, "", {}]:
        with pytest.raises(ArgumentError):
            read(source, value)
    for settings in [
        dict(chemical_state="structure"),
        dict(chemical_state=True),
        dict(match_terminal_caps=1),
        dict(return_report="yes"),
        dict(return_recorda=1),
    ]:
        with pytest.raises(ArgumentError):
            read(source, missing, **settings)
    with pytest.raises(StructuralInconsistencyError, match="index"):
        read(source, missing, chemical_state=2)
    with pytest.raises(ArgumentError):
        read(source.topology, missing)
