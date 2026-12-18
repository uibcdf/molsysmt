"""Measure a mapped harmonic potential without an engine template assignment."""

import re
from hashlib import sha256

import numpy as np
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import (
    ArgumentConflictError,
    ArgumentError,
    StructuralInconsistencyError,
    UnusedMechanicalParametersWarning,
)
from molsysmt.native import MolSys, Structures

mm = pytest.importorskip("openmm")
energy = msm.molecular_mechanics.get_potential_energy
forces = msm.molecular_mechanics.get_forces
q = msm.pyunitwizard.quantity
value = msm.pyunitwizard.get_value
OPTIONS = dict(platform="Reference", non_bonded_method="no cutoff")


def _source(*, two=False):
    molsys = MolSys(n_atoms=3)
    msm.set(molsys, atom_id=["A", "B", "C"], formal_charge=[0, 0, 0])
    positions = np.zeros((2 if two else 1, 3, 3))
    positions[:, :, 0] = [0.1, 0.5, 0.9]
    if two:
        positions[1, 2, 0] = 1.1
    molsys.structures = Structures(coordinates=q(positions, "nm"))
    return molsys


def _table():
    # Site 1 at x=0.4 nm is tethered to C. The A-B distance stays off target.
    return dict(
        atom_to_particle=[3, 0, 2],
        mass=q([1.0, 0.0, 1.0, 1.0], "Da"),
        charge=q(np.zeros(4), "elementary_charge"),
        sigma=q([0.2] * 4, "nm"),
        epsilon=q(np.zeros(4), "kJ/mol"),
        combining_rule="lorentz-berthelot",
        exceptions={},
        harmonic_bonds=dict(
            particle_indices=[[1, 2]],
            length=q([0.2], "nm"),
            force_constant=q([100.0], "kJ/mol/nm**2"),
            pbc=False,
        ),
        harmonic_angles={},
        periodic_torsions={},
        distance_constraints=dict(particle_indices=[[3, 0]], distance=q([0.2], "nm")),
        virtual_sites=[
            dict(
                kind="weighted_average",
                site_indices=[1],
                parent_indices=[[3, 0]],
                weights=[[0.25, 0.75]],
            )
        ],
    )


def _save(molsys):
    msm.set(molsys, particle_parameters=_table())
    position = molsys.save_mechanical_parameters()
    msm.set(molsys, particle_parameters=None)
    return position


def _vectors(force):
    return value(force, to_unit="kJ/mol/nm")


def test_site_gradient_and_decomposition_without_writeback():
    molsys = _source()
    original = molsys.structures.coordinates.copy()
    options = dict(particle_parameters=_table(), **OPTIONS)
    e = energy(molsys, **options)
    assert value(e, to_unit="kJ/mol") == pytest.approx(4.5)
    terms = energy(molsys, decomposition=True, **options)
    assert value(terms["HarmonicBondForce"], to_unit="kJ/mol") == pytest.approx(4.5)
    assert value(terms["NonbondedForce"], to_unit="kJ/mol") == 0
    f = _vectors(forces(molsys, **options))
    np.testing.assert_allclose(f[:, 0], [7.5, 22.5, -30.0], atol=1e-12, rtol=0)
    np.testing.assert_array_equal(f[:, 1:], 0)
    np.testing.assert_allclose(f.sum(axis=0), 0, atol=1e-12)
    np.testing.assert_array_equal(
        value(molsys.structures.coordinates, to_unit="nm"),
        value(original, to_unit="nm"),
    )
    assert molsys.molecular_mechanics.n_particles is None
    assert molsys.molecular_mechanics.n_parameter_sets == 0


