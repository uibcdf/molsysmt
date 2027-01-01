"""Testing the contractual CHARMM PSF read path."""

from pathlib import Path

import numpy as np
import pytest

import molsysmt as msm

PSF_TEXT = """PSF EXT XPLOR

         1 !NTITLE
 REMARKS generated for adapter contract testing

         3 !NATOM
         1 SEG      4        LIG      C1       CT1      0.250000       12.0110
         2 SEG      4        LIG      O1       OT      -0.500000       15.9990
         3 SEG      4        LIG      H1       HT       0.250000        1.0080

         2 !NBOND: bonds
         1         2         2         3

         0 !NTHETA: angles

         0 !NPHI: dihedrals

         0 !NIMPHI: impropers

         0 !NDON: donors

         0 !NACC: acceptors

         0 !NNB

         0         0         0         0

         1         0 !NGRP NST2
         0         0         0
"""


@pytest.fixture
def psf_file(tmp_path):
    """Creating a small PSF with nonzero partial charges."""

    path = tmp_path / "contract.psf"
    path.write_text(PSF_TEXT)
    return str(path)


def test_psf_to_native_preserves_identity_connectivity_and_mechanics(psf_file):
    molecular_system = msm.convert(psf_file, to_form="molsysmt.MolSys")

    assert molecular_system.topology.atoms["atom_id"].tolist() == ["1", "2", "3"]
    assert molecular_system.topology.atoms["atom_type"].tolist() == ["C", "O", "H"]
    assert molecular_system.molecular_mechanics.atom_ff_type.tolist() == [
        "CT1",
        "OT",
        "HT",
    ]
    assert np.allclose(
        molecular_system.molecular_mechanics.partial_charge.astype(float),
        [0.25, -0.5, 0.25],
    )
    assert molecular_system.chemical_states.get(n_bonds=True) == 2
    assert molecular_system.chemical_states._resolve_chemical_state().bonds[
        "bond_type"
    ].tolist() == [
        "covalent",
        "covalent",
    ]
    assert molecular_system.chemical_states._resolve_chemical_state().bonds[
        "evidence"
    ].tolist() == [
        "explicit",
        "explicit",
    ]
    assert (
        "bond_order"
        not in molecular_system.chemical_states._resolve_chemical_state().bonds
    )
    assert molecular_system.structures.n_structures == 0


def test_psf_public_get_delivers_aligned_force_field_attributes(psf_file):
    partial_charge, atom_ff_type = msm.get(
        psf_file,
        element="atom",
        selection=[2, 0],
        partial_charge=True,
        atom_ff_type=True,
    )

    assert np.allclose(msm.pyunitwizard.get_value(partial_charge), [0.25, 0.25])
    assert atom_ff_type.tolist() == ["HT", "CT1"]
    assert msm.has_attribute(psf_file, "partial_charge")
    assert msm.has_attribute(psf_file, "atom_ff_type")
    assert not msm.has_attribute(psf_file, "bond_order")


def test_psf_native_subset_keeps_topology_and_mechanics_aligned(psf_file):
    molecular_system = msm.convert(
        psf_file,
        to_form="molsysmt.MolSys",
        selection=[2, 0],
    )

    assert molecular_system.topology.atoms["atom_id"].tolist() == ["1", "3"]
    assert molecular_system.molecular_mechanics.atom_ff_type.tolist() == ["CT1", "HT"]
    assert np.allclose(
        molecular_system.molecular_mechanics.partial_charge.astype(float),
        [0.25, 0.25],
    )
    assert molecular_system.chemical_states.get(n_bonds=True) == 0


def test_psf_openmm_topology_materializes_the_requested_subset(psf_file):
    topology = msm.convert(
        psf_file,
        to_form="openmm.Topology",
        selection=[0, 1],
    )

    assert [atom.id for atom in topology.atoms()] == ["1", "2"]
    assert topology.getNumBonds() == 1


def test_psf_self_copy_uses_the_requested_output_name(psf_file, tmp_path):
    output = tmp_path / "copy.psf"

    observed = msm.convert(psf_file, to_form=str(output))

    assert observed == str(output)
    assert output.read_text() == PSF_TEXT


