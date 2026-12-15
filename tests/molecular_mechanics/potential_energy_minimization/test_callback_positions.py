"""Check optimizer observations against OpenMM and unchanged live contexts."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import ArgumentConflictError

mm = pytest.importorskip("openmm")
puw = msm.pyunitwizard
minimize = msm.molecular_mechanics.potential_energy_minimization


def _context(*, constrained=False, stationary=False):
    system = mm.System()
    well = mm.CustomExternalForce("x^4+y*y+z*z")
    for index in range(3):
        system.addParticle(1.0)
        if index != 1:
            well.addParticle(index, [])
    if constrained:
        system.addConstraint(0, 1, 0.2)
    system.addForce(well)
    context = mm.Context(
        system,
        mm.VerletIntegrator(0.001),
        mm.Platform.getPlatformByName("CPU"),
        {"Threads": "1"},
    )
    positions = np.zeros((3, 3))
    if not stationary:
        positions[:, 0] = [2.0, 2.2, -0.5]
    context.setPositions(positions * mm.unit.nanometer)
    return context


def _run(context, **options):
    kwargs = dict(
        in_place=True,
        return_report=True,
        history_stride=2,
        force_tolerance="1e-8 kJ/(mol*nm)",
        max_iterations=8,
    )
    return minimize(context, **(kwargs | options))


def _state(context):
    state = context.getState(getPositions=True, getEnergy=True, getForces=True)
    return (
        state.getPositions(asNumpy=True).value_in_unit(mm.unit.nanometer),
        state.getForces(asNumpy=True).value_in_unit(
            mm.unit.kilojoule_per_mole / mm.unit.nanometer
        ),
        state.getPotentialEnergy().value_in_unit(mm.unit.kilojoule_per_mole),
    )


def _positions(result):
    return puw.get_value(result["history_coordinates"], to_unit="nm")


def test_sampling_preserves_optimizer_and_reports_raw_coordinates(monkeypatch):
    original = mm.LocalEnergyMinimizer.minimize
    calls = []

    def count(*args, **kwargs):
        calls.append(1)
        return original(*args, **kwargs)

    monkeypatch.setattr(mm.LocalEnergyMinimizer, "minimize", count)
    ordinary = _context()
    baseline = _run(ordinary)
    assert set(baseline) == {"molecular_system", "report"}
    assert "coordinate_history" not in baseline["report"]
    expected = _state(ordinary)
    all_context = _context()
    all_rows = _run(all_context, history_selection="all", history_max_samples=256)
    selected_context = _context()
    selected = _run(selected_context, history_selection=[2, 0], history_max_samples=2)
    assert len(calls) == 3
    for context, result in ((all_context, all_rows), (selected_context, selected)):
        assert result["molecular_system"] is None
        report = result["report"]
        assert {
            k: v for k, v in report.items() if k != "coordinate_history"
        } == baseline["report"]
        assert report["stop_reason"] == "iteration_budget"
        for actual, target in zip(_state(context), expected, strict=True):
            np.testing.assert_array_equal(actual, target)
    full = all_rows["report"]["coordinate_history"]
    assert full["particle_indices"] == [0, 1, 2]
    assert full["axis"] == "openmm_particle"
    assert full["n_callbacks"] == 8 and full["omitted_callbacks"] == 3
    assert not full["truncated_by_limit"]
    history = baseline["report"]["optimizer_history"]["rows"]
    assert full["rows"] == [
        {k: r[k] for k in ("callback", "local_iteration", "penalty_phase")}
        for r in history
    ]
    assert [r["callback"] for r in full["rows"]] == [1, 3, 5, 7, 8]
    meta = selected["report"]["coordinate_history"]
    assert meta["particle_indices"] == [2, 0]
    assert meta["rows"] == full["rows"][-2:]
    assert meta["n_samples"] == 2 and meta["omitted_scalar_rows"] == 3
    assert meta["omitted_callbacks"] == 6 and meta["truncated_by_limit"]
    xyz = _positions(all_rows)
    np.testing.assert_array_equal(_positions(selected), xyz[-2:, [2, 0]])
    np.testing.assert_array_equal(xyz[-1], expected[0])
    # Independent objective values identify the actual callback, including off-stride 8.
    np.testing.assert_allclose(
        np.sum(xyz[:, [0, 2], 0] ** 4, axis=1),
        [r["potential_energy"] for r in history],
        rtol=1e-10,
    )
    old = xyz.copy()
    all_context.setPositions(np.zeros((3, 3)) * mm.unit.nanometer)
    np.testing.assert_array_equal(_positions(all_rows), old)


def test_raw_callback_precedes_constraint_projection():
    context = _context(constrained=True)
    result = _run(
        context, max_iterations=1, history_selection="all", history_max_samples=1
    )
    report = result["report"]
    assert report["coordinate_history"]["projected_after_budget_stop"]
    raw = _positions(result)[0]
    final = _state(context)[0]
    raw_error = abs(np.linalg.norm(raw[1] - raw[0]) / 0.2 - 1)
    assert raw_error == pytest.approx(
        report["optimizer_history"]["rows"][0]["max_relative_constraint_error"]
    )
    assert raw_error > 1e-5
    assert np.linalg.norm(final[1] - final[0]) == pytest.approx(0.2)
    assert not np.array_equal(raw, final)


def test_stationary_context_yields_zero_samples():
    result = _run(
        _context(stationary=True),
        max_iterations=0,
        history_selection=[2, 1],
        history_max_samples=1,
    )
    assert result["report"]["iterations"] == 0
    summary = result["report"]["coordinate_history"]
    assert summary["rows"] == [] and summary["omitted_callbacks"] == 0
    assert not summary["truncated_by_limit"]
    assert _positions(result).shape == (0, 2, 3)


@pytest.mark.parametrize(
    "invalid",
    [
        dict(history_selection=None),
        dict(history_max_samples=None),
        dict(in_place=False),
        dict(history_stride=None),
        dict(return_report=False),
        dict(method="FIRE"),
        dict(mobile_selection="all"),
        dict(history_selection=[]),
        dict(history_selection=[0, 0]),
        dict(history_selection=[3]),
        dict(history_selection=[-1]),
        dict(history_selection=[False, 1]),
        dict(history_selection=[1.5]),
        dict(history_selection="atom_index==0"),
        dict(history_max_samples=0),
        dict(history_max_samples=True),
        dict(history_max_samples=257),
    ],
)
def test_unsupported_requests_fail_before_motion(invalid):
    context = _context()
    before = _state(context)[0]
    options = dict(history_selection=[0], history_max_samples=2)
    with pytest.raises((msm.ArgumentError, ArgumentConflictError)):
        _run(context, **(options | invalid))
    np.testing.assert_array_equal(before, _state(context)[0])


def test_native_input_never_assumes_identity_map():
    source = msm.systems["pentalanine"]["pentalanine.prmtop"]
    with pytest.raises(ArgumentConflictError):
        _run(source, history_selection=[0], history_max_samples=1)


def test_recorda_captures_policy_and_callback_ids_without_arrays(tmp_path, monkeypatch):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    result, view = _run(
        _context(), history_selection=[2, 0], history_max_samples=2, return_recorda=True
    )
    outputs = recorda.inspect_operation(
        view.journal_path, view.operation_id
    ).operations[0]["outputs"]
    assert outputs["history_selection"]["particle_indices"] == [2, 0]
    facts = outputs["minimization"]["coordinate_history"]
    assert facts["callbacks"] == [7, 8] and facts["truncated_by_limit"]
    assert facts["n_samples"] == len(_positions(result))
    assert "rows" not in facts and "history_coordinates" not in outputs


def test_samples_remain_linked_when_scalar_limit_evicts_nonphase_rows():
    from molsysmt.molecular_mechanics._openmm_minimization import (
        _HISTORY_LIMIT,
        _CoordinateSamples,
        _OptimizerHistory,
    )

    samples = _CoordinateSamples(_context(), np.array([2, 0]), 3)
    history = _OptimizerHistory(1, samples)
    count = _HISTORY_LIMIT + 7
    for callback in range(1, count + 1):
        samples.observe(np.arange(9) + callback)
        history.record(
            callback,
            1,
            1.0,
            0.0,
            {
                "system energy": 2.0,
                "restraint energy": 0.0,
                "restraint strength": float(callback // 3),
            },
        )
        assert len(samples.samples) <= 3
    scalar = history.report(count)
    meta = samples.finish(scalar, count, False)
    assert meta["scalar_history_truncated"]
    assert [row["callback"] for row in meta["rows"]] == [
        row["callback"] for row in scalar["rows"][-3:]
    ]
    np.testing.assert_array_equal(
        puw.get_value(samples.coordinates, to_unit="nm")[:, 1, 0],
        [row["callback"] for row in meta["rows"]],
    )


def test_penalty_restarts_link_to_the_same_openmm_callbacks():
    system = mm.System()
    system.addParticle(12)
    system.addParticle(12)
    system.addConstraint(0, 1, 0.2)
    opposing = mm.HarmonicBondForce()
    opposing.addBond(0, 1, 0.5, 10000.0)
    system.addForce(opposing)

    def start():
        context = mm.Context(
            system,
            mm.VerletIntegrator(0.001),
            mm.Platform.getPlatformByName("Reference"),
        )
        context.setPositions([[0.0, 0.0, 0.0], [0.2, 0.0, 0.0]] * mm.unit.nanometer)
        return context

    observed = []

    class Oracle(mm.MinimizationReporter):
        def report(self, iteration, x, grad, args):
            observed.append((iteration, np.array(x).reshape(-1, 3).copy()))
            return False

    oracle = start()
    mm.LocalEnergyMinimizer.minimize(oracle, tolerance=0.01, reporter=Oracle())
    context = start()
    result = _run(
        context,
        history_stride=100,
        history_selection="all",
        history_max_samples=256,
        max_iterations=0,
        force_tolerance="0.01 kJ/(mol*nm)",
    )
    data = result["report"]["coordinate_history"]
    assert data["n_callbacks"] == len(observed)
    assert len({row["penalty_phase"] for row in data["rows"]}) >= 2
    for row, xyz in zip(data["rows"], _positions(result), strict=True):
        iteration, expected = observed[row["callback"] - 1]
        assert row["local_iteration"] == iteration
        np.testing.assert_array_equal(xyz, expected)
    np.testing.assert_array_equal(_state(context)[0], _state(oracle)[0])
