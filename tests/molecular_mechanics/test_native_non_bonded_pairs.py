"""Inspect atom and particle pairs without guessing missing mixing rules."""

import json
import sys
from hashlib import sha256
from itertools import combinations

import numpy as np
import pytest

import molsysmt as msm
from molsysmt.native import MolecularMechanics, MolSys

inspect_pairs = msm.molecular_mechanics.get_non_bonded_pair_parameters
quantity = msm.pyunitwizard.quantity
DICT = "molsysmt.MolecularMechanicsDict"
NATIVE = "molsysmt.MolecularMechanics"


def _particles():
    return dict(
        atom_to_particle=[2, 0, 3],
        mass=quantity([1.0, 2.0, 3.0, 4.0], "Da"),
        charge=quantity([0.1, -0.2, 0.3, 0.4], "elementary_charge"),
        sigma=quantity([0.2, 0.3, 0.4, 0.5], "nm"),
        epsilon=quantity([1.0, 4.0, 9.0, 16.0], "kJ/mol"),
    )


def _table(rule="lorentz-berthelot"):
    return dict(
        **_particles(),
        combining_rule=rule,
        exceptions=dict(
            particle_pairs=[[3, 2], [2, 0], [1, 3], [0, 1]],
            charge_product=quantity([0.0, -0.03, 0.0, 0.01], "elementary_charge**2"),
            sigma=quantity([5.0, 3.0, 2.5, 1.0], "angstrom"),
            epsilon=quantity([0.0, 0.5, 0.25, 0.0], "kcal/mol"),
        ),
    )


def _parent(table):
    parent = MolSys(n_atoms=3)
    msm.set(parent, atom_id=["A", "B", "C"], formal_charge=[0, 0, 0])
    msm.set(parent, particle_parameters=table)
    return parent


def _typed(source):
    return msm.convert(source, to_form=DICT, format_version="1.0", strict=True)


def test_native_reports_do_not_require_an_engine_or_certify_energy_support(monkeypatch):
    native = MolecularMechanics(particle_parameters=_table())
    with pytest.raises(msm.ArgumentError):
        msm.molecular_mechanics.get_non_bonded_partition_energies(native, [0], [1])
    monkeypatch.setitem(sys.modules, "openmm", None)
    for item in (native, _typed(native)):
        report = inspect_pairs(item, particle_pairs=[[0, 1]])
        assert report["pairs"][0]["classification"] == "modified"
        assert report["pairs"][0]["charge_product_e2"] == 0.01


def test_unknown_rule_is_not_an_empty_inventory(tmp_path):
    assert (
        inspect_pairs(MolecularMechanics())["reason"] == "missing_particle_parameters"
    )
    parent = _parent(_particles())
    legacy = inspect_pairs(parent, [[0, 1]])
    assert legacy["reason"] == "missing_pair_parameters"
    assert legacy["status"] == "unevaluated"
    assert (
        legacy["excluded_pairs"]
        is legacy["pairs"]
        is legacy["exception_particle_pairs"]
        is None
    )
    # Fingerprint of this table under the original @1 contract.
    assert (
        legacy["particle_parameters_sha256"]
        == "3595716ffbb8222f6b9a324ef718b3f10a3b1ec7dadc1c618b1ad65482d388e3"
    )
    block = msm.get(parent, particle_parameters=True)
    assert "exceptions" not in block and "combining_rule" not in block
    block.update(combining_rule="geometric", exceptions={})
    block["charge"][0] = quantity(0.0, "elementary_charge")
    block["epsilon"][0] = quantity(0.0, "kJ/mol")
    msm.set(parent, particle_parameters=block)
    path = tmp_path / "empty.h5msm"
    msm.convert(parent, to_form=path)
    restored = msm.h5msm.read(path)
    table = msm.get(restored, particle_parameters=True)
    assert table["exceptions"]["particle_pairs"].shape == (0, 2)
    msm.set(restored, particle_parameters=table)
    report = inspect_pairs(restored, [[0, 1]])
    assert report["status"] == "evaluated" and report["n_exceptions"] == 0
    assert report["excluded_pairs"] == report["exception_particle_pairs"] == []
    (row,) = report["pairs"]
    assert row["classification"] == "normal"
    assert row["charge_product_e2"] == row["epsilon_kj_mol"] == 0


