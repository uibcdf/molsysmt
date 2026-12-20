"""Check crossed particle counts and analytic energies without an engine."""

import json
import math
import re
import sys
from hashlib import sha256

import numpy as np
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import (
    StructuralInconsistencyError,
    UnusedMechanicalParametersWarning,
)
from molsysmt.native import MolSys, Structures

q = msm.pyunitwizard.quantity
evaluate = msm.molecular_mechanics.get_non_bonded_partition_energies
energy = msm.molecular_mechanics.get_non_bonded_potential_energy
K = 1.602176634e-19**2 * 6.02214076e23 * 1e6 / (4 * np.pi * 8.8541878128e-12)
METHOD = dict(non_bonded_method="no cutoff")
NATIVE = dict(engine="MolSysMT", **METHOD)


def _kj_mol(value):
    return msm.pyunitwizard.get_value(value, to_unit="kJ/mol")


def _source():
    molsys = MolSys(n_atoms=5)
    msm.set(molsys, atom_id=["A", "B", "C", "D", "E"], formal_charge=[0] * 5)
    xyz = np.zeros((1, 5, 3))
    xyz[0, :, 0] = [1, 5, 9, 14, 17]
    molsys.structures = Structures(coordinates=q(xyz, "angstrom"))
    return molsys


def _potential(rule="lorentz-berthelot"):
    # Site 1 lies at 0.4 nm. Site 6, declared first, is halfway from 1 to B.
    return dict(
        atom_to_particle=[3, 0, 2, 5, 4],
        mass=q([1, 0, 1, 1, 1, 1, 0], "Da"),
        charge=q([0, 1, -1, 0, 0, 0, -0.25], "elementary_charge"),
        sigma=q([0.2, 0, 0, 0, 0.8, 0, 0], "nm"),
        epsilon=q([2, 0, 0, 0, 8, 0, 0], "kJ/mol"),
        combining_rule=rule,
        exceptions=dict(
            particle_pairs=[[2, 1], [5, 6]],
            charge_product=q([-0.5, 0], "elementary_charge**2"),
            sigma=q([0, 0], "nm"),
            epsilon=q([0, 0], "kJ/mol"),
        ),
        virtual_sites=[
            dict(
                kind="weighted_average",
                site_indices=[6, 1],
                parent_indices=[[1, 0], [3, 0]],
                weights=[[0.5, 0.5], [0.25, 0.75]],
            )
        ],
    )


@pytest.mark.parametrize("rule,sigma", [("lorentz-berthelot", 0.5), ("geometric", 0.4)])
def test_nonidentity_axes_and_chained_site_exceptions_without_openmm(
    rule, sigma, monkeypatch
):
    from molsysmt.molecular_mechanics import _non_bonded_sum as module

    monkeypatch.setattr(module, "_TILE", 2)
    monkeypatch.setitem(sys.modules, "openmm", None)
    source = _source()
    left, right = [[4], [1, 0]], [[3], [2]]
    options = dict(
        particle_parameters=_potential(rule), return_cell_coverage=True, **METHOD
    )
    report = evaluate(source, left, right, **options)
    assert report["status"] == "evaluated" and report["energy_unit"] == "kJ/mol"
    assert report["axis"] == "atom_index" and report["pair_axis"] == "particle_index"
    assert report["selection"] == left and report["selection_2"] == right
    assert report["particle_selection"] == [[4], [0, 3, 1, 6]]
    assert report["particle_selection_2"] == [[5], [2]]
    assert report["excluded_particle_pairs"] == [[6, 5]]
    assert report["exception_particle_pairs"] == [[1, 2]]
    assert report["n_atom_pairs"] == 6
    assert report["coverage"] == dict(
        n_pairs=10,
        n_evaluated=9,
        n_modified=1,
        n_excluded=1,
        n_unassessed=0,
        n_outside_cutoff=0,
    )
    assert report["cell_coverage"]["n_evaluated"] == [[1, 1], [3, 4]]
    assert report["cell_coverage"]["n_modified"] == [[0, 0], [0, 1]]
    assert report["cell_coverage"]["n_excluded"] == [[0, 0], [1, 0]]
    expected = K * (-0.5 / 0.5 + 0.25 / 0.45)
    np.testing.assert_allclose(
        report["energies"]["coulomb_kj_mol"],
        [[0, 0], [0, expected]],
        rtol=0,
        atol=1e-11,
    )
    assert report["totals"]["lennard_jones_kj_mol"] == 0
    reverse = evaluate(source, right, left, **options)
    assert reverse["excluded_particle_pairs"] == [[5, 6]]
    assert reverse["exception_particle_pairs"] == [[2, 1]]
    for term, matrix in report["energies"].items():
        np.testing.assert_allclose(
            reverse["energies"][term], np.asarray(matrix).T, atol=1e-11, rtol=0
        )
    lj = evaluate(source, [0, 1], [4], **options)
    x = (sigma / 1.2) ** 6
    assert lj["totals"]["lennard_jones_kj_mol"] == pytest.approx(
        16 * x * (x - 1), abs=1e-12, rel=0
    )
    assert source.molecular_mechanics.n_particles is None
    assert source.molecular_mechanics.n_parameter_sets == 0
    json.dumps(report, allow_nan=False)


