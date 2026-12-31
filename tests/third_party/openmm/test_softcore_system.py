"""Independent Reference controls for direct-space coupling and live state."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import ArgumentError

mm = pytest.importorskip("openmm")
u = mm.unit
api = msm.third_party.openmm
build = api.build_softcore_system
update = api.set_softcore_coupling


def _source(method):
    m = msm.build.build_peptide("AceAlaNme", engine="MolSysMT")
    order = [*msm.select(m, 'atom_type!="H"'), *msm.select(m, 'atom_type=="H"')]
    m = msm.permute_atoms(m, order)
    if method in ("CutoffPeriodic", "PME"):
        msm.set(m, box=puw.quantity(np.eye(3)[None] * 3.6, "nm"))
    extra = {} if method == "NoCutoff" else dict(cutoff_distance="1 nm")
    p = api.build_parameterized_system(
        m, {}, non_bonded_method=method, constraints=None, **extra
    )
    return m, p


def _context(system, xyz):
    ctx = mm.Context(
        system, mm.VerletIntegrator(0.001), mm.Platform.getPlatformByName("Reference")
    )
    ctx.setPositions(xyz * u.nanometer)
    return ctx


def _read(ctx):
    s = ctx.getState(getEnergy=True, getForces=True)
    return s.getPotentialEnergy().value_in_unit(u.kilojoule_per_mole), s.getForces(
        asNumpy=True
    ).value_in_unit(u.kilojoule_per_mole / u.nanometer)


def _same(a, b):
    for x, y in zip(_read(a), _read(b), strict=True):
        np.testing.assert_allclose(x, y, atol=2.0e-8, rtol=5.0e-11)


@pytest.mark.parametrize("method", ["NoCutoff", "CutoffNonPeriodic", "CutoffPeriodic"])
def test_live_endpoints_volume_exception_and_restart(method, tmp_path, monkeypatch):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    m, p = _source(method)
    original = mm.XmlSerializer.serialize(p["system"])
    xyz = puw.get_value(p["coordinates"], to_unit="nm")[0].copy()
    a, b = list(range(0, 22, 2)), list(range(1, 22, 2))
    result, op = build(m, p, a, b, return_recorda=True)
    r = result["report"]
    assert r["atom_indices_a"] == a
    forward = np.asarray(p["report"]["atom_map"]["source_to_output_atom_indices"])
    assert r["particle_indices_b"] == forward[b].tolist() != b
    assert r["n_coupled_pairs"] + r["n_cross_exceptions"] == 121
    assert r["n_modified"] and r["n_excluded"] and r["n_cross_exceptions"]
    assert r["source_system_sha256"] != r["system_sha256"]
    assert (
        op.operations[0]["outputs"]["softcore_system"]["system_sha256"]
        == r["system_sha256"]
    )
    assert recorda.inspect_operation(op.journal_path, op.operation_id) == op
    before, after = _context(p["system"], xyz), _context(result["system"], xyz)
    _same(before, after)
    if method == "CutoffPeriodic":
        assert r["dispersion"] == "split_by_volume"
        for ctx in (before, after):
            ctx.setPeriodicBoxVectors(*[mm.Vec3(*v) for v in np.eye(3) * 4.3])
        _same(before, after)
    out, op = update(
        after, result, sterics=0.45, electrostatics=0.2, return_recorda=True
    )
    assert out["platform"] == "Reference"
    assert out["previous_sterics"] == out["previous_electrostatics"] == 1.0
    assert recorda.inspect_operation(op.journal_path, op.operation_id) == op
    saved = mm.XmlSerializer.serialize(
        after.getState(getParameters=True, getPositions=True)
    )
    mid = _read(after)
    assert mid[0] != pytest.approx(_read(before)[0])
    update(after, result, sterics=1, electrostatics=1)
    _same(before, after)
    after.setState(mm.XmlSerializer.deserialize(saved))
    assert after.getParameter(r["sterics_parameter"]) == 0.45
    assert after.getParameter(r["electrostatics_parameter"]) == 0.2
    for x, y in zip(_read(after), mid, strict=True):
        np.testing.assert_array_equal(x, y)
    assert mm.XmlSerializer.serialize(p["system"]) == original
    assert api.verify_parameterized_system(m, p)["status"] == "verified"


def test_independent_terms_close_contact_and_untouched_third_particles():
    m, p = _source("NoCutoff")
    nb = next(f for f in p["system"].getForces() if isinstance(f, mm.NonbondedForce))
    xyz = puw.get_value(p["coordinates"], to_unit="nm")[0].copy()
    inv = p["report"]["atom_map"]["output_to_source_atom_indices"]
    a, b = 1, 18
    assert not any(
        set(nb.getExceptionParameters(i)[:2]) == {a, b}
        for i in range(nb.getNumExceptions())
    )
    result = build(m, p, [inv[a]], [inv[b]])
    before, after = _context(p["system"], xyz), _context(result["system"], xyz)
    baseline, forces = _read(before)
    qa, sa, ea = nb.getParticleParameters(a)
    qb, sb, eb = nb.getParticleParameters(b)
    r = np.linalg.norm(xyz[a] - xyz[b])
    sigma = (sa + sb).value_in_unit(u.nanometer) / 2
    eps = np.sqrt((ea * eb).value_in_unit(u.kilojoule_per_mole**2))
    coulomb = 138.93545764438198 * (qa * qb).value_in_unit(u.elementary_charge**2) / r
    lj = 4 * eps * ((sigma / r) ** 12 - (sigma / r) ** 6)
    assert abs(lj) > 1.0e-8 and abs(coulomb) > 1.0e-8
    untouched = [i for i in range(22) if i not in (a, b)]
    for steric, q in ((0, 0), (1, 0), (0, 1)):
        update(after, result, sterics=steric, electrostatics=q)
        value, new = _read(after)
        assert baseline - value == pytest.approx(
            (1 - steric) * lj + (1 - q) * coulomb, abs=2e-8
        )
        np.testing.assert_allclose(new[untouched], forces[untouched], atol=2e-8)
    xyz[b] = xyz[a] + [1.0e-6, 0, 0]
    after.setPositions(xyz)
    update(after, result, sterics=0.4, electrostatics=0.3)
    energy, forces = _read(after)
    assert np.isfinite(energy) and np.isfinite(forces).all()
    assert np.max(np.abs(forces)) < 1e8


def test_invalid_map_selections_unsupported_physics_and_context_are_transactional():
    m, p = _source("CutoffNonPeriodic")
    snapshot = mm.XmlSerializer.serialize(p["system"])
    for a, b in [([1], [1]), ([0, 0], [1]), ([], [3]), ([True], [0]), ([23], [0])]:
        with pytest.raises(ArgumentError):
            build(m, p, a, b)
    result = build(m, p, [0], [4])
    xyz = puw.get_value(p["coordinates"], to_unit="nm")[0]
    ctx = _context(result["system"], xyz)
    for v in (-1, True, np.nan, 1.1):
        with pytest.raises(ArgumentError):
            update(ctx, result, sterics=0.5, electrostatics=v)
    with pytest.raises(ArgumentError):
        update(ctx, build(m, p, [0], [4]), sterics=0.2, electrostatics=0.3)
    assert set(dict(ctx.getParameters()).values()) == {1}
    p["report"]["atom_map"]["source_to_output_atom_indices"][0] = 1
    with pytest.raises(ArgumentError):
        build(m, p, [0], [4])
    assert mm.XmlSerializer.serialize(p["system"]) == snapshot
    m, p = _source("PME")
    snapshot = mm.XmlSerializer.serialize(p["system"])
    with pytest.raises(ArgumentError, match="Reciprocal"):
        build(m, p, [0], [4])
    assert mm.XmlSerializer.serialize(p["system"]) == snapshot


def test_second_parameter_failure_restores_first(monkeypatch):
    m, p = _source("NoCutoff")
    coupled = build(m, p, [0], [14])
    ctx = _context(coupled["system"], puw.get_value(p["coordinates"], to_unit="nm")[0])
    original = ctx.setParameter

    def fail_second(key, value):
        if key == coupled["report"]["electrostatics_parameter"] and value == 0.3:
            raise RuntimeError("rejected by live engine")
        return original(key, value)

    monkeypatch.setattr(ctx, "setParameter", fail_second)
    with pytest.raises(RuntimeError, match="live engine"):
        update(ctx, coupled, sterics=0.8, electrostatics=0.3)
    assert set(dict(ctx.getParameters()).values()) == {1.0}


def test_cross_exceptions_never_scale_and_other_restraints_survive():
    from molsysmt.third_party.openmm._softcore import transformed_system

    m, p = _source("CutoffPeriodic")
    src = p["system"]
    nb = next(f for f in src.getForces() if isinstance(f, mm.NonbondedForce))
    nb.setExceptionsUsePeriodicBoundaryConditions(True)
    nb.setForceGroup(3)
    pin = mm.CustomExternalForce("k_pin*x^2")
    pin.addGlobalParameter("k_pin", 4.0)
    pin.addParticle(2, [])
    pin.setForceGroup(5)
    src.addForce(pin)
    a, b = next(
        (a, b)
        for a, b, q, s, e in map(
            nb.getExceptionParameters, range(nb.getNumExceptions())
        )
        if q.value_in_unit(u.elementary_charge**2) != 0
    )
    roles = np.zeros(22, dtype=int)
    roles[a], roles[b] = 1, 2
    original = mm.XmlSerializer.serialize(src)
    system, report = transformed_system(src, roles)
    assert mm.XmlSerializer.serialize(src) == original
    assert report["force_group"] == 3 and report["exception_pbc"]
    assert report["n_cross_exceptions"] == 1
    xyz = puw.get_value(p["coordinates"], to_unit="nm")[0].copy()
    before, after = _context(src, xyz), _context(system, xyz)
    _same(before, after)
    for ctx in (before, after):
        ctx.setParameter("k_pin", 21.0)
    after.setParameter("msm_cross_electrostatics", 0.0)
    _same(before, after)
    after.setParameter("msm_cross_sterics", 0.0)
    # Dispersion is still a volume-dependent mean-field contribution.
    np.testing.assert_allclose(_read(before)[1], _read(after)[1], atol=2e-8)


@pytest.mark.parametrize("bad", ["companion", "offset", "switch", "collision"])
def test_reject_custom_pair_profiles_without_mutation(bad):
    from molsysmt.third_party.openmm._softcore import transformed_system

    s = mm.System()
    nb = mm.NonbondedForce()
    s.addForce(nb)
    for _ in range(2):
        s.addParticle(1.0)
        nb.addParticle(0.2, 0.3, 0.1)
    if bad == "companion":
        s.addForce(mm.CustomNonbondedForce("r"))
    if bad == "offset":
        nb.addGlobalParameter("extra", 1.0)
        nb.addParticleParameterOffset("extra", 0, 0.1, 0, 0)
    if bad == "switch":
        nb.setUseSwitchingFunction(True)
    if bad == "collision":
        aux = mm.CustomExternalForce("msm_cross_sterics*x")
        aux.addGlobalParameter("msm_cross_sterics", 1.0)
        s.addForce(aux)
    original = mm.XmlSerializer.serialize(s)
    with pytest.raises(ArgumentError):
        transformed_system(s, np.array([1, 2]))
    assert mm.XmlSerializer.serialize(s) == original


def test_both_queries_use_prepared_axes_and_preserve_sources():
    m, p = _source("CutoffNonPeriodic")
    result = build(m, p, "group_index==0", "group_index==2")
    report = result["report"]
    for side, group in (("a", 0), ("b", 2)):
        assert report[f"atom_indices_{side}"] == list(
            msm.select(m, f"group_index=={group}")
        )
    for key in ("chemistry_sha256", "recipe_sha256", "coordinates_nm_sha256"):
        assert report[key] == p["report"]["identity"][key]
    report["atom_map"]["source_to_output_atom_indices"][0] = -1
    assert api.verify_parameterized_system(m, p)["status"] == "verified"