@pytest.mark.parametrize(
    "rule, sigma", [("lorentz-berthelot", 0.35), ("geometric", np.sqrt(0.1))]
)
def test_inventories_preserve_exception_order_and_both_axes(rule, sigma):
    parent = _parent(_table(rule))
    report = inspect_pairs(parent, [[1, 0], [0, 2], [2, 1], [1, 0]])
    json.dumps(report, allow_nan=False)
    assert report["status"] == "evaluated"
    assert report["requested_axis"] == "atom_index"
    assert report["n_source_atoms"] == 3 and report["n_particles"] == 4
    assert report["n_exceptions"] == 4 and report["n_unmapped_exceptions"] == 2
    assert report["excluded_pairs"] == [[0, 2]]
    assert report["exception_pairs"] == [[0, 1]]
    assert report["excluded_particle_pairs"] == [[2, 3]]
    assert report["exception_particle_pairs"] == [[0, 1], [0, 2], [1, 3]]
    modified, excluded, normal, repeated = report["pairs"]
    assert repeated == modified
    assert modified["classification"] == "modified" and modified["exception_index"] == 1
    assert modified["particle_indices"] == [0, 2]
    assert modified["charge_product_e2"] == -0.03
    assert modified["sigma_nm"] == pytest.approx(0.3)
    assert modified["epsilon_kj_mol"] == pytest.approx(2.092)
    assert excluded["classification"] == "excluded" and excluded["exception_index"] == 0
    assert excluded["sigma_nm"] == pytest.approx(0.5)
    assert normal["particle_indices"] == [3, 0] and normal["exception_index"] is None
    assert normal["charge_product_e2"] == pytest.approx(0.04)
    assert normal["sigma_nm"] == pytest.approx(sigma)
    assert normal["epsilon_kj_mol"] == pytest.approx(4.0)
    particle = inspect_pairs(parent, particle_pairs=np.array([[3, 1], [1, 0], [0, 2]]))
    assert particle["requested_axis"] == "particle_index"
    lj, electrostatic, again = particle["pairs"]
    assert again == modified
    assert lj["atom_indices"] == [2, -1] and electrostatic["atom_indices"] == [-1, 1]
    assert lj["classification"] == electrostatic["classification"] == "modified"
    assert lj["charge_product_e2"] == electrostatic["epsilon_kj_mol"] == 0.0
    assert lj["epsilon_kj_mol"] == pytest.approx(1.046)
    assert electrostatic["charge_product_e2"] == 0.01


@pytest.mark.parametrize(
    "kwargs",
    [
        dict(atom_pairs=[], particle_pairs=[]),
        dict(atom_pairs=[[1, 3]]),
        dict(particle_pairs=[[1, 4]]),
        dict(particle_pairs=[[2, 2]]),
        dict(particle_pairs=[[-1, 0]]),
        dict(particle_pairs=[[False, 1]]),
        dict(particle_pairs=[[1.0, 2]]),
    ],
)
def test_request_axes_are_unambiguous(kwargs):
    with pytest.raises(msm.ArgumentError):
        inspect_pairs(_parent(_table()), **kwargs)


def test_saved_set_and_working_table_have_independent_pair_parameters(tmp_path):
    parent = _parent(_table())
    index = parent.save_mechanical_parameters()
    expected = inspect_pairs(parent, particle_pairs=[[1, 3], [0, 3]])
    msm.set(parent, particle_parameters=_table("geometric"))
    path = tmp_path / "saved.h5msm"
    msm.convert(parent, to_form=path)
    reopened = msm.h5msm.read(path)
    assert inspect_pairs(reopened)["combining_rule"] == "geometric"
    assert (
        inspect_pairs(
            reopened.get_mechanical_parameters(index), particle_pairs=[[1, 3], [0, 3]]
        )
        == expected
    )
    reordered = msm.permute_atoms(reopened, [2, 0, 1])
    for item in (reordered, reordered.get_mechanical_parameters(index)):
        report = inspect_pairs(item, particle_pairs=[[1, 3], [0, 3]])
        assert report["excluded_pairs"] == [[0, 1]]
        assert report["exception_pairs"] == [[1, 2]]
        assert (
            report["exception_particle_pairs"] == expected["exception_particle_pairs"]
        )
        assert report["pairs"][0]["atom_indices"] == [-1, 0]
        assert report["pairs"][1]["atom_indices"] == [2, 0]
    msm.set(reordered, particle_parameters=None)
    assert inspect_pairs(reordered)["reason"] == "missing_particle_parameters"
    assert (
        inspect_pairs(reordered.get_mechanical_parameters(index))["combining_rule"]
        == "lorentz-berthelot"
    )


