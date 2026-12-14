"""Independent ProtOr checks for group identity, one-pass assignment and evidence."""

import json
from hashlib import sha256

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt.physchem.atoms import protor

radii = msm.physchem.get_protor_vdw_radius


@pytest.fixture
def peptide():
    return msm.build.build_peptide("AceAlaNme")


@pytest.mark.parametrize("selection", [[], [18, 14, 8, 18, 0], "atom_type=='C'"])
@pytest.mark.parametrize("form", ["native", "topology"])
@pytest.mark.parametrize("length", ["nm", "pm"])
def test_aligned_single_evaluation(peptide, selection, form, length, monkeypatch):
    source = peptide if form == "native" else peptide.topology
    expected = [1, 4, 8, 10, 14, 18] if isinstance(selection, str) else selection
    before = peptide.topology.atoms.copy()
    before_xyz = puw.get_value(peptide.structures.coordinates).copy()
    with puw.context(standard_units=[length, "fs", "coulomb"]):
        types, rules = msm.physchem.get_protor_atom_type(source, selection=selection)
        reference = msm.physchem.get_atomic_radius(
            source, selection=selection, definition="protor"
        )
        calls = []
        original = protor._assign

        def counted(*args, **kwargs):
            calls.append(1)
            return original(*args, **kwargs)

        monkeypatch.setattr(protor, "_assign", counted)
        result = radii(source, selection=selection, return_report=True)
        assert calls == [1]
        np.testing.assert_array_equal(
            puw.get_value(result["radii"], to_unit="nm"),
            puw.get_value(reference, to_unit="nm"),
        )
        report = result["report"]
        assert report["atom_indices"] == expected
        assert report["protor_types"] == types.tolist()
        assert report["typing_provenance"] == rules.tolist()
        assert report["radii_nm"] == puw.get_value(reference, to_unit="nm").tolist()
        assert sum(report["source_counts"].values()) == len(expected)
        json.dumps(report, allow_nan=False)
    assert before.equals(peptide.topology.atoms)
    np.testing.assert_array_equal(
        before_xyz, puw.get_value(peptide.structures.coordinates)
    )


def test_caps_and_implicit_hydrogens(peptide):
    # Both C atoms have the same name but distinct bonding and chemical groups.
    report = radii(peptide, selection=[18, 14, 1, 8, 4, 5, 0], return_report=True)[
        "report"
    ]
    assert report["protor_types"] == [
        "C4H3",
        "C3H0",
        "C4H3",
        "C4H1",
        "C3H0",
        "O1H0",
        None,
    ]
    assert report["typing_provenance"] == [
        "terminal_cap",
        "protein_backbone",
        "terminal_cap",
        "protein_backbone",
        "terminal_cap",
        "terminal_cap",
        "ignored",
    ]
    np.testing.assert_allclose(
        report["radii_nm"],
        [0.188, 0.161, 0.188, 0.188, 0.161, 0.142, 0.110],
        rtol=0,
        atol=1e-14,
    )
    assert report["reference_doi"] == "10.1006/jmbi.1999.2829"
    assert report["source_counts"] == {"typed": 6, "explicit_hydrogen": 1}
    heavy = msm.extract(peptide, selection="atom_type!='H'")
    without = radii(heavy, return_report=True)["report"]
    full = radii(peptide, selection="atom_type!='H'", return_report=True)["report"]
    for name in ["protor_types", "radii_nm", "typing_provenance", "radius_sources"]:
        assert full[name] == without[name]


def test_mdtraj_syntax_and_variant_alias():
    pytest.importorskip("mdtraj")
    builder = msm.MolSysBuilder()
    indices = [
        builder.add_atom(atom_name=name, atom_type=element)
        for name, element in [("ND1", "N"), ("CA", "C"), ("NE2", "N")]
    ]
    builder.add_group(indices, group_name="HSD")
    source = builder.build()
    r = radii(
        source, selection="name ND1 or name NE2", syntax="MDTraj", return_report=True
    )["report"]
    assert r["atom_indices"] == [0, 2] and r["protor_types"] == ["N3H1", "N3H0"]


def test_coincident_names_do_not_turn_nonprotein_atoms_into_backbone():
    builder = msm.MolSysBuilder()
    ids = [
        builder.add_atom(atom_name=n, atom_type=e)
        for n, e in [("CA", "Ca"), ("C", "C"), ("S", "S"), ("O", "O")]
    ]
    builder.add_group(ids, group_name="LIG")
    builder.add_bond(ids[1], ids[2])
    builder.add_bond(ids[2], ids[3])
    r = radii(builder.build(), selection=[2, 0, 1, 3], return_report=True)["report"]
    assert r["protor_types"] == ["S2H0", None, None, None]
    assert r["radius_sources"] == [
        "inferred",
        "vdw_fallback",
        "element_fallback",
        "element_fallback",
    ]
    np.testing.assert_allclose(r["radii_nm"], [0.177, 0.231, 0.188, 0.142])