@pytest.fixture(params=["path", "parsed"])
def source(psf_file, request):
    if request.param == "parsed":
        return msm.convert(psf_file, to_form="openmm.CharmmPsfFile")
    return psf_file


def test_assignments_match_single_bulk_and_native_queries(source):
    assert msm.has_attribute(source, "partial_charge")
    assert msm.has_attribute(source, "atom_ff_type")
    assert not msm.has_attribute(source, "bond_order")
    assert not msm.has_attribute(source, "box")
    assert msm.get(source, n_atoms=True, n_bonds=True) == [3, 2]
    assert msm.get(source, bonded_atom_pairs=True) == [[0, 1], [1, 2]]
    assert msm.get(source, bond_type=True) == ["covalent", "covalent"]
    assert msm.get(source, bond_evidence=True) == ["explicit", "explicit"]
    assert msm.get(source, connectivity_completeness=True) == "complete"
    for item in (source, msm.convert(source)):
        np.testing.assert_array_equal(
            msm.get(item, partial_charge=True), [0.25, -0.5, 0.25]
        )
        assert msm.get(item, atom_ff_type=True).tolist() == ["CT1", "OT", "HT"]
        query = dict(element="atom", selection=[1, 0, 1])
        ids, types, charges = msm.get(
            item, **query, atom_id=True, atom_ff_type=True, partial_charge=True
        )
        assert ids == ["2", "1", "2"]
        assert types.tolist() == ["OT", "CT1", "OT"]
        np.testing.assert_array_equal(charges, [-0.5, 0.25, -0.5])
        np.testing.assert_array_equal(
            msm.get(item, **query, partial_charge=True), charges
        )
        np.testing.assert_array_equal(msm.get(item, **query, atom_ff_type=True), types)


@pytest.mark.parametrize("extra", [{}, {"atom_id": True}])
def test_bulk_query_parses_psf_once_and_sees_edits_on_next_call(
    psf_file, monkeypatch, extra
):
    from openmm import app

    parse = app.CharmmPsfFile
    calls = []

    def observed(path):
        calls.append(path)
        return parse(path)

    monkeypatch.setattr(app, "CharmmPsfFile", observed)
    query = dict(
        element="atom",
        selection=[1, 0],
        partial_charge=True,
        atom_ff_type=True,
        **extra,
    )
    first = msm.get(psf_file, **query)
    Path(psf_file).write_text(PSF_TEXT.replace("-0.500000", " 0.000000"))
    second = msm.get(psf_file, **query)
    assert calls == [psf_file, psf_file]
    np.testing.assert_array_equal(first[0], [-0.5, 0.25])
    np.testing.assert_array_equal(second[0], [0.0, 0.25])
    assert first[1].tolist() == second[1].tolist() == ["OT", "CT1"]


@pytest.mark.parametrize("form", ["molsysmt.Topology", "openmm.Topology"])
def test_inventory_projection_loses_assignments_and_cannot_write_psf(
    source, form, tmp_path
):
    from molsysmt._private.smonitor import NotImplementedConversionError
    from molsysmt.form import _dict_modules

    topology, report = msm.convert(
        source, to_form=form, selection=[2, 1], return_report=True
    )
    assert msm.get(topology, element="atom", atom_id=True) == ["2", "3"]
    assert {"partial_charge", "atom_ff_type", "particle_mass"} <= {
        issue.attribute for issue in report.issues
    }
    if form == "openmm.Topology":
        assert topology.getNumBonds() == 1
        next(topology.atoms()).formalCharge = -1
    assert "file:psf" not in _dict_modules[form]._convert_to
    path = tmp_path / "unavailable.psf"
    for target in ("file:psf", path):
        before = msm.get_conversion_report(topology, to_form=target)
        assert before.outcome == "rejected"
        assert {i.attribute for i in before.issues} == {
            "partial_charge",
            "atom_ff_type",
        }
    with pytest.raises(NotImplementedConversionError):
        msm.convert(topology, to_form=path)
    assert not path.exists()


