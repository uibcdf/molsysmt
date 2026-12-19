"""Check prepared-axis partition sums against Reference and analytical terms."""

import json

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw

mm = pytest.importorskip("openmm")
energy = msm.molecular_mechanics.get_non_bonded_partition_energies
build = msm.third_party.openmm.build_parameterized_system


@pytest.fixture
def model():
    molsys = msm.build.build_peptide("AceAlaNme")
    order = [
        *msm.select(molsys, 'atom_type!="H"'),
        *msm.select(molsys, 'atom_type=="H"'),
    ]
    return build(msm.permute_atoms(molsys, order), {}, constraints=None)


def _force(model):
    return next(
        f for f in model["system"].getForces() if isinstance(f, mm.NonbondedForce)
    )


def _reference(model, a, b):
    ctx = mm.Context(
        model["system"],
        mm.VerletIntegrator(0.001),
        mm.Platform.getPlatformByName("Reference"),
    )
    ctx.setPositions(
        puw.get_value(model["coordinates"], to_unit="nm")[0] * mm.unit.nanometer
    )
    forward = model["report"]["atom_map"]["source_to_output_atom_indices"]
    result = msm.molecular_mechanics.get_non_bonded_potential_energy(
        ctx, forward[a], forward[b]
    )
    return float(puw.get_value(result, to_unit="kJ/mol"))


@pytest.mark.parametrize("method", ["no_cutoff", "cutoff_nonperiodic"])
def test_crossed_total_and_both_axes_match_reference(
    model, method, tmp_path, monkeypatch
):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    force = _force(model)
    if method == "cutoff_nonperiodic":
        force.setNonbondedMethod(force.CutoffNonPeriodic)
        force.setCutoffDistance(0.52)
        force.setUseSwitchingFunction(True)
        force.setSwitchingDistance(0.34)
        force.setReactionFieldDielectric(1.0)
    before = mm.XmlSerializer.serialize(model["system"])
    coords = puw.get_value(model["coordinates"], to_unit="nm").copy()
    forward = model["report"]["atom_map"]["source_to_output_atom_indices"]
    assert not np.array_equal(forward, np.arange(len(forward)))
    a = [[11, 1], [3, 2, 7]]
    b = [[10, 0, 4], [13], [5, 6, 8]]
    result, view = energy(model, a, b, return_recorda=True)
    assert result["status"] == "evaluated" and result["shape"] == [2, 3]
    assert result["selection"] == a and result["selection_2"] == b
    assert result["recipe"]["non_bonded_method"] == method
    assert result["excluded_pairs"] and result["exception_pairs"]
    assert all(
        i in np.concatenate(a) and j in np.concatenate(b)
        for i, j in result["excluded_pairs"] + result["exception_pairs"]
    )
    assert recorda.inspect_operation(view.journal_path, view.operation_id) == view
    assert [op["name"] for op in view.operations] == [
        "molsysmt.molecular_mechanics.get_non_bonded_partition_energies"
    ]
    assert (
        view.operations[0]["outputs"]["partition_energies"]["totals"]
        == result["totals"]
    )
    reverse = energy(model, b, a)
    flat = energy(model, np.concatenate(a), np.concatenate(b))
    for term, matrix in result["energies"].items():
        np.testing.assert_allclose(
            matrix, np.asarray(reverse["energies"][term]).T, atol=1e-9
        )
        assert np.sum(matrix) == pytest.approx(flat["totals"][term], abs=1e-9)
    for i, row in enumerate(a):
        for j, column in enumerate(b):
            assert result["energies"]["total_kj_mol"][i][j] == pytest.approx(
                _reference(model, row, column), abs=1e-6
            )
    assert result["totals"]["total_kj_mol"] == pytest.approx(
        _reference(model, np.concatenate(a), np.concatenate(b)), abs=1e-6
    )
    assert mm.XmlSerializer.serialize(model["system"]) == before
    np.testing.assert_array_equal(
        coords, puw.get_value(model["coordinates"], to_unit="nm")
    )
    json.dumps(result, allow_nan=False)