def test_cancellation_across_full_size_tiles_and_partition_boundaries():
    # Alternating charges give two neutral halves and strong cancellation.
    grid = np.indices((10, 8, 8)).reshape(3, -1).T
    xyz = 0.35 * grid
    n = len(xyz)
    half = n // 2
    charges = 0.5 * (-1.0) ** grid.sum(axis=1)
    source = MolSys(n_atoms=n)
    source.structures = Structures(coordinates=q(xyz[None], "nm"))
    table = dict(
        atom_to_particle=np.arange(n),
        mass=q(np.full(n, 12.0), "Da"),
        charge=q(charges, "elementary_charge"),
        sigma=q(np.full(n, 0.3), "nm"),
        epsilon=q(np.full(n, 0.2), "kJ/mol"),
        combining_rule="lorentz-berthelot",
        exceptions={},
        virtual_sites=[],
    )
    distance = np.linalg.norm(xyz[:half, None] - xyz[None, half:], axis=2)
    sixth = (0.3 / distance) ** 6
    terms = K * np.outer(charges[:half], charges[half:]) / distance
    terms += 0.8 * sixth * (sixth - 1)
    for count in (1, 8):
        left = np.arange(half).reshape(count, -1)
        expected = [[math.fsum(terms[np.ix_(a, b)].flat) for b in left] for a in left]
        report = evaluate(
            source,
            left,
            left + half,
            particle_parameters=table,
            return_cell_coverage=True,
            **METHOD,
        )
        assert report["coverage"]["n_evaluated"] == half**2
        np.testing.assert_array_equal(
            report["cell_coverage"]["n_evaluated"],
            np.full((count, count), (half // count) ** 2),
        )
        np.testing.assert_allclose(
            report["energies"]["total_kj_mol"], expected, rtol=0, atol=1e-9
        )

    chunks = np.arange(half).reshape(8, -1)
    left = [np.concatenate([chunks[i], chunks[(i + 1) % 8]]) for i in range(8)]
    right = [row + half for row in left]
    expected = [
        [math.fsum(terms[np.ix_(row, col - half)].flat) for col in right]
        for row in left
    ]
    observed = _kj_mol(energy(source, left, right, particle_parameters=table, **NATIVE))
    np.testing.assert_allclose(observed, expected, rtol=0, atol=1e-9)


def _mapped_site(group):
    table = _potential()
    table.update(
        atom_to_particle=[0, 1, 2, 3, 4],
        mass=q([1, 1, 1, 0, 1], "Da"),
        charge=q([0, 0, 0, 1, -1], "elementary_charge"),
        sigma=q([0] * 5, "nm"),
        epsilon=q([0] * 5, "kJ/mol"),
        exceptions={},
        virtual_sites=[dict(site_indices=[3], **group)],
    )
    return table


def _local():
    return dict(
        kind="local_coordinates",
        parent_indices=[[0, 1, 2]],
        origin_weights=[[1, 0, 0]],
        x_weights=[[-1, 1, 0]],
        y_weights=[[-1, 0, 1]],
        local_position=q([[0.2, 0.3, -0.4]], "nm"),
    )


@pytest.mark.parametrize(
    "group,expected",
    [
        (_local(), [0.3, 0.5, -0.1]),
        (
            dict(
                kind="out_of_plane",
                parent_indices=[[0, 1, 2]],
                weights=[[0.25, -0.5]],
                cross_weight=q([2.0], "1/nm"),
            ),
            [0.2, -0.1, 0.78],
        ),
        (
            dict(
                kind="cartesian_symmetry",
                parent_indices=[[0]],
                matrix=[[[0, -1, 0], [1, 0, 0], [0, 0, 1]]],
                translation=q([[1, 2, 3]], "angstrom"),
            ),
            [-0.1, 0.3, 0.6],
        ),
        (
            dict(
                kind="weighted_average",
                parent_indices=[[0, 1, 2]],
                weights=[[0.5, 0.25, 0.25]],
            ),
            [0.2, 0.35, 0.3],
        ),
    ],
)
def test_recompute_mapped_sites_on_a_private_pose(group, expected):
    source = _source()
    xyz = np.array(
        [
            [
                [0.1, 0.2, 0.3],
                [0.5, 0.2, 0.3],
                [0.1, 0.8, 0.3],
                [7.0, 8.0, 9.0],
                [2.0, 1.0, 0.0],
            ]
        ]
    )
    source.structures = Structures(coordinates=q(xyz.copy(), "nm"))
    r = evaluate(source, [3], [4], particle_parameters=_mapped_site(group), **METHOD)
    assert r["particle_selection"] == [[3]]
    distance = np.linalg.norm(expected - xyz[0, 4])
    assert r["totals"]["total_kj_mol"] == pytest.approx(-K / distance, rel=0, abs=1e-11)
    np.testing.assert_array_equal(
        msm.pyunitwizard.get_value(source.structures.coordinates, to_unit="nm"), xyz
    )
    assert r["coordinates_nm_sha256"] != r["atom_coordinates_nm_sha256"]


def test_collinear_local_arms_cannot_define_a_transverse_direction():
    source = _source()
    # A cross product after normalizing just one of these arms leaves a residual.
    xyz = [[[0, 0, 0], [1, 3, 5], [3, 9, 15], [0, 0, 0], [2, 1, 0]]]
    source.structures = Structures(coordinates=q(np.array(xyz, dtype=float), "nm"))
    report = evaluate(
        source, [3], [4], particle_parameters=_mapped_site(_local()), **METHOD
    )
    assert report["status"] == "unevaluated"
    assert report["reason"] == "undefined_virtual_site_direction"
    assert report["totals"] is None


def test_axial_local_site_does_not_need_a_transverse_direction():
    group = dict(
        kind="local_coordinates",
        parent_indices=[[0, 1]],
        origin_weights=[[1, 0]],
        x_weights=[[-1, 1]],
        y_weights=[[0, 0]],
        local_position=q([[0.2, 0, 0]], "nm"),
    )
    report = evaluate(
        _source(), [3], [4], particle_parameters=_mapped_site(group), **METHOD
    )
    assert report["totals"]["total_kj_mol"] == pytest.approx(-K / 1.4, rel=0, abs=1e-11)


@pytest.mark.parametrize(
    "reason",
    [
        "undefined_virtual_site_direction",
        "fractional_symmetry_requires_box",
        "missing_pair_parameters",
        "singular_or_nonfinite_interaction",
    ],
)
def test_no_partial_energies_for_unknown_or_singular_inputs(reason):
    source = _source()
    table = _mapped_site(_local())
    if reason == "fractional_symmetry_requires_box":
        table = _mapped_site(
            dict(
                kind="fractional_symmetry",
                parent_indices=[[0]],
                matrix=[np.eye(3)],
                translation=[[0, 0, 0]],
            )
        )
    if reason == "missing_pair_parameters":
        del table["exceptions"], table["combining_rule"]
    if reason == "singular_or_nonfinite_interaction":
        table["virtual_sites"] = []
        xyz = source.structures.coordinates.copy()
        xyz[0, 3] = xyz[0, 4]
        source.structures = Structures(coordinates=xyz)
    result = evaluate(
        source,
        [[0], [3]],
        [4],
        particle_parameters=table,
        return_cell_coverage=True,
        **METHOD,
    )
    assert result["status"] == "unevaluated" and result["reason"] == reason
    assert result["energies"] is result["totals"] is result["cell_coverage"] is None
    assert result["coverage"]["n_unassessed"] == 2
    json.dumps(result, allow_nan=False)


def _save(source, state=0):
    msm.set(source, particle_parameters=_potential())
    index = source.save_mechanical_parameters(chemical_state=state)
    msm.set(source, particle_parameters=None)
    return index


def test_native_source_must_be_explicit_and_geometry_complete():
    source = _source()
    index = _save(source)
    for options in (
        {},
        METHOD,
        dict(parameter_set_index=index),
        dict(parameter_set_index=True, **METHOD),
        dict(particle_parameters=False, **METHOD),
        dict(parameter_set_index=index, non_bonded_method="PME"),
        dict(parameter_set_index=index, particle_parameters=_potential(), **METHOD),
    ):
        with pytest.raises(msm.ArgumentError):
            evaluate(source, [0, 1], [2], **options)
    table = _potential()
    with pytest.raises(msm.ArgumentError):
        evaluate({}, [0], [1], particle_parameters=table, **METHOD)
    for left, right in (([0, 1], [5]), ([5], [2]), ([0, 0, 1], [2])):
        with pytest.raises(msm.ArgumentError):
            evaluate(source, left, right, particle_parameters=table, **METHOD)
    with pytest.raises(msm.ArgumentConflictError):
        evaluate(source, [0], [1], parameter_set_index=index, **METHOD)
    with pytest.raises(msm.ArgumentConflictError):
        evaluate(source, [0, 1], [0], parameter_set_index=index, **METHOD)
    del table["virtual_sites"]
    for invalid in (table, dict(table, virtual_sites=[])):
        with pytest.raises(StructuralInconsistencyError, match="virtual_sites"):
            evaluate(source, [0, 1], [2], particle_parameters=invalid, **METHOD)
    source.structures = Structures(coordinates=q(np.zeros((2, 5, 3)), "nm"))
    with pytest.raises(msm.ArgumentError, match="single structure"):
        evaluate(source, [0, 1], [2], parameter_set_index=index, **METHOD)


def test_saved_state_and_stale_bindings():
    source = _source()
    state = source.chemical_states.append_state()
    msm.set(source, chemical_state=state, formal_charge=[1, 0, 0, 0, 0])
    index = _save(source, state)
    options = dict(parameter_set_index=index, **METHOD)
    msm.set(source, structure_chemical_state_index=[0])
    with pytest.raises(StructuralInconsistencyError, match="different chemical states"):
        evaluate(source, [0, 1], [2], **options)
    msm.set(source, structure_chemical_state_index=[state])
    result = evaluate(source, [0, 1], [2], **options)
    assert result["particle_model"]["chemical_state_index"] == state
    msm.set(source, chemical_state=state, formal_charge=[0] * 5)
    with pytest.raises(StructuralInconsistencyError, match="Cannot use saved"):
        evaluate(source, [0, 1], [2], **options)


@pytest.mark.parametrize("capture", [True, False])
def test_reopen_saved_model_and_partition_journals(tmp_path, capture):
    recorda = pytest.importorskip("recorda")
    source = _source()
    index = _save(source)
    path = tmp_path / "saved.h5msm"
    msm.convert(source, to_form=path)
    molsys = msm.h5msm.read(path)
    msm.set(molsys, partial_charge=[0.0] * 5)
    log = tmp_path / "energy.jsonl"
    policy = recorda.CapturePolicy(profiles=["molecular_mechanics"], outputs=capture)
    options = dict(parameter_set_index=index, return_recorda=True, **METHOD)
    with recorda.session("native", path=log, capture_policy=policy):
        with pytest.warns(UnusedMechanicalParametersWarning, match="partial_charge"):
            report, view = evaluate(molsys, [0, 1], [2], **options)
        with pytest.raises(msm.ArgumentConflictError) as exc:
            evaluate(molsys, [2], [[4], [0]], **options)
    assert report["particle_model"]["binding_status"] == "matched"
    assert report["particle_model"]["unused_working_parameters"] == ["partial_charge"]
    assert "cell_coverage" not in report
    oid = re.search(r"operation_id=([0-9a-f-]+)", str(exc.value.__notes__))[1]
    (failed,) = recorda.inspect_operation(log, oid).operations
    (success,) = recorda.inspect_operation(log, view.operation_id).operations
    out = success["outputs"]
    if not capture:
        assert out == failed["outputs"] == {}
        return
    assert out["particle_model"] == report["particle_model"]
    assert (
        out["energy_pose"]["coordinates_nm_sha256"]
        == report["atom_coordinates_nm_sha256"]
    )
    assert out["particle_partitions"]["rows"]["atom_indices"] == [[0, 1]]
    result = out["partition_energies"]
    assert result["particle_rows"]["particle_indices"] == [[3, 0, 1, 6]]
    assert result["particle_columns"]["particle_indices"] == [[2]]
    assert (
        not {
            "excluded_particle_pairs",
            "exception_particle_pairs",
            "energies",
            "particle_selection",
        }
        & result.keys()
    )
    assert (
        result["report_sha256"]
        == sha256(
            json.dumps(report, sort_keys=True, allow_nan=False).encode()
        ).hexdigest()
    )
    assert result["totals"] == report["totals"]
    rejection = failed["outputs"]["rejection"]
    assert rejection["partition_index"] == 1 and rejection["argument"] == "selection_2"
    assert rejection["reason"] == "partial_virtual_site"


def test_native_energy_with_overlapping_repeated_and_empty_rows(monkeypatch):
    monkeypatch.setitem(sys.modules, "openmm", None)
    source = _source()
    opts = dict(particle_parameters=_potential(), **NATIVE)
    crossed = K * (-0.5 / 0.5 + 0.25 / 0.45)
    values = energy(source, [[1, 0, 1], [4, 1, 0], [], [1, 0]], [[3], [2], []], **opts)
    np.testing.assert_allclose(
        _kj_mol(values),
        [[0, crossed, 0], [0, crossed, 0], [0, 0, 0], [0, crossed, 0]],
        rtol=0,
        atol=1e-11,
    )
    assert np.ndim(_kj_mol(energy(source, [], [2], **opts))) == 0
    assert _kj_mol(energy(source, [], [2], **opts)) == 0.0
    np.testing.assert_array_equal(
        _kj_mol(energy(source, [[], []], [2], **opts)), [[0], [0]]
    )
    with pytest.raises(msm.ArgumentConflictError, match="some parents"):
        energy(source, [[0], [0, 1]], [2], **opts)
    with pytest.raises(msm.ArgumentConflictError, match="disjoint"):
        energy(source, [[0, 1], [4]], [1, 2], **opts)


def test_native_internal_energy_counts_upper_triangle_and_effective_exceptions(
    monkeypatch,
):
    from molsysmt.molecular_mechanics import _non_bonded_sum

    monkeypatch.setattr(_non_bonded_sum, "_TILE", 2)
    monkeypatch.setitem(sys.modules, "openmm", None)
    opts = dict(particle_parameters=_potential(), **NATIVE)
    result = energy(_source(), [2, 1, 0, 1], **opts)
    expected = K * (-0.25 / 0.05 - 0.5 / 0.5 + 0.25 / 0.45)
    assert np.ndim(_kj_mol(result)) == 0
    assert _kj_mol(result) == pytest.approx(expected, abs=1e-10, rel=0)
    assert _kj_mol(energy(_source(), [], **opts)) == 0.0
    assert _kj_mol(energy(_source(), [4], **opts)) == 0.0


def test_native_energy_empty_and_repeated_columns_match_openmm_reference():
    pytest.importorskip("openmm")
    source = _source()
    table = dict(
        _potential(),
        harmonic_bonds={},
        harmonic_angles={},
        periodic_torsions={},
        distance_constraints={},
    )
    opts = dict(particle_parameters=table, **METHOD)
    for rows, columns in (
        ([2, 1, 0], None),
        ([[1, 0], [4], []], [[2, 3], [2], [], [2, 3]]),
        ([[1, 0], [], [1, 0], [4]], [2]),
    ):
        native = energy(source, rows, columns, engine="MolSysMT", **opts)
        reference = energy(
            source, rows, columns, engine="OpenMM", platform="Reference", **opts
        )
        np.testing.assert_allclose(
            _kj_mol(native), _kj_mol(reference), rtol=0, atol=1e-10
        )


def test_native_energy_rejects_singular_modified_pair_and_skips_excluded_pair():
    source = _source()
    opts = dict(particle_parameters=_potential(), **NATIVE)
    xyz = np.zeros((1, 5, 3))
    xyz[0, :, 0] = [0.1, 0.5, 0.4, 0.45, 1.7]
    source.structures = Structures(coordinates=q(xyz, "nm"))
    assert _kj_mol(energy(source, [0, 1], [3], **opts)) == 0.0
    with pytest.raises(StructuralInconsistencyError, match="singular") as failed:
        energy(source, [0, 1], [2], **opts)
    assert (
        failed.value.extra["particle_selection"]["reason"]
        == "singular_or_nonfinite_interaction"
    )


def test_native_energy_requires_explicit_recipe_without_engine_fallback():
    source = _source()
    with pytest.raises(msm.ArgumentError, match="explicit particle table"):
        energy(source, [0, 1], [2], engine="MolSysMT")
    with pytest.raises(msm.ArgumentChoiceError, match="platform"):
        energy(
            source,
            [0, 1],
            [2],
            particle_parameters=_potential(),
            platform="Reference",
            **NATIVE,
        )
    incomplete = _potential()
    del incomplete["exceptions"], incomplete["combining_rule"]
    with pytest.raises(StructuralInconsistencyError, match="combining rule"):
        energy(source, [0, 1], [2], particle_parameters=incomplete, **NATIVE)


@pytest.mark.parametrize("capture", [True, False])
def test_native_energy_saved_state_and_recorda(tmp_path, monkeypatch, capture):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setitem(sys.modules, "openmm", None)
    source = _source()
    state = source.chemical_states.append_state()
    msm.set(source, chemical_state=state, formal_charge=[1, 0, 0, 0, 0])
    index = _save(source, state)
    path = tmp_path / "saved.h5msm"
    msm.convert(source, to_form=path)
    molsys = msm.h5msm.read(path)
    options = dict(parameter_set_index=index, **NATIVE)
    msm.set(molsys, structure_chemical_state_index=[0])
    with pytest.raises(StructuralInconsistencyError, match="different chemical states"):
        energy(molsys, [0, 1], [2], **options)
    msm.set(molsys, structure_chemical_state_index=[state])
    log = tmp_path / "native_energy.jsonl"
    policy = recorda.CapturePolicy(profiles=["molecular_mechanics"], outputs=capture)
    with recorda.session("native", path=log, capture_policy=policy):
        result, view = energy(
            molsys, [[0, 1], [], [0, 1]], [2], return_recorda=True, **options
        )
    expected = evaluate(molsys, [0, 1], [2], parameter_set_index=index, **METHOD)
    value = expected["totals"]["total_kj_mol"]
    np.testing.assert_array_equal(_kj_mol(result), [[value], [0], [value]])
    (operation,) = recorda.inspect_operation(log, view.operation_id).operations
    outputs = operation["outputs"]
    if not capture:
        assert outputs == {}
        return
    assert "non_bonded_model" not in outputs
    measurement = outputs["non_bonded_energy"]
    assert measurement["evaluator"] == "MolSysMT" and measurement["platform"] == "CPU"
    assert measurement["model_source"] == "saved_parameter_set"
    assert measurement["rows"]["particle_indices"] == [[3, 0, 1, 6], [], [3, 0, 1, 6]]
    assert outputs["particle_partitions"]["rows"]["atom_indices"] == [
        [0, 1],
        [],
        [0, 1],
    ]
    assert outputs["particle_model"]["chemical_state_index"] == state
    assert outputs["particle_model"]["binding_status"] == "matched"
    assert (
        outputs["non_bonded_geometry"]["coordinates_nm_sha256"]
        == expected["coordinates_nm_sha256"]
    )


def test_grouped_energy_keeps_sites_exceptions_and_original_axes(tmp_path, monkeypatch):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setitem(sys.modules, "openmm", None)
    source = _source()
    table = _potential()
    table["sigma"] = q([0.2, 0, 0.2, 0, 0.8, 0, 0], "nm")
    table["epsilon"] = q([2, 0, 2, 0, 8, 0, 0], "kJ/mol")
    # The moved atom coincides with site 6. Its exception makes that pair zero.
    xyz = np.zeros((1, 5, 3))
    xyz[0, :, 0] = [0.1, 0.5, 0.9, 0.45, 1.7]
    source.structures = Structures(coordinates=q(xyz, "nm"))
    opts = dict(particle_parameters=table, **NATIVE)
    left = [[1, 0], [4, 1, 0], [], [1, 0], [0, 1, 4], [4], [0, 1]]
    right = [[3, 2], [2], [], [3], [2, 3]]
    journal = tmp_path / "membership.jsonl"
    with recorda.session("native", path=journal):
        values, view = energy(source, left, right, return_recorda=True, **opts)
        reverse, reverse_view = energy(source, right, left, return_recorda=True, **opts)
    bc = K * (-0.5 / 0.5 + 0.25 / 0.45) + 8 * (0.5**12 - 0.5**6)
    ec = 16 * ((0.5 / 0.8) ** 12 - (0.5 / 0.8) ** 6)
    expected = np.outer([bc, bc + ec, 0, bc, bc + ec, ec, bc], [1, 1, 0, 0, 1])
    np.testing.assert_allclose(_kj_mol(values), expected, rtol=0, atol=1e-10)
    np.testing.assert_allclose(_kj_mol(reverse), expected.T, rtol=0, atol=1e-10)
    (reverse_operation,) = recorda.inspect_operation(
        journal, reverse_view.operation_id
    ).operations
    assert (
        reverse_operation["outputs"]["non_bonded_sum"]["strategy"]
        == "membership_groups"
    )
    (operation,) = recorda.inspect_operation(journal, view.operation_id).operations
    outputs = operation["outputs"]
    assert outputs["non_bonded_sum"]["strategy"] == "membership_groups"
    assert outputs["particle_partitions"]["rows"]["atom_indices"] == left
    assert outputs["particle_partitions"]["columns"]["atom_indices"] == right
    assert outputs["non_bonded_energy"]["rows"]["particle_indices"] == [
        [0, 3, 1, 6],
        [4, 0, 3, 1, 6],
        [],
        [0, 3, 1, 6],
        [3, 0, 4, 1, 6],
        [4],
        [3, 0, 1, 6],
    ]

    # A coincident modified pair remains singular after retrying by cell.
    xyz[0, 2, 0] = 0.4
    source.structures = Structures(coordinates=q(xyz, "nm"))
    with pytest.raises(StructuralInconsistencyError, match="singular"):
        energy(source, left, right, **opts)


def test_group_matrix_guard_preserves_energy_through_separate_sums(
    tmp_path, monkeypatch
):
    from molsysmt.molecular_mechanics import _native_non_bonded_energy

    recorda = pytest.importorskip("recorda")
    n = 28
    source = MolSys(n_atoms=n)
    x = 0.35 * np.arange(n)
    xyz = np.zeros((1, n, 3))
    xyz[0, :, 0] = x
    source.structures = Structures(coordinates=q(xyz, "nm"))
    charge = np.tile([0.75, -0.25], n // 2)
    table = dict(
        atom_to_particle=np.arange(n),
        mass=q(np.full(n, 12.0), "Da"),
        charge=q(charge, "elementary_charge"),
        sigma=q(np.zeros(n), "nm"),
        epsilon=q(np.zeros(n), "kJ/mol"),
        combining_rule="lorentz-berthelot",
        exceptions={},
        virtual_sites=[],
    )
    # Seven nonempty membership signatures on each axis and three result rows.
    left = [[i for i in range(14) if (i // 2 + 1) & (1 << b)] for b in range(3)]
    right = [[i + 14 for i in row] for row in left]
    expected = [
        [
            math.fsum(
                K * charge[i] * charge[j] / abs(x[j] - x[i]) for i in row for j in col
            )
            for col in right
        ]
        for row in left
    ]
    opts = dict(particle_parameters=table, return_recorda=True, **NATIVE)
    journal = tmp_path / "group-limit.jsonl"
    with recorda.session("native", path=journal):
        fast, fast_view = energy(source, left, right, **opts)
        monkeypatch.setattr(_native_non_bonded_energy, "_GROUP_MATRIX_CELLS", 9)
        separate, separate_view = energy(source, left, right, **opts)
    for values, view, strategy in (
        (fast, fast_view, "membership_groups"),
        (separate, separate_view, "separate_set_pairs"),
    ):
        np.testing.assert_allclose(_kj_mol(values), expected, rtol=0, atol=1e-11)
        (operation,) = recorda.inspect_operation(journal, view.operation_id).operations
        assert operation["outputs"]["non_bonded_sum"]["strategy"] == strategy