def test_reopened_set_and_ordered_force_chunks(tmp_path, monkeypatch):
    molsys = _source(two=True)
    index = _save(molsys)
    path = tmp_path / "mapped.h5msm"
    msm.convert(molsys, to_form=path)
    reopened = msm.h5msm.read(path)
    monkeypatch.setattr(msm.configure, "chunk_size", 1)
    opts = dict(parameter_set_index=index, **OPTIONS)
    actual = forces(
        reopened, selection=[2, 1, 0, 1], structure_indices=[1, 0, 1], **opts
    )
    expected = [
        [-50.0, 37.5, 12.5, 37.5],
        [-30.0, 22.5, 7.5, 22.5],
        [-50.0, 37.5, 12.5, 37.5],
    ]
    np.testing.assert_allclose(_vectors(actual)[:, :, 0], expected, atol=1e-12, rtol=0)
    norms = forces(
        reopened,
        selection=[True, False, True],
        structure_indices="all",
        magnitude=True,
        **opts,
    )
    np.testing.assert_allclose(
        _vectors(norms), [[7.5, 30.0], [12.5, 50.0]], atol=1e-12, rtol=0
    )
    assert forces(reopened, selection=[], **opts).shape == (0, 3)
    with pytest.raises(ArgumentError, match="single structure"):
        energy(reopened, **opts)
    pose = msm.extract(reopened, structure_indices=1)
    assert value(energy(pose, **opts), to_unit="kJ/mol") == pytest.approx(12.5)
    assert reopened.molecular_mechanics.n_particles is None


def _digest(x):
    return sha256(np.ascontiguousarray(x, dtype="<f8")).hexdigest()


def test_reopen_execution_evidence_and_compare_atom_and_particle_positions():
    recorda = pytest.importorskip("recorda")
    molsys = _source()
    index = _save(molsys)
    _, binding = molsys.get_mechanical_parameters(index, return_report=True)
    atom_xyz = value(molsys.structures.coordinates, to_unit="nm")
    particle_xyz = np.zeros((4, 3))
    particle_xyz[[3, 0, 2]] = atom_xyz[0]
    particle_xyz[1] = 0.25 * particle_xyz[3] + 0.75 * particle_xyz[0]
    msm.set(molsys, partial_charge=[0.0, 0.0, 0.0])
    outputs = []
    for op, kwargs in [
        (energy, dict(particle_parameters=_table())),
        (forces, dict(parameter_set_index=index)),
    ]:
        with pytest.warns(UnusedMechanicalParametersWarning, match="partial_charge"):
            _, view = op(molsys, return_recorda=True, **kwargs, **OPTIONS)
        journal = recorda.inspect_operation(view.journal_path, view.operation_id)
        outputs.append(
            next(v for v in journal.operations if v["id"] == view.operation_id)[
                "outputs"
            ]
        )
    first, second = outputs
    assert first["particle_model"]["binding_status"] == "unbound"
    assert second["particle_model"]["binding_status"] == "matched"
    assert second["particle_model"]["binding_sha256"] == binding["binding_sha256"]
    for key in (
        "particle_parameters_sha256",
        "atom_to_particle_sha256",
        "chemical_graph_sha256",
    ):
        assert first["particle_model"][key] == second["particle_model"][key]
    for out in outputs:
        assert out["particle_model"]["unused_working_parameters"] == ["partial_charge"]
        assert out["particle_model"]["n_extra_particles"] == 1
    e = first["potential_energy"]
    f = second["force_model"]
    assert e["context_source"] == "particle_parameters"
    assert f["context_source"] == "saved_parameter_set"
    assert e["system_sha256"] == f["system_sha256"]
    assert (
        first["energy_pose"]["coordinates_nm_sha256"]
        == f["coordinates_nm_sha256"]
        == _digest(atom_xyz)
    )
    assert (
        e["coordinates_nm_sha256"]
        == f["evaluated_coordinates_nm_sha256"]
        == _digest(particle_xyz)
    )


@pytest.mark.parametrize("query", [energy, forces])
def test_reject_ambiguous_requests_and_incomplete_potentials(query):
    molsys = _source()
    index = _save(molsys)
    table = _table()
    for args in (
        dict(particle_parameters=table),
        dict(parameter_set_index=index, non_bonded_method="PME"),
        dict(non_bonded_method="no cutoff"),
        dict(particle_parameters=table, parameter_set_index=index, **OPTIONS),
        dict(parameter_set_index=True, **OPTIONS),
        dict(parameter_set_index=-1, **OPTIONS),
        dict(particle_parameters=True, **OPTIONS),
        dict(particle_parameters={**table, "atom_to_particle": [0, 1]}, **OPTIONS),
    ):
        with pytest.raises(ArgumentError):
            query(molsys, **args)
    del table["harmonic_angles"]
    with pytest.raises(StructuralInconsistencyError, match="Undeclared"):
        query(molsys, particle_parameters=table, **OPTIONS)
    table["harmonic_angles"] = {}
    table["virtual_sites"] = []
    with pytest.raises(StructuralInconsistencyError, match="virtual site"):
        query(molsys, particle_parameters=table, **OPTIONS)
    assert molsys.molecular_mechanics.n_particles is None