def test_selected_native_read_reports_mass_loss_and_records_assignments(
    source, tmp_path, monkeypatch
):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "journal"))
    options = dict(to_form="molsysmt.MolSys", selection=[1, 0])
    before = msm.get_conversion_report(source, **options)
    assert before.is_lossy
    assert {i.attribute for i in before.issues} == {"particle_mass"}
    with pytest.raises(msm.NotCompatibleConversionError):
        msm.convert(source, strict=True, **options)
    (native, after), view = msm.convert(
        source, return_report=True, return_recorda=True, **options
    )
    assert before == after
    assert native.topology.atoms.atom_id.tolist() == ["1", "2"]
    assert native.molecular_mechanics.atom_ff_type.tolist() == ["CT1", "OT"]
    np.testing.assert_array_equal(
        native.molecular_mechanics.partial_charge, [0.25, -0.5]
    )
    assert native.molecular_mechanics.n_particles is None
    assert msm.get(native, n_bonds=True) == 1
    assert not msm.has_attribute(native, "bond_order")
    operation = recorda.inspect_operation(view.journal_path, view.operation_id)
    (leg,) = operation.operations[0]["outputs"]["conversion_path"]
    graph = leg["openmm_connectivity"]
    assert graph["n_declared_bonds"] == 2
    assert graph["n_retained_bonds"] == 1
    assert not graph["inference_attempted"]
    facts = leg["psf_read"]
    assert facts["n_source_atoms"] == 3 and facts["n_selected_atoms"] == 2
    assert facts["assignments_retained"] and not facts["particle_masses_retained"]


def test_psf_custom_mass_survives_copy_but_native_export_uses_reference(
    psf_file, tmp_path
):
    pytest.importorskip("parmed")
    from openmm import app
    from openmm.unit import dalton
    from parmed.periodic_table import Mass

    text = PSF_TEXT.replace("12.0110", "13.0034").replace("CT1", "123")
    Path(psf_file).write_text(text)
    copy, report = msm.convert(
        psf_file, to_form=tmp_path / "copy.psf", return_report=True, strict=True
    )
    assert report.outcome == "exact"
    assert Path(copy).read_text() == text
    parsed = app.CharmmPsfFile(psf_file)
    parsed.atom_list[0].charge = 0.0
    path, report = msm.convert(
        parsed, to_form=tmp_path / "rebuilt.psf", return_report=True
    )
    assert "particle_mass" in {issue.attribute for issue in report.issues}
    reopened = app.CharmmPsfFile(str(path))
    assert reopened.atom_list[0].charge == 0.0
    assert reopened.atom_list[0].attype == 123
    assert reopened.atom_list[0].mass.value_in_unit(dalton) == pytest.approx(
        Mass["C"], abs=5.01e-5
    )
    assert parsed.atom_list[0].mass.value_in_unit(dalton) == 13.0034


def test_psf_mechanics_survive_h5msm_and_name_selection(source, tmp_path):
    hs, report = msm.convert(
        source, to_form=tmp_path / "selected.h5msm", return_report=True
    )
    assert "particle_mass" in {issue.attribute for issue in report.issues}
    for item in (source, hs, msm.convert(hs)):
        types, charges = msm.get(
            item,
            element="atom",
            selection="atom_name=='O1'",
            atom_ff_type=True,
            partial_charge=True,
        )
        assert types.tolist() == ["OT"]
        np.testing.assert_array_equal(charges, [-0.5])


def test_empty_psf_graph_is_explicit_even_for_template_atoms(psf_file):
    text = PSF_TEXT.replace("LIG", "ALA").replace("C1 ", "N  ").replace("O1 ", "CA ")
    text = text.replace("2 !NBOND: bonds", "0 !NBOND: bonds").replace(
        "         1         2         2         3", ""
    )
    Path(psf_file).write_text(text)
    parsed = msm.convert(psf_file, to_form="openmm.CharmmPsfFile")
    for item in (psf_file, parsed):
        native = msm.convert(item)
        assert msm.get(native, n_bonds=True) == 0
        assert msm.get(native, connectivity_completeness=True) == "complete"


EDGES = {
    ("file:psf", "file:psf"),
    ("file:psf", "openmm.CharmmPsfFile"),
    ("file:psf", "openmm.Topology"),
    ("file:psf", "molsysmt.MolSys"),
    ("file:psf", "molsysmt.Topology"),
    ("openmm.CharmmPsfFile", "openmm.CharmmPsfFile"),
    ("openmm.CharmmPsfFile", "openmm.Topology"),
    ("openmm.CharmmPsfFile", "molsysmt.Topology"),
    ("molsysmt.MolSys", "file:psf"),
    ("parmed.Structure", "file:psf"),
}


