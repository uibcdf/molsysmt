"""Check that a selected ParmEd graph cannot stand in for its potential."""

import pytest

import molsysmt as msm

pmd = pytest.importorskip("parmed")


def _source():
    item = pmd.Structure()
    for i in range(5):
        item.add_atom(
            pmd.Atom(name=f"C{i}", atomic_number=6, number=i + 1),
            "LIG",
            42,
            chain="A",
            inscode="B" if i < 2 else "",
        )
    return item


def _losses(item, target="molsysmt.MolSys", **kwargs):
    report = msm.get_conversion_report(item, to_form=target, **kwargs)
    assert not report.is_exhaustive
    return {issue.attribute: issue.scope for issue in report.issues}


def test_insertion_codes_follow_the_selected_route_and_group_boundaries():
    pytest.importorskip("openmm")
    item = _source()
    direct, report = msm.convert(item, to_form="openmm.Topology", return_report=True)
    assert [(r.id, r.insertionCode) for r in direct.residues()] == [
        ("42", "B"),
        ("42", ""),
    ]
    assert "insertion_code" not in {i.attribute for i in report.issues}
    native, report = msm.convert(item, return_report=True)
    assert {i.attribute: i.scope for i in report.issues} == {
        "insertion_code": "source_metadata"
    }
    assert native.topology.groups.group_id.tolist() == ["42", "42"]
    assert native.topology.atoms.group_index.tolist() == [0, 0, 1, 1, 1]
    assert [
        r.insertionCode
        for r in msm.convert(native, to_form="openmm.Topology").residues()
    ] == ["", ""]
    assert _losses(item, "mdtraj.Topology")["insertion_code"] == "source_metadata"
    assert _losses(item, selection=[2, 4]) == {}
    assert item.residues[0].insertion_code == "B"


def test_repeated_chain_labels_do_not_merge_across_an_omitted_chain():
    pytest.importorskip("openmm")
    source = pmd.Structure()
    for i, label in enumerate("ABA"):
        source.add_atom(
            pmd.Atom(name="C", atomic_number=6, number=i + 1), "LIG", 7, chain=label
        )
    selected = [0, 2]
    native = msm.convert(source, selection=selected)
    direct = msm.convert(source, to_form="openmm.Topology", selection=selected)
    assert (
        native.topology.chains.chain_id.tolist()
        == [chain.id for chain in direct.chains()]
        == ["A", "A"]
    )
    assert native.topology.atoms.chain_index.tolist() == [0, 1]


@pytest.mark.parametrize("via_type", [False, True])
def test_lj_assignment_including_explicit_zero_is_not_a_default(via_type):
    source = _source()
    atom = source.atoms[4]
    assert atom.epsilon == 0.0
    assert not _losses(source, selection=[4])
    if via_type:
        atom.atom_type = pmd.AtomType("CT", 1, 12.0, 6)
        atom.atom_type.set_lj_params(0.0, 0.0)
    else:
        atom.epsilon = 0.0
    assert atom.epsilon == 0.0
    assert _losses(source, selection=[4]) == {
        "lennard_jones_parameters": "molecular_mechanics"
    }
    assert not _losses(source, selection=[2, 3])
    with pytest.raises(
        msm.NotCompatibleConversionError, match="lennard_jones_parameters"
    ):
        msm.convert(source, atom_indices=[4], strict=True)
    msm.convert(source, atom_indices=[2, 3], strict=True)


def test_typed_interactions_require_every_selected_endpoint():
    source = _source()
    atoms = source.atoms
    source.bonds.append(pmd.Bond(atoms[0], atoms[1], type=pmd.BondType(100, 1.5)))
    source.angles.append(pmd.Angle(*atoms[1:4], type=pmd.AngleType(40, 110)))
    source.dihedrals.append(
        pmd.Dihedral(*atoms[1:], type=pmd.DihedralType(0, 3, 180, scee=1.2, scnb=2.0))
    )
    assert _losses(source, selection=[2, 3, 4]) == {}
    selected = _losses(source, selection=[4, 3, 2, 1, 1])
    assert "bond_mechanical_parameters" not in selected
    assert selected["angle_mechanical_parameters"] == "molecular_mechanics"
    assert selected["torsion_mechanical_parameters"] == "molecular_mechanics"
    assert _losses(source)["bond_mechanical_parameters"] == "molecular_mechanics"
    assert (
        _losses(source, "openmm.Topology", selection=[1, 2, 3])[
            "angle_mechanical_parameters"
        ]
        == "molecular_mechanics"
    )


