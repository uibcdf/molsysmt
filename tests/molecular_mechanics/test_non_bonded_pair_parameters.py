"""Compare public source-axis pairs to OpenMM's own particle parameters."""

import json

import numpy as np
import pytest

import molsysmt as msm

mm = pytest.importorskip("openmm")
unit = mm.unit
inspect_pairs = msm.molecular_mechanics.get_non_bonded_pair_parameters
build = msm.third_party.openmm.build_parameterized_system
KJ = unit.kilojoule_per_mole
E = unit.elementary_charge


def _force(model):
    return next(
        f for f in model["system"].getForces() if isinstance(f, mm.NonbondedForce)
    )


@pytest.fixture
def prepared():
    peptide = msm.build.build_peptide("AceAlaNme")
    order = [
        *msm.select(peptide, 'atom_type != "H"'),
        *msm.select(peptide, 'atom_type == "H"'),
    ]
    stage = msm.permute_atoms(peptide, order, return_report=True)
    return build(stage["molecular_system"], {1: "ALA"}, atom_maps=[stage["report"]])


def test_full_exception_inventory_and_ordered_pair_terms(prepared):
    force = _force(prepared)
    report = prepared["report"]
    inverse = report["atom_map"]["output_to_source_atom_indices"]
    assert not np.array_equal(inverse, np.arange(len(inverse)))
    params = mm.XmlSerializer.serialize(prepared["system"])
    coords = msm.pyunitwizard.get_value(prepared["coordinates"], to_unit="nm").copy()
    raw = {}
    expected = {"excluded_pairs": [], "exception_pairs": []}
    for k in range(force.getNumExceptions()):
        a, b, q, s, e = force.getExceptionParameters(k)
        key = tuple(sorted((int(inverse[a]), int(inverse[b]))))
        exclusion = q.value_in_unit(E**2) == 0 and e.value_in_unit(KJ) == 0
        expected["excluded_pairs" if exclusion else "exception_pairs"].append(list(key))
        raw[key] = (k, q, s, e)
    full = inspect_pairs(prepared)
    assert full["status"] == "evaluated" and full["pairs"] == []
    for label, pairs in expected.items():
        assert pairs and full[label] == sorted(pairs)
    forward = np.argsort(inverse)
    normal = next(
        [i, j] for i in range(len(inverse)) for j in range(i) if (j, i) not in raw
    )
    requested = [
        expected["excluded_pairs"][0],
        expected["exception_pairs"][0][::-1],
        normal,
        normal[::-1],
    ]
    output = inspect_pairs(prepared, atom_pairs=np.array(requested))
    json.dumps(output, allow_nan=False)
    assert [row["classification"] for row in output["pairs"]] == [
        "excluded",
        "modified",
        "normal",
        "normal",
    ]
    for pair, row in zip(requested, output["pairs"], strict=True):
        a, b = forward[pair].tolist()
        assert row["atom_indices"] == pair and row["particle_indices"] == [a, b]
        if tuple(sorted(pair)) in raw:
            k, q, s, e = raw[tuple(sorted(pair))]
            assert row["exception_index"] == k
            charge, sigma, epsilon = (
                q.value_in_unit(E**2),
                s.value_in_unit(unit.nanometer),
                e.value_in_unit(KJ),
            )
        else:
            q1, s1, e1 = force.getParticleParameters(a)
            q2, s2, e2 = force.getParticleParameters(b)
            charge = q1.value_in_unit(E) * q2.value_in_unit(E)
            sigma = (s1 + s2).value_in_unit(unit.nanometer) / 2
            epsilon = np.sqrt(e1.value_in_unit(KJ) * e2.value_in_unit(KJ))
            assert row["exception_index"] is None
        assert row["charge_product_e2"] == pytest.approx(charge)
        assert row["sigma_nm"] == pytest.approx(sigma)
        assert row["epsilon_kj_mol"] == pytest.approx(epsilon)
    np.testing.assert_array_equal(
        msm.pyunitwizard.get_value(prepared["coordinates"], to_unit="nm"), coords
    )
    assert mm.XmlSerializer.serialize(prepared["system"]) == params