def test_missing_group_names_are_explicit_fallbacks():
    source = msm.convert(msm.systems["caffeine"]["caffeine.sdf"])
    r = radii(source, selection=[1, 0, 7, 1], return_report=True)["report"]
    assert r["typing_provenance"] == ["element_fallback"] * 4
    assert r["reference_doi"] is None
    assert r["protor_types"] == [None] * 4
    np.testing.assert_allclose(r["radii_nm"], [0.164, 0.188, 0.142, 0.164])


def test_recorda_reopens_and_respects_policy(peptide, tmp_path, monkeypatch):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "private"))
    ids = [18, 8, 14] * 100
    out, view = radii(peptide, selection=ids, return_report=True, return_recorda=True)
    assert view == recorda.inspect_operation(view.journal_path, view.operation_id)
    report = out["report"]
    facts = view.operations[0]["outputs"]
    assert facts["protor_axis"]["atom_indices"] == dict(
        count=300, status="omitted_by_size"
    )
    assert facts["protor_radii"]["chemical_state_index"] == 0
    assert facts["protor_radii"]["examples"]["atom_indices"] == ids[:8]
    rows = {
        k: report[k]
        for k in [
            "atom_indices",
            "radii_nm",
            "protor_types",
            "typing_provenance",
            "radius_sources",
        ]
    }
    expected = sha256(
        json.dumps(rows, sort_keys=True, allow_nan=False).encode()
    ).hexdigest()
    assert (
        expected
        == report["assignment_sha256"]
        == facts["protor_radii"]["assignment_sha256"]
    )
    _, general = msm.physchem.get_atomic_radius(
        peptide, definition="protor", selection=ids, return_recorda=True
    )
    assert general.operations[0]["outputs"]["protor_radii"] == facts["protor_radii"]
    policy = recorda.CapturePolicy(profiles=["physchem"], inputs=False, outputs=False)
    with recorda.session(
        "limited", path=tmp_path / "limited.jsonl", capture_policy=policy
    ):
        another, limited = radii(
            peptide, selection=ids, return_report=True, return_recorda=True
        )
        assert another["report"] == report
        assert limited.operations[0]["outputs"] == {}


@pytest.mark.parametrize(
    "options",
    [
        {"return_report": 1},
        {"return_recorda": "yes"},
        {"chemical_state": False},
        {"chemical_state": -1},
    ],
)
def test_invalid_controls(peptide, options):
    with pytest.raises(msm.ArgumentError):
        radii(peptide, **options)


def test_active_journal_uses_ordinary_returns_and_policy_keeps_outer_receipt(
    peptide, tmp_path
):
    recorda = pytest.importorskip("recorda")
    with recorda.session("ordinary", path=tmp_path / "normal.jsonl"):
        with recorda.call("user.audit", return_recorda=True) as parent:
            elemental = msm.physchem.get_atomic_radius(peptide)
            typed = radii(peptide)
            kinds, rules = msm.physchem.get_protor_atom_type(peptide)
            report = msm.structure.get_steric_overlaps(
                peptide, radius_definition="protor", include_hydrogens=False
            )
    assert puw.is_quantity(typed) and puw.is_quantity(elemental)
    assert len(kinds) == len(rules) == len(typed) == len(elemental)
    operations = parent.record.operations
    assert [op["name"] for op in operations] == [
        "user.audit",
        "molsysmt.physchem.get_atomic_radius",
        "molsysmt.physchem.get_protor_vdw_radius",
        "molsysmt.physchem.get_protor_atom_type",
        "molsysmt.structure.get_steric_overlaps",
        "molsysmt.physchem.get_protor_vdw_radius",
    ]
    assert operations[-1]["parent_id"] == operations[-2]["id"]
    digest = report["radius_assignment"]["assignment_sha256"]
    assert operations[-1]["outputs"]["protor_radii"]["assignment_sha256"] == digest
    policy = recorda.CapturePolicy(profiles=["steric_overlaps"])
    with recorda.session(
        "selected", path=tmp_path / "selected.jsonl", capture_policy=policy
    ):
        again, view = msm.structure.get_steric_overlaps(
            peptide,
            radius_definition="protor",
            include_hydrogens=False,
            return_recorda=True,
        )
    assert again == report
    (operation,) = view.operations
    assert (
        operation["outputs"]["steric_overlaps"]["radius_assignment"][
            "assignment_sha256"
        ]
        == digest
    )