def test_recorda_binds_the_requested_axis_and_full_pair_report(tmp_path, monkeypatch):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    model = MolecularMechanics()
    _, update = model.set_parameters(particle_parameters=_table(), return_recorda=True)
    facts = update.operations[0]["outputs"]["mechanics_update"]["settings"][
        "particle_parameters"
    ]
    report, view = inspect_pairs(
        model, particle_pairs=[[0, 2], [3, 1]], return_recorda=True
    )
    receipt = recorda.inspect_operation(view.journal_path, view.operation_id)
    outputs = receipt.operations[0]["outputs"]
    assert outputs["requested_pairs"] == dict(
        first_particle_indices=[0, 3], second_particle_indices=[2, 1]
    )
    evidence = outputs["non_bonded_pairs"]
    assert evidence["combining_rule"] == facts["combining_rule"] == "lorentz-berthelot"
    assert evidence["n_exceptions"] == facts["n_exceptions"] == 4
    assert evidence["particle_parameters_sha256"] == facts["particle_parameters_sha256"]
    assert evidence["n_unmapped_exceptions"] == 2
    assert (
        evidence["report_sha256"]
        == sha256(
            json.dumps(report, sort_keys=True, allow_nan=False).encode()
        ).hexdigest()
    )
    assert not any(key.endswith("pairs") for key in evidence)


@pytest.mark.parametrize("rule", ["lorentz-berthelot", "geometric"])
def test_reference_energy_and_forces_after_typed_and_h5msm_transport(rule, tmp_path):
    mm = pytest.importorskip("openmm")
    from openmm import unit

    def evaluate(rows=None):
        system = mm.System()
        standard = mm.NonbondedForce()
        system.addForce(standard)
        geometric = rows is None and rule == "geometric"
        if geometric:
            lj = mm.CustomNonbondedForce("4*sqrt(e1*e2)*(x^2-x); x=(s1*s2/r^2)^3")
            lj.addPerParticleParameter("s")
            lj.addPerParticleParameter("e")
            system.addForce(lj)
        for i, (q, s, e) in enumerate(
            [(0.1, 0.2, 1.0), (-0.2, 0.3, 4.0), (0.3, 0.4, 9.0), (0.4, 0.5, 16.0)]
        ):
            system.addParticle(i + 1)
            standard.addParticle(q, s, 0.0 if geometric else e)
            if geometric:
                lj.addParticle([s, e])
        if rows is None:
            for a, b, q, s, e in [
                (3, 2, 0.0, 0.5, 0.0),
                (2, 0, -0.03, 0.3, 2.092),
                (1, 3, 0.0, 0.25, 1.046),
                (0, 1, 0.01, 0.1, 0.0),
            ]:
                standard.addException(a, b, q, s, e)
                if geometric:
                    lj.addExclusion(a, b)
        else:
            for row in rows:
                standard.addException(
                    *row["particle_indices"],
                    row["charge_product_e2"],
                    row["sigma_nm"],
                    row["epsilon_kj_mol"],
                )
        context = mm.Context(
            system,
            mm.VerletIntegrator(0.001),
            mm.Platform.getPlatformByName("Reference"),
        )
        context.setPositions(
            [[0.0, 0.0, 0.0], [0.25, 0.1, 0.0], [0.3, 0.0, 0.4], [0.0, 0.5, 0.2]]
        )
        state = context.getState(getEnergy=True, getForces=True)
        energy = unit.kilojoule_per_mole
        return state.getPotentialEnergy().value_in_unit(energy), state.getForces(
            asNumpy=True
        ).value_in_unit(energy / unit.nanometer)

    original = _parent(_table(rule))
    path = tmp_path / "portable.h5msm"
    msm.convert(_typed(original.molecular_mechanics), to_form=path)
    loaded = _typed(path)
    pairs = list(combinations(range(4), 2))
    report = inspect_pairs(loaded, particle_pairs=pairs)
    assert report == inspect_pairs(original, particle_pairs=pairs)
    assert report == inspect_pairs(
        msm.convert(loaded, to_form=NATIVE), particle_pairs=pairs
    )
    assert [tuple(row["particle_indices"]) for row in report["pairs"]] == pairs
    observed = evaluate(report["pairs"])
    expected = evaluate()
    assert observed[0] == pytest.approx(expected[0], abs=1e-10, rel=0)
    np.testing.assert_allclose(observed[1], expected[1], atol=1e-9, rtol=0)