def test_normal_zero_pair_and_exception_exclusions_are_separate():
    peptide = msm.build.build_peptide("AceGlyNme")
    model = build(
        peptide, {}, non_bonded_method="CutoffNonPeriodic", cutoff_distance="1 nm"
    )
    force = _force(model)
    exceptions = inspect_pairs(model)
    assert exceptions["status"] == "evaluated"
    assert exceptions["non_bonded_method"] == "cutoff_nonperiodic"
    assert exceptions["cutoff_distance_nm"] == 1.0
    pairs = exceptions["excluded_pairs"] + exceptions["exception_pairs"]
    i, j = next(
        (0, j) for j in range(1, force.getNumParticles()) if [0, j] not in pairs
    )
    p = int(model["report"]["atom_map"]["source_to_output_atom_indices"][i])
    force.setParticleParameters(p, 0, 0.3, 0)
    result = inspect_pairs(model, [[i, j]])
    row = result["pairs"][0]
    assert row["classification"] == "normal"
    assert row["epsilon_kj_mol"] == row["charge_product_e2"] == 0
    check = msm.structure.get_steric_overlaps(
        peptide,
        excluded_pairs=result["excluded_pairs"],
        exception_pairs=result["exception_pairs"],
        max_witnesses=0,
    )
    assert check["n_pairs_excluded"] == len(result["excluded_pairs"])


@pytest.mark.parametrize(
    "reason",
    [
        "incomplete_atom_map",
        "unsupported_force",
        "multiple_non_bonded_forces",
        "parameter_offsets",
        "missing_non_bonded_force",
        "incomplete_particle_axis",
    ],
)
def test_unassessed_models_supply_no_exclusion_claim(prepared, reason):
    system = prepared["system"]
    force = _force(prepared)
    if reason == "incomplete_atom_map":
        prepared["report"]["atom_map"]["source_to_output_atom_indices"][0] = -1
    elif reason == "incomplete_particle_axis":
        force.addParticle(1, 1, 1)
    elif reason == "multiple_non_bonded_forces":
        system.addForce(mm.NonbondedForce())
    elif reason == "unsupported_force":
        system.addForce(mm.CustomNonbondedForce("0"))
    elif reason == "parameter_offsets":
        force.addGlobalParameter("scale", 1)
        force.addParticleParameterOffset("scale", 0, 1, 0, 0)
    else:
        system.removeForce(
            next(
                i
                for i, f in enumerate(system.getForces())
                if isinstance(f, mm.NonbondedForce)
            )
        )
    result = inspect_pairs(prepared, [[0, 1]])
    assert result["status"] == "unevaluated" and result["reason"] == reason
    assert (
        result["pairs"] is result["excluded_pairs"] is result["exception_pairs"] is None
    )


def test_invalid_atom_axes_are_rejected(prepared):
    for pair in ([0, 0], [-1, 1], [True, 2], [0, 1.0], [0, 1, 2], [0, 999]):
        with pytest.raises(msm.ArgumentError):
            inspect_pairs(prepared, [pair])


def test_particle_axis_agrees_with_nonidentity_prepared_map(prepared):
    inverse = prepared["report"]["atom_map"]["output_to_source_atom_indices"]
    pairs = [[0, 1], [3, 1], [1, 3]]
    atoms = [[int(inverse[i]), int(inverse[j])] for i, j in pairs]
    assert atoms != pairs
    default = inspect_pairs(prepared, atoms)
    assert "requested_axis" not in default
    assert inspect_pairs(prepared, particle_pairs=pairs) == {
        **default,
        "requested_axis": "particle_index",
    }
    with pytest.raises(msm.ArgumentError):
        inspect_pairs(prepared, particle_pairs=[[0, len(inverse)]])


def test_native_pairs_match_every_prepared_peptide_pair(prepared):
    """Transfer only the standard nonbonded table for this controlled fixture."""
    from itertools import combinations

    from molsysmt.native import MolecularMechanics

    force = _force(prepared)
    system = prepared["system"]
    n = system.getNumParticles()
    forward = prepared["report"]["atom_map"]["source_to_output_atom_indices"]
    assert not np.array_equal(forward, np.arange(n))
    particles = [force.getParticleParameters(i) for i in range(n)]
    exceptions = [
        force.getExceptionParameters(i) for i in range(force.getNumExceptions())
    ]
    q = msm.pyunitwizard.quantity

    def column(rows, index, source_unit, unit_name):
        return q([row[index].value_in_unit(source_unit) for row in rows], unit_name)

    native = MolecularMechanics(
        particle_parameters=dict(
            atom_to_particle=forward,
            mass=q(
                [
                    system.getParticleMass(i).value_in_unit(unit.dalton)
                    for i in range(n)
                ],
                "Da",
            ),
            charge=column(particles, 0, E, "elementary_charge"),
            sigma=column(particles, 1, unit.nanometer, "nm"),
            epsilon=column(particles, 2, KJ, "kJ/mol"),
            combining_rule="lorentz-berthelot",
            exceptions=dict(
                particle_pairs=[row[:2] for row in exceptions],
                charge_product=column(exceptions, 2, E**2, "elementary_charge**2"),
                sigma=column(exceptions, 3, unit.nanometer, "nm"),
                epsilon=column(exceptions, 4, KJ, "kJ/mol"),
            ),
        )
    )
    pairs = list(combinations(range(n), 2))
    direct = inspect_pairs(prepared, atom_pairs=pairs)
    restored = inspect_pairs(native, atom_pairs=pairs)
    assert restored["status"] == direct["status"] == "evaluated"
    assert len(restored["pairs"]) == n * (n - 1) // 2
    for name in ("pairs", "excluded_pairs", "exception_pairs", "n_exceptions"):
        assert restored[name] == direct[name]