@pytest.mark.parametrize("query", [energy, forces])
def test_explicit_table_cannot_replace_a_live_model(query):
    system = mm.System()
    system.addParticle(1)
    context = mm.Context(
        system, mm.VerletIntegrator(0.001), mm.Platform.getPlatformByName("Reference")
    )
    context.setPositions([[1, 2, 3]])
    with pytest.raises(ArgumentError):
        query(context, particle_parameters=_table(), **OPTIONS)
    np.testing.assert_array_equal(
        context.getState(positions=True)
        .getPositions(asNumpy=True)
        .value_in_unit(mm.unit.nanometer),
        [[1, 2, 3]],
    )


def test_explicit_energy_never_truncates_the_particle_inventory():
    molsys = _source()
    with pytest.raises(ArgumentConflictError):
        energy(molsys, particle_parameters=_table(), selection=[0], **OPTIONS)
    with pytest.raises(ArgumentError):
        energy(molsys, particle_parameters=_table(), force_groups=[0], **OPTIONS)


@pytest.mark.parametrize("query", [energy, forces])
def test_only_the_bound_chemical_state_can_use_a_saved_set(query):
    molsys = _source()
    other = molsys.chemical_states.append_state()
    msm.set(molsys, chemical_state=other, formal_charge=[1, 0, 0])
    msm.set(molsys, particle_parameters=_table())
    index = molsys.save_mechanical_parameters(chemical_state=other)
    msm.set(molsys, particle_parameters=None, structure_chemical_state_index=[0])
    with pytest.raises(StructuralInconsistencyError, match="different chemical states"):
        query(molsys, parameter_set_index=index, **OPTIONS)
    msm.set(molsys, structure_chemical_state_index=[other])
    with pytest.raises(StructuralInconsistencyError, match="different chemical states"):
        query(molsys, particle_parameters=_table(), **OPTIONS)
    result = query(molsys, parameter_set_index=index, **OPTIONS)
    if query is energy:
        assert value(result, to_unit="kJ/mol") == pytest.approx(4.5)
    else:
        np.testing.assert_allclose(_vectors(result)[:, 0], [7.5, 22.5, -30.0])


@pytest.mark.parametrize("query", [energy, forces])
@pytest.mark.parametrize("capture", [False, True])
def test_changed_chemistry_rejects_a_saved_set_before_assignment(
    query, capture, tmp_path
):
    recorda = pytest.importorskip("recorda")
    molsys = _source()
    index = _save(molsys)
    msm.set(molsys, selection=[0], formal_charge=[1])
    path = tmp_path / "rejected.jsonl"
    policy = recorda.CapturePolicy(profiles=["molecular_mechanics"], outputs=capture)
    with recorda.session("measurement", path=path, capture_policy=policy):
        with pytest.raises(StructuralInconsistencyError) as exc:
            query(molsys, parameter_set_index=index, return_recorda=True, **OPTIONS)
    oid = re.search(r"operation_id=([0-9a-f-]+)", str(exc.value.__notes__))[1]
    journal = recorda.inspect_operation(path, oid)
    assert journal.status == "failed"
    (op,) = journal.operations
    if capture:
        failure = op["outputs"]["rejection"]
        assert failure["binding_status"] == "stale"
        assert failure["source"] == "saved_parameter_set"
        assert failure["parameter_set_index"] == index
        assert (
            failure["reason"]
            == molsys.get_mechanical_parameters(index, return_report=True)[1]["reason"]
        )
    else:
        assert op["outputs"] == {}