def test_exclusions_and_explicit_pair_overrides_are_distinct(tmp_path):
    source = _source()
    atoms = source.atoms
    atoms[2].exclude(atoms[4])
    source.adjusts.append(
        pmd.NonbondedException(
            atoms[2], atoms[3], type=pmd.NonbondedExceptionType(3, 0.2, 0.5)
        )
    )
    target = tmp_path / "selected.h5msm"
    assert _losses(source, target, selection=[2, 4]) == {
        "exclusions": "molecular_mechanics"
    }
    assert _losses(source, target, selection=[3, 2]) == {
        "exceptions": "molecular_mechanics"
    }
    assert _losses(source, target, selection=[3, 4]) == {}
    with pytest.raises(msm.NotCompatibleConversionError, match="exceptions"):
        msm.convert(source, to_form=target, selection=[2, 3, 4], strict=True)
    assert not target.exists()
    assert atoms[2].exclusion_partners == [atoms[4]]
    assert source.adjusts[0].type.chgscale == 0.5


def test_partial_charges_and_labels_are_separate_from_effective_parameters(tmp_path):
    source = _source()
    source.atoms[2].charge = 0.0
    source.atoms[2].type = "CT"
    source.atoms[2].mass = 13.0
    source.atoms[2].sigma = 3.4
    source.atoms[2].epsilon = 0.25
    selection = [2, 4]
    expected = {"particle_mass", "lennard_jones_parameters"}
    for target in (
        "molsysmt.MolSys",
        "molsysmt.MolecularMechanics",
        tmp_path / "selected.h5msm",
    ):
        result, report = msm.convert(
            source, to_form=target, selection=selection, return_report=True
        )
        assert report == msm.get_conversion_report(
            source, to_form=target, selection=selection
        )
        assert {
            i.attribute for i in report.issues if i.scope == "molecular_mechanics"
        } == expected
        if target != "molsysmt.MolecularMechanics":
            result = msm.convert(result).molecular_mechanics
        assert result.n_particles is None
        assert float(result.partial_charge[0]) == 0.0
        assert result.atom_ff_type[0] == "CT"
    dropped = _losses(source, "molsysmt.MolSysBuilder", selection=selection)
    assert set(dropped) >= expected | {"atom_ff_type", "partial_charge"}
    assert (
        _losses(source, "openmm.Topology", selection=selection)["partial_charge"]
        == "molecular_mechanics"
    )
    assert source.atoms[2].epsilon == 0.25


def test_nbfix_requires_both_selected_type_partners():
    source = _source()
    a, b = pmd.AtomType("A", 1, 12.0, 6), pmd.AtomType("B", 2, 12.0, 6)
    a.add_nbfix("B", 3.1, 0.25)
    b.add_nbfix("A", 3.1, 0.25)
    source.atoms[2].atom_type = source.atoms[3].atom_type = a
    source.atoms[4].atom_type = b
    assert "nbfix" not in _losses(source, selection=[2, 3])
    assert _losses(source, selection=[2, 4])["nbfix"] == "molecular_mechanics"


def test_preflight_neither_loads_the_writer_nor_materializes_the_source(monkeypatch):
    from molsysmt.form import _dict_modules

    source = _source()
    source.atoms[3].epsilon = 0.125
    monkeypatch.setitem(
        _dict_modules["parmed.Structure"]._convert_to,
        "molsysmt.MolSys",
        "unloaded_reader",
    )
    monkeypatch.setitem(
        _dict_modules["molsysmt.MolSys"]._convert_to,
        "molsysmt.MolSysBuilder",
        "unloaded_writer",
    )
    report = msm.get_conversion_report(
        source, to_form="molsysmt.MolSysBuilder", selection=[3]
    )
    assert [i.attribute for i in report.issues] == ["lennard_jones_parameters"]
    with pytest.raises(
        msm.NotCompatibleConversionError, match="lennard_jones_parameters"
    ):
        msm.convert(
            source, to_form="molsysmt.MolSysBuilder", selection=[3], strict=True
        )


def test_selected_pair_rules_are_distinct_from_explicit_exclusions():
    item = _source()
    assert not _losses(item, selection=[2, 3])
    item.nrexcl = 2
    item.combining_rule = "geometric"
    assert _losses(item, selection=[2, 3]) == {
        "nrexcl": "molecular_mechanics",
        "combining_rule": "molecular_mechanics",
    }
    assert not _losses(item, selection=[2])


