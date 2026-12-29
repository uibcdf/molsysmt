"""Inspect supplied OpenMM forces independently of a declared water policy."""

import json

import pytest

import molsysmt as msm
from molsysmt._private.smonitor import (
    ArgumentChoiceError,
    ArgumentError,
    StructuralInconsistencyError,
)

mm = pytest.importorskip("openmm")
app = pytest.importorskip("openmm.app")
inspect_water = msm.third_party.openmm.get_water_constraints


def _water(top, chain, name="HOH"):
    group = top.addResidue(name, chain)
    h1 = top.addAtom("H1", app.element.hydrogen, group)
    oxygen = top.addAtom("O", app.element.oxygen, group)
    h2 = top.addAtom("H2", app.element.hydrogen, group)
    top.addBond(oxygen, h1)
    top.addBond(oxygen, h2)
    return group


def _source():
    top = app.Topology()
    _water(top, top.addChain())
    return top


@pytest.mark.parametrize("rigid", [False, True])
def test_tip3p_effective_terms_ignore_a_conflicting_request(rigid):
    top = _source()
    system = app.ForceField("amber14/tip3p.xml").createSystem(
        top, constraints=app.HBonds, rigidWater=rigid
    )
    xml = mm.XmlSerializer.serialize(system)
    report = inspect_water(system, top, constraints="hbonds", rigid_water=not rigid)
    assert mm.XmlSerializer.serialize(system) == xml
    assert report["requested"] == {"constraints": "hbonds", "rigid_water": not rigid}
    assert report["status"] == "evaluated"
    (row,) = report["groups"]
    assert row["ohh_particle_indices"] == [1, 0, 2]
    assert row["oh_nm"] == pytest.approx([0.09572, 0.09572])
    if rigid:
        assert report["effective"]["distance_counts"] == {"three_distances": 1}
        assert row["hh_nm"] == pytest.approx(0.15139006545)
        assert row["angle_class"] == "absent" and not row["harmonic_angles"]
    else:
        assert report["effective"]["distance_counts"] == {"two_oh": 1}
        assert row["hh_nm"] is None and row["angle_class"] == "harmonic"
        (term,) = row["harmonic_angles"]
        assert term["angle_rad"] == pytest.approx(1.82421813)
        assert term["k_kj_mol_rad2"] == pytest.approx(836.8)
    unspecified = inspect_water(system, top)
    assert unspecified["requested"] == {"constraints": None, "rigid_water": None}
    assert unspecified["groups_sha256"] == report["groups_sha256"]
    assert unspecified["effective"] == report["effective"]
    json.dumps(report, allow_nan=False)


def test_mixed_distances_and_reordered_angles_keep_global_indices(
    tmp_path, monkeypatch
):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    top = app.Topology()
    chain = top.addChain()
    ion = top.addResidue("NA", chain)
    top.addAtom("Na", app.element.sodium, ion)
    for name in ("HOH", "WAT", "SOL", "TIP3"):
        _water(top, chain, name)
    system = mm.System()
    for a in top.atoms():
        system.addParticle(a.element.mass)
    for i, j in [(1, 2), (3, 2), (3, 1), (5, 4), (5, 6), (7, 8), (0, 1)]:
        system.addConstraint(i, j, 0.15 if (i, j) == (3, 1) else 0.1)
    angles = mm.HarmonicAngleForce()
    angles.addAngle(6, 5, 4, 1.8, 100.0)
    angles.addAngle(9, 8, 7, 1.7, 0)
    angles.addAngle(4, 6, 5, 1.7, 150.0)
    system.addForce(angles)
    report, view = inspect_water(system, top, rigid_water=True, return_recorda=True)
    facts = recorda.inspect_operation(view.journal_path, view.operation_id).operations[
        0
    ]["outputs"]["water_constraints"]
    assert facts["effective"] == report["effective"]
    assert facts["groups_sha256"] == report["groups_sha256"]
    assert "groups" not in facts
    assert facts["examples"][1]["harmonic_angle"]["k_kj_mol_rad2"] == 100.0
    effective = report["effective"]
    assert effective["n_water_constraints"] == 6
    assert effective["n_constraints"] == 7
    assert effective["distance_class"] == effective["angle_class"] == "mixed"
    assert effective["distance_counts"] == dict(
        three_distances=1, two_oh=1, other=1, none=1
    )
    assert effective["angle_counts"] == dict(absent=2, harmonic=1, zero_strength=1)
    assert [r["group_index"] for r in report["groups"]] == [1, 2, 3, 4]
    assert report["groups"][1]["ohh_particle_indices"] == [5, 4, 6]


def test_unrecognized_names_and_custom_angles_cannot_certify_absence():
    top = _source()
    chain = top.addChain()
    _water(top, chain, "UNK")
    bad = top.addResidue("HOH", chain)
    top.addAtom("O", app.element.oxygen, bad)
    system = mm.System()
    for atom in top.atoms():
        system.addParticle(atom.element.mass)
    custom = mm.CustomAngleForce("theta")
    custom.addAngle(0, 1, 2, [])
    system.addForce(custom)
    report = inspect_water(system, top)
    assert report["status"] == "partial"
    assert report["effective"]["n_assessed_groups"] == 1
    assert report["effective"]["angle_counts"] == {"unknown": 3}
    assert report["effective"]["unassessed_force_types"] == ["CustomAngleForce"]
    assert report["groups"][1]["reason"] == "unrecognized_water_name"
    assert report["groups"][2]["reason"] == "unsupported_water_composition"


def test_extra_site_is_not_a_water_distance_and_only_virtual_extras_are_supported():
    top = _source()
    group = next(top.residues())
    top.addAtom("M", None, group)
    system = mm.System()
    for mass in (1, 16, 1, 0):
        system.addParticle(mass)
    before = inspect_water(system, top)
    assert before["status"] == "unevaluated"
    assert before["effective"]["distance_counts"] == {"unknown": 1}
    system.setVirtualSite(3, mm.ThreeParticleAverageSite(0, 1, 2, 0.1, 0.8, 0.1))
    (row,) = inspect_water(system, top)["groups"]
    assert row["ohh_particle_indices"] == [1, 0, 2]
    assert row["particle_indices"] == [0, 1, 2, 3]
    assert row["distance_class"] == "none"


def test_invalid_axes_requests_and_duplicate_constraints_are_refused():
    system = mm.System()
    top = _source()
    with pytest.raises(StructuralInconsistencyError):
        inspect_water(system, top)
    for mass in (1, 16, 1):
        system.addParticle(mass)
    with pytest.raises(ArgumentError):
        inspect_water(system, system)
    with pytest.raises(ArgumentError):
        inspect_water(system, top, rigid_water="yes")
    with pytest.raises(ArgumentChoiceError):
        inspect_water(system, top, constraints="unexpected")
    system.addConstraint(0, 1, 0.1)
    system.addConstraint(1, 0, 0.1)
    with pytest.raises(StructuralInconsistencyError):
        inspect_water(system, top)