def test_reference_lj_differences_for_each_class(prepared):
    """Isolate two particles with native LJ parameters and no electrostatics."""
    force = _force(prepared)
    n = force.getNumParticles()
    rows = inspect_pairs(prepared, [[i, j] for i in range(n) for j in range(i)])[
        "pairs"
    ]
    for kind in ("normal", "modified", "excluded"):
        row = max(
            (x for x in rows if x["classification"] == kind),
            key=lambda x: x["epsilon_kj_mol"],
        )
        particles = row["particle_indices"]
        system = mm.System()
        control = mm.NonbondedForce()
        system.addForce(control)
        for p in particles:
            _, sigma, epsilon = force.getParticleParameters(p)
            system.addParticle(1)
            control.addParticle(0, sigma, epsilon)
        for k in range(force.getNumExceptions()):
            a, b, _, sigma, epsilon = force.getExceptionParameters(k)
            if {a, b} == set(particles):
                control.addException(0, 1, 0, sigma, epsilon)
        context = mm.Context(
            system,
            mm.VerletIntegrator(0.001),
            mm.Platform.getPlatformByName("Reference"),
        )
        observed, predicted = [], []
        for distance in (0.35, 0.45):
            context.setPositions([[0, 0, 0], [distance, 0, 0]] * unit.nanometer)
            observed.append(
                context.getState(getEnergy=True).getPotentialEnergy().value_in_unit(KJ)
            )
            x = (row["sigma_nm"] / distance) ** 6
            predicted.append(4 * row["epsilon_kj_mol"] * x * (x - 1))
        del context
        assert (observed[0] == observed[1]) == (kind == "excluded")
        assert observed[0] - observed[1] == pytest.approx(
            predicted[0] - predicted[1], abs=1e-11
        )


def test_bounded_recorda_receipt_identifies_complete_report(
    prepared, tmp_path, monkeypatch
):
    from hashlib import sha256

    pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    output, view = inspect_pairs(prepared, [[1, 0]] * 257, return_recorda=True)
    capture = view.operations[0]["outputs"]
    recorded = capture["non_bonded_pairs"]
    assert recorded["atom_map_sha256"] == output["atom_map_sha256"]
    assert recorded["n_modified"] == len(output["exception_pairs"]) > 0
    assert recorded["n_excluded"] == len(output["excluded_pairs"]) > 0
    assert "pairs" not in recorded
    assert capture["requested_pairs"]["first_atom_indices"] == {
        "count": 257,
        "status": "omitted_by_size",
    }
    encoded = json.dumps(output, sort_keys=True, allow_nan=False).encode()
    assert recorded["report_sha256"] == sha256(encoded).hexdigest()


def test_missing_and_stale_prepared_evidence(prepared, tmp_path, monkeypatch):
    pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    report = prepared["report"]
    report["omitted_atom_indices"] = [1]
    assert inspect_pairs(prepared)["reason"] == "incomplete_atom_map"
    report["omitted_atom_indices"] = []
    report["atom_map"]["source_atom_names"][0] = "stale"
    result, view = inspect_pairs(prepared, [[1, 0]], return_recorda=True)
    assert result["reason"] == "incomplete_atom_map"
    capture = view.operations[0]["outputs"]
    assert capture["non_bonded_pairs"]["status"] == "unevaluated"
    assert capture["non_bonded_pairs"]["n_excluded"] is None
    assert capture["requested_pairs"] == {
        "first_atom_indices": [1],
        "second_atom_indices": [0],
    }


def test_modified_exception_can_have_just_one_active_term(prepared):
    force = _force(prepared)
    a, b, _, _, _ = force.getExceptionParameters(0)
    inverse = prepared["report"]["atom_map"]["output_to_source_atom_indices"]
    pair = sorted([int(inverse[a]), int(inverse[b])])
    for q, e in [(0.25, 0.0), (0.0, 0.25)]:
        force.setExceptionParameters(0, a, b, q, 0.3, e)
        result = inspect_pairs(prepared, [pair])
        assert (
            pair in result["exception_pairs"] and pair not in result["excluded_pairs"]
        )
        assert result["pairs"][0]["classification"] == "modified"