def test_charge_and_label_omissions_agree_before_and_after_import(
    tmp_path, monkeypatch
):
    pytest.importorskip("openmm")
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    source = _source()
    source.atoms[2].charge = 0.0
    source.atoms[2].type = "CT"
    native = msm.convert(source)
    for item in (source, native):
        report = msm.get_conversion_report(
            item, to_form="openmm.Topology", selection=[2]
        )
        assert "molecular_mechanics" in report.audited_scopes
        assert {
            i.attribute for i in report.issues if i.scope == "molecular_mechanics"
        } == {"partial_charge", "atom_ff_type"}
        omitted = _losses(item, "openmm.Topology", selection=[3])
        assert "partial_charge" not in omitted and "atom_ff_type" not in omitted
    (_, report), view = msm.convert(
        source,
        to_form="openmm.Topology",
        selection=[0, 2, 2],
        return_report=True,
        return_recorda=True,
    )
    (leg,) = view.operations[0]["outputs"]["conversion_path"]
    facts = leg["parmed_projection"]
    assert facts["n_insertion_codes"] == 1 and facts["insertion_codes_transferred"]
    assert facts["n_assigned_charges"] == facts["n_atom_ff_types"] == 1
    assert not facts["atom_assignments_transferred"]
    assert "insertion_code" not in {i.attribute for i in report.issues}
    assert recorda.inspect_operation(view.journal_path, view.operation_id) == view


def _water():
    item = pmd.Structure()
    for number, (name, element, mass) in enumerate(
        [("O", 8, 15.999), ("H1", 1, 1.008), ("H2", 1, 1.008)], start=1
    ):
        atom = pmd.Atom(name=name, atomic_number=element, number=number, mass=mass)
        item.add_atom(atom, "HOH", 1, chain="A")
    for hydrogen in item.atoms[1:]:
        item.bonds.append(pmd.Bond(item.atoms[0], hydrogen))
    return item


def test_untyped_water_can_still_receive_a_model_on_demand():
    openmm = pytest.importorskip("openmm")
    item = _water()
    system = msm.convert(item, to_form="openmm.System", non_bonded_method="no cutoff")
    force = next(f for f in system.getForces() if isinstance(f, openmm.NonbondedForce))
    assert force.getNumParticles() == 3
    assert (
        force.getParticleParameters(0)[2].value_in_unit(openmm.unit.kilojoules_per_mole)
        > 0.0
    )
    assert not msm.has_attribute(item, "partial_charge")


@pytest.mark.parametrize(
    "field",
    [
        "atom_ff_type",
        "lennard_jones_parameters",
        "bond_mechanical_parameters",
        "nrexcl",
    ],
)
def test_automatic_system_cannot_replace_parmed_assignments(field):
    pytest.importorskip("openmm")
    item = _water()
    if field == "atom_ff_type":
        item.atoms[0].type = "OW"
    elif field == "lennard_jones_parameters":
        item.atoms[0].sigma = 3.50
        item.atoms[0].epsilon = 0.125
    elif field == "bond_mechanical_parameters":
        item.bonds[0].type = pmd.BondType(432.0, 0.96)
    else:
        item.nrexcl = 2
    assert _losses(item, "openmm.System")[field] == "molecular_mechanics"
    with pytest.raises(msm.UnsupportedMechanicalControlError, match=field):
        msm.convert(item, to_form="openmm.System", non_bonded_method="no cutoff")
    with pytest.raises(msm.UnsupportedMechanicalControlError, match=field):
        msm.molecular_mechanics.get_model_recipe(item)
    assert msm.convert(item, to_form="openmm.Topology").getNumAtoms() == 3


@pytest.mark.parametrize("capture", [True, False])
@pytest.mark.parametrize(
    "method", ["convert", "get_model_recipe", "get_potential_energy", "get_forces"]
)
def test_rejected_model_records_only_detected_fields(method, capture, tmp_path):
    import re

    pytest.importorskip("openmm")
    recorda = pytest.importorskip("recorda")
    source = _water()
    source.atoms[0].epsilon = 0.0
    source.coordinates = [[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0]]
    if method == "convert":
        profile = "molecular_conversion"
        function, options = msm.convert, {"to_form": "openmm.System"}
    else:
        profile = "molecular_mechanics"
        function = getattr(msm.molecular_mechanics, method)
        options = {} if method == "get_model_recipe" else {"platform": "Reference"}
    path = tmp_path / "failed.jsonl"
    policy = recorda.CapturePolicy(profiles=[profile], outputs=capture)
    with recorda.session("failed", path=path, capture_policy=policy):
        with pytest.raises(msm.UnsupportedMechanicalControlError) as caught:
            function(source, return_recorda=True, **options)
    operation_id = re.search(r"operation_id=([0-9a-f-]+)", str(caught.value.__notes__))[
        1
    ]
    journal = recorda.inspect_operation(path, operation_id)
    assert journal.status == "failed"
    failed = journal.operations[0]
    assert failed["exception"]["message"]["kind"] == "omitted"
    expected = dict(
        reason="unsupported_mechanical_controls", fields=["lennard_jones_parameters"]
    )
    assert failed["outputs"] == ({"rejection": expected} if capture else {})