def _four_atoms(model):
    system = model["system"]
    system.removeForce(
        next(
            i
            for i, f in enumerate(system.getForces())
            if isinstance(f, mm.NonbondedForce)
        )
    )
    force = mm.NonbondedForce()
    force.setNonbondedMethod(force.CutoffNonPeriodic)
    force.setCutoffDistance(1.0)
    force.setReactionFieldDielectric(78.3)
    force.setUseSwitchingFunction(True)
    force.setSwitchingDistance(0.6)
    order = model["report"]["atom_map"]["source_to_output_atom_indices"]
    for _ in range(len(order)):
        force.addParticle(1, 0.4, 2)
    force.addException(int(order[0]), int(order[2]), 0, 0.1, 0)
    force.addException(int(order[1]), int(order[3]), -0.5, 0.5, 1)
    system.addForce(force)
    xyz = puw.get_value(model["coordinates"], to_unit="nm").copy()
    xyz[0, order[:4]] = [[0, 0, 0], [0, 2, 0], [0, 3, 0], [0.8, 0, 0]]
    model["coordinates"] = puw.quantity(10 * xyz, "angstroms")
    return order


def test_one_exception_read_per_entry_with_crossed_terms(model, monkeypatch):
    force = _force(model)
    left, right = [[11, 1], [3, 2, 7]], [[10, 0, 4], [13], [5, 6, 8]]
    reference = _reference(model, np.concatenate(left), np.concatenate(right))
    reads = []
    read = mm.NonbondedForce.getExceptionParameters

    def observe(self, index):
        reads.append(index)
        return read(self, index)

    monkeypatch.setattr(mm.NonbondedForce, "getExceptionParameters", observe)
    result = energy(model, left, right)
    assert sorted(reads) == list(range(force.getNumExceptions()))
    assert result["coverage"]["n_excluded"] > 0
    assert result["coverage"]["n_modified"] > 0
    assert result["totals"]["total_kj_mol"] == pytest.approx(reference, abs=1e-6)


@pytest.mark.parametrize(
    "reason",
    ["unsupported_non_bonded_method", "direct_space_disabled", "virtual_sites"],
)
def test_readable_parameters_do_not_imply_a_supported_energy(model, reason):
    order = _four_atoms(model)
    force = _force(model)
    if reason == "unsupported_non_bonded_method":
        force.setNonbondedMethod(force.PME)
    elif reason == "direct_space_disabled":
        force.setIncludeDirectSpace(False)
    else:
        site = int(order[4])
        model["system"].setParticleMass(site, 0)
        model["system"].setVirtualSite(
            site, mm.TwoParticleAverageSite(int(order[0]), int(order[1]), 0.5, 0.5)
        )
    pairs = msm.molecular_mechanics.get_non_bonded_pair_parameters(model, [[1, 3]])
    assert pairs["status"] == "evaluated"
    assert pairs["pairs"][0]["charge_product_e2"] == -0.5
    result = energy(model, [1], [3], return_cell_coverage=True)
    assert result["system_sha256"] == pairs["system_sha256"]
    assert result["atom_map_sha256"] == pairs["atom_map_sha256"]
    assert result["status"] == "unevaluated" and result["reason"] == reason
    assert result["cell_coverage"] is result["energies"] is result["totals"] is None
    assert result["coverage"]["n_unassessed"] == 1


def test_invalid_exception_outside_partitions_still_rejects_model(model):
    from molsysmt._private.smonitor import StructuralInconsistencyError

    order = _four_atoms(model)
    force = _force(model)
    # The requested pair (1, 3) is valid. The unrelated (0, 2) has negative sigma.
    force.setExceptionParameters(0, int(order[0]), int(order[2]), 0, -0.1, 0)
    with pytest.raises(StructuralInconsistencyError, match="Invalid nonbonded"):
        energy(model, [1], [3])
    with pytest.raises(StructuralInconsistencyError, match="Invalid nonbonded"):
        msm.molecular_mechanics.get_non_bonded_pair_parameters(model, [[1, 3]])