@pytest.mark.parametrize("origin,target", sorted(EDGES))
def test_declared_psf_edge_direct_and_public(origin, target, tmp_path):
    from tests.conversion_truth.test_declared_native_edges import _execute_direct

    app = pytest.importorskip("openmm.app")
    if target == "file:psf" and origin != target:
        pmd = pytest.importorskip("parmed")
    for route in ("direct", "public"):
        path = tmp_path / f"{route}.psf"
        path.write_text(PSF_TEXT)
        if origin == "openmm.CharmmPsfFile":
            item = app.CharmmPsfFile(str(path))
        elif origin == "molsysmt.MolSys":
            item = msm.convert(path)
        elif origin == "parmed.Structure":
            item = pmd.load_file(str(path)).copy(pmd.Structure)
        else:
            item = str(path)
        assert msm.get_form(item) == origin
        destination = tmp_path / f"{route}-out.psf" if target == "file:psf" else target
        if route == "direct":
            kwargs = {"output_filename": destination} if target == "file:psf" else {}
            result = _execute_direct(origin, target, item, **kwargs)
        else:
            result = msm.convert(item, to_form=destination)
        assert msm.get_form(result) == target
        assert path.read_text() == PSF_TEXT
        if target == "file:psf":
            assert Path(result) == destination
            if origin == target:
                assert destination.read_text() == PSF_TEXT
        if target in {"molsysmt.Topology", "openmm.Topology"}:
            assert msm.get(result, element="atom", atom_name=True) == ["C1", "O1", "H1"]
        else:
            assert msm.get(result, n_bonds=True) == 2
            np.testing.assert_array_equal(
                msm.get(result, partial_charge=True), [0.25, -0.5, 0.25]
            )
            assert msm.get(result, atom_ff_type=True).tolist() == ["CT1", "OT", "HT"]


def test_psf_get_returns_parser_types_while_a_whole_file_copy_keeps_spelling(
    psf_file, tmp_path
):
    text = PSF_TEXT.replace("CT1", "C.ar").replace("OT ", "007")
    Path(psf_file).write_text(text)
    parsed = msm.convert(psf_file, to_form="openmm.CharmmPsfFile")
    assert [a.attype for a in parsed.atom_list] == ["C.AR", 7, "HT"]
    for item in (psf_file, parsed, msm.convert(psf_file)):
        assert msm.get(item, atom_ff_type=True).tolist() == ["C.AR", "7", "HT"]
    copy = msm.convert(psf_file, to_form=tmp_path / "labels.psf")
    assert Path(copy).read_bytes() == Path(psf_file).read_bytes()


@pytest.mark.parametrize("provider", ["file", "openmm"])
def test_psf_selected_ion_inventory_preserves_charge_scope(
    provider, tmp_path, monkeypatch
):
    app = pytest.importorskip("openmm.app")
    pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    stem, tail = PSF_TEXT.split("         3 !NATOM")
    _, tail = tail.split("         0 !NTHETA")
    path = tmp_path / "salt.psf"
    path.write_text(
        stem
        + """         2 !NATOM
         1 ION      1        POT      POT      POT      1.000000       39.0983
         2 ION      2        CLA      CLA      CLA     -1.000000       35.4530

         0 !NBOND: bonds

         0 !NTHETA"""
        + tail
    )
    source = app.CharmmPsfFile(str(path)) if provider == "openmm" else str(path)
    model, receipt = msm.convert(
        source, to_form="molsysmt.MolSys", selection=[1], return_recorda=True
    )
    assert msm.get(model, n_ions=True) == 1
    assert msm.get(model, element="group", group_name=True) == ["CLA"]
    assert model.molecular_mechanics.partial_charge.tolist() == [-1.0]
    assert model.molecular_mechanics.atom_ff_type.tolist() == ["CLA"]
    assert not msm.has_attribute(model, "formal_charge")
    path = receipt.operations[0]["outputs"]["conversion_path"]
    facts = [
        leg["openmm_native_inventory"]
        for leg in path
        if "openmm_native_inventory" in leg
    ]
    assert facts == [{"isolated_charmm_ions": {"CLA": 1}}]
