"""Distinguish private OpenMM evaluations from live observations of dependent sites."""

from hashlib import sha256

import numpy as np
import pytest

import molsysmt as msm
from molsysmt.native import MolSys

mm = pytest.importorskip("openmm")
mechanics = msm.molecular_mechanics
value = msm.pyunitwizard.get_value


@pytest.fixture
def model():
    system = mm.System()
    for mass in (1, 1, 0):
        system.addParticle(mass)
    system.setVirtualSite(2, mm.TwoParticleAverageSite(0, 1, 0.25, 0.75))
    # The distance is intentionally off target. Site construction must leave it alone.
    system.addConstraint(0, 1, 0.2)
    field = mm.CustomExternalForce("50*x*x")
    field.addParticle(2, [])
    system.addForce(field)
    source = MolSys(n_atoms=3)
    source.structures.coordinates = msm.pyunitwizard.quantity(
        [[[0.1, 0, 0], [0.5, 0, 0], [0.9, 0, 0]]], "nm"
    )
    return source, system


def test_fresh_evaluation_recomputes_only_sites_while_live_queries_preserve_positions(
    model,
):
    source, system = model
    energy = mechanics.get_potential_energy([source, system], platform="Reference")
    assert value(energy, to_unit="kJ/mol") == pytest.approx(8)
    forces = mechanics.get_forces([source, system], platform="Reference")
    np.testing.assert_allclose(
        value(forces, to_unit="kJ/(mol*nm)")[:, 0], [-10, -30, -40]
    )
    assert value(source.structures.coordinates, to_unit="nm")[0, 2, 0] == 0.9
    live = msm.convert([source, system], to_form="openmm.Context", platform="Reference")
    assert value(
        mechanics.get_potential_energy(live), to_unit="kJ/mol"
    ) == pytest.approx(40.5)
    f = mechanics.get_forces(live)
    np.testing.assert_allclose(
        value(f, to_unit="kJ/(mol*nm)")[:, 0], [-22.5, -67.5, -90]
    )
    assert (
        live.getState(positions=True)
        .getPositions()[2][0]
        .value_in_unit(mm.unit.nanometer)
        == 0.9
    )
    live.computeVirtualSites()
    assert value(
        mechanics.get_potential_energy(live), to_unit="kJ/mol"
    ) == pytest.approx(8)


def test_force_stream_records_input_and_evaluated_positions(
    model, tmp_path, monkeypatch
):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    source, system = model
    positions = np.array([[[0.1, 0, 0], [x, 0, 0], [0.9, 0, 0]] for x in (0.5, 0.7)])
    source.structures.coordinates = msm.pyunitwizard.quantity(positions, "nm")
    indices = [1, 0, 1]
    forces, view = mechanics.get_forces(
        [source, system],
        selection=[1],
        structure_indices=indices,
        platform="Reference",
        return_recorda=True,
    )
    np.testing.assert_allclose(
        value(forces, to_unit="kJ/(mol*nm)")[:, 0, 0], [-41.25, -30, -41.25]
    )
    facts = recorda.inspect_operation(view.journal_path, view.operation_id).operations[
        0
    ]["outputs"]["force_model"]
    assert facts["virtual_site_policy"] == "recompute"

    def digest(x):
        return sha256(x.astype("<f8").tobytes()).hexdigest()

    assert facts["coordinates_nm_sha256"] == digest(positions[indices])
    projected = positions[indices]
    projected[:, 2] = 0.25 * projected[:, 0] + 0.75 * projected[:, 1]
    assert facts["evaluated_coordinates_nm_sha256"] == digest(projected)


def test_energy_queries_record_the_evaluated_nonbonded_geometry(
    model, tmp_path, monkeypatch
):
    pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    source, system = model
    system.removeForce(0)
    nb = mm.NonbondedForce()
    for epsilon in [1, 0, 1]:
        nb.addParticle(0, 0.2, epsilon)
    system.addForce(nb)
    live = msm.convert([source, system], to_form="openmm.Context", platform="Reference")
    for op, name in [
        (mechanics.get_potential_energy, "potential_energy"),
        (mechanics.get_non_bonded_potential_energy, "non_bonded_model"),
    ]:
        for item, policy, distance in [
            (live, "as_supplied", 0.8),
            ([source, system], "recompute", 0.3),
        ]:
            result, view = op(item, platform="Reference", return_recorda=True)
            expected = 4 * ((0.2 / distance) ** 12 - (0.2 / distance) ** 6)
            assert value(result, to_unit="kJ/mol") == pytest.approx(expected, rel=1e-12)
            assert view.operations[0]["outputs"][name]["virtual_site_policy"] == policy