def test_cutoff_switch_and_modified_exception_beyond_cutoff(model):
    _four_atoms(model)
    result = energy(model, [[0], [1]], [[2], [3]])
    # (0,3) is 8 angstroms away, at the midpoint of the LJ switch.
    k = 138.93545764438198
    assert result["energies"]["coulomb_kj_mol"][0][1] == pytest.approx(
        k * (1 / 0.8 + 0.8**2 * 77.3 / 157.6 - 3 * 78.3 / 157.6)
    )
    assert result["energies"]["lennard_jones_kj_mol"][0][1] == pytest.approx(
        4 * (0.5**12 - 0.5**6)
    )
    assert result["energies"]["coulomb_kj_mol"][1][1] == pytest.approx(
        -0.5 * k / np.hypot(0.8, 2)
    )
    assert result["coverage"] == dict(
        n_pairs=4,
        n_excluded=1,
        n_modified=1,
        n_outside_cutoff=1,
        n_evaluated=2,
        n_unassessed=0,
    )
    assert result["totals"]["total_kj_mol"] == pytest.approx(
        _reference(model, [0, 1], [2, 3]), abs=1e-6
    )
    zero = energy(model, [1], [2])
    assert zero["status"] == "evaluated" and zero["totals"]["total_kj_mol"] == 0
    assert zero["coverage"]["n_outside_cutoff"] == 1


@pytest.mark.parametrize(
    "selection", [[[1], [1]], [], [[]], [0, 0], [False], [1.2], [-1], [9999], [[0], 1]]
)
def test_invalid_axes(model, selection):
    with pytest.raises(msm.ArgumentError):
        energy(model, selection, [3])


def test_shared_atom_is_rejected(model):
    with pytest.raises(msm.ArgumentConflictError):
        energy(model, [[0], [1]], [1])


@pytest.mark.parametrize(
    "reason",
    [
        "unsupported_non_bonded_method",
        "incomplete_atom_map",
        "parameter_offsets",
        "unsupported_force",
        "singular_or_nonfinite_interaction",
    ],
)
def test_no_partial_sums_for_unsupported_or_singular_input(model, reason):
    order = _four_atoms(model)
    force = _force(model)
    if reason == "unsupported_non_bonded_method":
        force.setNonbondedMethod(force.PME)
    elif reason == "incomplete_atom_map":
        order[0] = -1
    elif reason == "parameter_offsets":
        force.addGlobalParameter("scale", 1)
        force.addParticleParameterOffset("scale", 0, 0.1, 0, 0)
    elif reason == "unsupported_force":
        model["system"].addForce(mm.CustomGBForce())
    else:
        xyz = puw.get_value(model["coordinates"], to_unit="nm")
        xyz[0, order[3]] = xyz[0, order[0]]
        model["coordinates"] = puw.quantity(xyz, "nm")
    report = energy(model, [0], [3])
    assert report["reason"] == reason and report["status"] == "unevaluated"
    assert report["energies"] is report["totals"] is None
    assert report["coverage"]["n_unassessed"] == 1
    detailed = energy(model, [0], [3], return_cell_coverage=True)
    assert detailed.pop("cell_coverage") is None
    assert detailed == report


@pytest.mark.parametrize("bad", [None, np.zeros((1, 22, 3)), "ps", "nan"])
def test_reject_unusable_coordinates(model, bad):
    if isinstance(bad, str):
        xyz = puw.get_value(model["coordinates"], to_unit="nm")
        bad = (
            puw.quantity(xyz, "ps") if bad == "ps" else puw.quantity(xyz * np.nan, "nm")
        )
    model["coordinates"] = bad
    with pytest.raises(msm.ArgumentError):
        energy(model, [0], [3])


def test_zero_cells_and_bounded_recorda_receipt(model, tmp_path, monkeypatch):
    from hashlib import sha256

    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    order = _four_atoms(model)
    _force(model).setParticleParameters(int(order[3]), 0, 0.4, 0)
    axes = ([[0], [1]], [[2], [3]])
    default = energy(model, *axes)
    assert "cell_coverage" not in default
    report, view = energy(model, *axes, return_cell_coverage=True, return_recorda=True)
    assert report["energies"]["total_kj_mol"][0] == [0, 0]
    assert report["energies"]["total_kj_mol"][1][0] == 0
    assert report["cell_coverage"] == {
        "n_evaluated": [[0, 1], [0, 1]],
        "n_modified": [[0, 0], [0, 1]],
        "n_outside_cutoff": [[0, 0], [1, 0]],
        "n_excluded": [[1, 0], [0, 0]],
    }
    assert {k: v for k, v in report.items() if k != "cell_coverage"} == default
    reopened = recorda.inspect_operation(view.journal_path, view.operation_id)
    receipt = reopened.operations[0]["outputs"]["partition_energies"]
    assert receipt["cell_coverage_requested"] is True
    assert "cell_coverage" not in receipt
    assert (
        receipt["report_sha256"]
        == sha256(
            json.dumps(report, sort_keys=True, allow_nan=False).encode()
        ).hexdigest()
    )


@pytest.mark.parametrize("cutoff", [False, True])
def test_cell_counts_close_on_nonidentity_axes_across_tiles(model, cutoff, monkeypatch):
    import importlib

    module = importlib.import_module(
        "molsysmt.molecular_mechanics.get_non_bonded_partition_energies"
    )
    _four_atoms(model)
    if not cutoff:
        _force(model).setNonbondedMethod(mm.NonbondedForce.NoCutoff)
        _force(model).setUseSwitchingFunction(False)
    a, b = [[1, 6, 0], [5]], [[4], [3, 2, 7]]
    original = energy(model, a, b)
    expected = [[energy(model, x, y)["coverage"] for y in b] for x in a]
    monkeypatch.setattr(module, "_TILE", 2)
    report = energy(model, a, b, return_cell_coverage=True)
    reverse = energy(model, b, a, return_cell_coverage=True)
    assert report["status"] == "evaluated"
    assert report["coverage"] == original["coverage"]
    counts = report["cell_coverage"]
    for key, array in counts.items():
        assert np.asarray(array).dtype.kind == "i"
        assert np.sum(array) == report["coverage"][key]
        assert array == np.asarray(reverse["cell_coverage"][key]).T.tolist()
        assert array == [[cell[key] for cell in row] for row in expected]
    for i, row in enumerate(a):
        for j, col in enumerate(b):
            assert sum(
                counts[k][i][j]
                for k in ("n_evaluated", "n_excluded", "n_outside_cutoff")
            ) == len(row) * len(col)
            assert counts["n_modified"][i][j] <= counts["n_evaluated"][i][j]
    if not cutoff:
        assert np.sum(counts["n_outside_cutoff"]) == 0


def test_cell_counts_are_opt_in_and_strict(model):
    with pytest.raises(msm.ArgumentError):
        energy(model, [0], [1], return_cell_coverage=1)
    assert energy(model, [0], [1], return_cell_coverage=False) == energy(
        model, [0], [1]
    )


def test_native_peptide_matches_prepared_report_for_each_partition():
    source = msm.build.build_peptide("AceAlaNme")
    order = [
        *msm.select(source, 'atom_type!="H"'),
        *msm.select(source, 'atom_type=="H"'),
    ]
    source = msm.permute_atoms(source, order)
    model = build(source, {}, constraints=None, remove_cm_motion=False)
    table = msm.third_party.openmm.get_particle_parameters(source, model)
    left, right = [[11, 1], [3, 2, 7]], [[10, 0, 4], [13], [5, 6, 8]]
    prepared = energy(model, left, right, return_cell_coverage=True)
    native = energy(
        source,
        left,
        right,
        particle_parameters=table,
        non_bonded_method="no cutoff",
        return_cell_coverage=True,
    )
    assert native["coverage"] == prepared["coverage"]
    assert native["cell_coverage"] == prepared["cell_coverage"]
    assert native["n_atom_pairs"] == native["coverage"]["n_pairs"] == 35
    for name in ("excluded", "exception"):
        forward = table["atom_to_particle"]
        expected = sorted(
            [[int(forward[i]), int(forward[j])] for i, j in prepared[name + "_pairs"]]
        )
        assert native[name + "_particle_pairs"] == expected
        assert expected
    for key, matrix in prepared["energies"].items():
        np.testing.assert_allclose(native["energies"][key], matrix, atol=1e-10, rtol=0)
    with pytest.raises(msm.ArgumentError):
        energy(
            model, left, right, particle_parameters=table, non_bonded_method="no cutoff"
        )
