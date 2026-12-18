"""Distance targets and virtual site rules belong to the mechanical particles."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt.native import MolecularMechanics, MolSys

q = msm.pyunitwizard.quantity
magnitude = msm.pyunitwizard.get_value
NATIVE = "molsysmt.MolecularMechanics"
DICT = "molsysmt.MolecularMechanicsDict"
inspect_pairs = msm.molecular_mechanics.get_non_bonded_pair_parameters


def _typed(source):
    return msm.convert(source, to_form=DICT, format_version="1.0", strict=True)


def _geometry():
    # Particle 3 is massless and independent. Site 5 has an atom. Site 4 uses site 7.
    return dict(
        atom_to_particle=[2, 0, 1, 5],
        mass=q([16.0, 1.0, 1.0] + [0.0] * 7, "Da"),
        charge=q([0.0, 0.4, 0.4, 0.0, 0.0, -0.8] + [0.0] * 4, "elementary_charge"),
        sigma=q([0.3] + [0.0] * 9, "nm"),
        epsilon=q([0.5] + [0.0] * 9, "kJ/mol"),
        combining_rule="lorentz-berthelot",
        exceptions={},
        harmonic_angles={},
        distance_constraints=dict(
            particle_indices=[[1, 0], [0, 2], [2, 1]],
            distance=q([1.0, 1.0, 1.5], "angstrom"),
        ),
        virtual_sites=[
            dict(
                kind="weighted_average",
                site_indices=[4],
                parent_indices=[[7, 0]],
                weights=[[0.25, 0.75]],
            ),
            dict(
                kind="weighted_average",
                site_indices=[5],
                parent_indices=[[0, 1, 2]],
                weights=[[0.8, 0.1, 0.1]],
            ),
            dict(
                kind="out_of_plane",
                site_indices=[6],
                parent_indices=[[0, 2, 1]],
                weights=[[-0.3, 0.2]],
                cross_weight=q([-0.65], "1/angstrom"),
            ),
            dict(
                kind="local_coordinates",
                site_indices=[7],
                parent_indices=[[0, 1, 2]],
                origin_weights=[[1.0, 0.0, 0.0]],
                x_weights=[[-1.0, 0.5, 0.5]],
                y_weights=[[0.0, -1.0, 1.0]],
                local_position=q([[-0.4, 0.1, 0.55]], "angstrom"),
            ),
            dict(
                kind="cartesian_symmetry",
                site_indices=[8],
                parent_indices=[[1]],
                matrix=[[[0, -1, 0], [1, 0, 0], [0, 0, 1]]],
                translation=q([[1.0, 2.0, 0.0]], "angstrom"),
            ),
            dict(
                kind="fractional_symmetry",
                site_indices=[9],
                parent_indices=[[2]],
                matrix=[np.eye(3)],
                translation=[[0.25, 0.1, -0.1]],
            ),
        ],
    )


def test_constrained_harmonics_count_rows_independently_of_endpoint_order():
    from molsysmt.native import _particle_geometry

    data = _geometry()
    data["harmonic_bonds"] = dict(
        particle_indices=[[0, 1], [1, 0], [1, 3]],
        length=q([0.1] * 3, "nm"),
        force_constant=q([100.0] * 3, "kJ/mol/nm**2"),
        pbc=False,
    )
    data["harmonic_angles"] = dict(
        particle_indices=[[1, 0, 2], [2, 0, 1], [0, 1, 3]],
        angle=q([1.9] * 3, "radian"),
        force_constant=q([50.0] * 3, "kJ/mol/radian**2"),
        pbc=False,
    )
    block = MolecularMechanics(particle_parameters=data)._particle_parameters
    assert _particle_geometry.constrained_harmonics(block) == dict(
        n_constrained_harmonic_bonds=2, n_constrained_harmonic_angles=2
    )


def _parent():
    obj = MolSys(n_atoms=4)
    msm.set(obj, atom_id=["A", "B", "C", "M"], formal_charge=[0] * 4)
    msm.set(obj, particle_parameters=_geometry())
    return obj


def _check(obj, mapping=(2, 0, 1, 5)):
    block = msm.get(obj, particle_parameters=True)
    np.testing.assert_array_equal(block["atom_to_particle"], mapping)
    table = block["distance_constraints"]
    np.testing.assert_array_equal(table["particle_indices"], [[1, 0], [0, 2], [2, 1]])
    np.testing.assert_allclose(
        magnitude(table["distance"], to_unit="nm"), [0.1, 0.1, 0.15]
    )
    for saved, original in zip(
        block["virtual_sites"], _geometry()["virtual_sites"], strict=True
    ):
        assert saved.keys() == original.keys()
        for name, item in original.items():
            if msm.pyunitwizard.is_quantity(item):
                canonical = "1/nm" if name == "cross_weight" else "nm"
                assert msm.pyunitwizard.has_unit(saved[name], canonical)
                np.testing.assert_allclose(
                    magnitude(saved[name]), magnitude(item, to_unit=canonical)
                )
            else:
                np.testing.assert_array_equal(saved[name], item)
    facts = inspect_pairs(obj)
    assert facts["n_distance_constraints"] == 3 and facts["n_virtual_sites"] == 6
    assert facts["virtual_site_kind_counts"] == dict(
        weighted_average=2,
        out_of_plane=1,
        local_coordinates=1,
        cartesian_symmetry=1,
        fractional_symmetry=1,
    )


@pytest.mark.parametrize("kind", ["parent", "native", "typed"])
def test_detached_geometry_on_stable_particle_axis(kind):
    obj = {
        "parent": MolSys(n_atoms=4),
        "native": MolecularMechanics(),
        "typed": _typed(MolecularMechanics()),
    }[kind]
    data = _geometry()
    msm.set(obj, particle_parameters=data)
    data["virtual_sites"][0]["parent_indices"][0].reverse()
    read = msm.get(obj, particle_parameters=True)
    msm.set(obj, particle_parameters=read)
    read["distance_constraints"]["particle_indices"].fill(0)
    read["virtual_sites"][1]["weights"].fill(1)
    read["virtual_sites"][3]["local_position"][0, 0] = q(2.0, "nm")
    _check(obj)
    _check(msm.copy(obj))


def test_mixed_snapshots_and_empty_geometry_do_not_change_connectivity(tmp_path):
    parent = _parent()
    idx = parent.save_mechanical_parameters()
    fewer = _geometry()
    del fewer["virtual_sites"], fewer["distance_constraints"]
    msm.set(parent, particle_parameters=fewer)
    previous = parent.save_mechanical_parameters()
    msm.set(
        parent,
        particle_parameters=fewer | dict(virtual_sites=[], distance_constraints={}),
    )
    reordered = msm.permute_atoms(parent, [3, 2, 0, 1])
    path = tmp_path / "sites.h5msm"
    msm.convert(reordered, to_form=path)
    restored = msm.h5msm.read(path)
    assert msm.get(restored, n_bonds=True) == 0
    _check(restored.get_mechanical_parameters(idx), (5, 1, 2, 0))
    original = restored.get_mechanical_parameters(previous)
    assert "n_virtual_sites" not in inspect_pairs(original)
    assert "n_distance_constraints" not in inspect_pairs(original)
    current = inspect_pairs(restored)
    assert current["n_virtual_sites"] == current["n_distance_constraints"] == 0
    assert (
        current["particle_parameters_sha256"]
        != inspect_pairs(original)["particle_parameters_sha256"]
    )
    data = msm.get(restored, particle_parameters=True)
    assert data["virtual_sites"] == [] and data["distance_constraints"][
        "particle_indices"
    ].shape == (0, 2)
    msm.set(restored, particle_parameters=data)
    msm.set(restored, formal_charge=[1, 0, -1, 0])
    rejected, report = restored.get_mechanical_parameters(idx, return_report=True)
    assert rejected is None and report["reason"] == "changed_formal_charge"


@pytest.mark.parametrize(
    "pairs,distance",
    [
        ([[1, 0], [0, 1]], q([1.0, 1.0], "nm")),
        ([[1, 1]], q([1.0], "nm")),
        ([[1, 10]], q([1.0], "nm")),
        ([[0, True]], q([1.0], "nm")),
        ([[0, 5]], q([1.0], "nm")),
        ([[0, 1]], q([0.0], "nm")),
        ([[0, 1]], q([np.nan], "nm")),
        ([[0, 1]], q([1.0], "ps")),
        ([[0, 1]], q([1.0, 1.0], "nm")),
        ([[0, 1]], [0.1]),
    ],
)
def test_malformed_distance_constraints_are_atomic(pairs, distance):
    model = MolecularMechanics(particle_parameters=_geometry())
    bad = _geometry()
    bad["distance_constraints"] = dict(particle_indices=pairs, distance=distance)
    with pytest.raises(msm.ArgumentError):
        model.set_parameters(rigid_water=True, particle_parameters=bad)
    assert model.rigid_water is None
    _check(model)


@pytest.mark.parametrize(
    "index,changes",
    [
        (0, dict(kind="not_a_site")),
        (0, dict(unknown=True)),
        (0, dict(site_indices=[1])),
        (0, dict(site_indices=[5])),
        (0, dict(site_indices=[12])),
        (0, dict(site_indices=[True])),
        (0, dict(parent_indices=[[4, 2]])),
        (0, dict(parent_indices=[[0, 0]])),
        (0, dict(parent_indices=[[0, True]])),
        (0, dict(parent_indices=[[0, -1]])),
        (0, dict(parent_indices=[[0, 11]])),
        (0, dict(weights=[[1.0, 0.5]])),
        (0, dict(weights=[[False, 1]])),
        (1, dict(weights=[[0.5, 0.5]])),
        (1, dict(weights=[[np.nan, 0.0, 0.0]])),
        (2, dict(cross_weight=q([-2.0], "nm"))),
        (2, dict(cross_weight=[-2.0])),
        (2, dict(weights=[[0.0, np.inf]])),
        (2, dict(parent_indices=[[0, 1]])),
        (3, dict(origin_weights=[[0.0, 0.0, 0.0]])),
        (3, dict(x_weights=[[0.0, 0.0, 1.0]])),
        (3, dict(y_weights=[[-1.0, 0.5, 0.5]])),
        (3, dict(local_position=q([[1.0, 0.0]], "nm"))),
        (3, dict(parent_indices=[[0, 4, 2]])),  # 4 depends on 7, closing a cycle.
        (4, dict(translation=[[0.0, 0.0, 0.0]])),
        (4, dict(matrix=[np.ones((3, 3))])),
        (5, dict(translation=q([[0.0, 0.0, 0.0]], "nm"))),
        (5, dict(parent_indices=[[0, 1]])),
    ],
)
def test_invalid_site_does_not_replace_previous_definition(index, changes):
    model = MolecularMechanics(particle_parameters=_geometry())
    bad = _geometry()
    bad["virtual_sites"][index].update(changes)
    with pytest.raises(msm.ArgumentError):
        msm.set(model, particle_parameters=bad)
    _check(model)


def test_stored_layout_and_saved_geometry_are_checked():
    parent = _parent()
    parent.save_mechanical_parameters()
    typed = _typed(parent.molecular_mechanics)
    assert (
        typed.data["particle_parameters"]["schema"] == "molsysmt.particle_parameters@4"
    )
    for change in (
        lambda b: b.update(schema="molsysmt.particle_parameters@3"),
        lambda b: b["virtual_sites"][0].update(site_indices=np.array([5])),
        lambda b: b["virtual_sites"][2]["units"].update(cross_weight="nm"),
        lambda b: b["virtual_sites"][3].update(parent_indices=np.array([[0, 4, 2]])),
        lambda b: b["distance_constraints"].update(distance=np.array([1.0, 1.0, -1.0])),
    ):
        damaged = typed.copy()
        change(damaged.data["particle_parameters"])
        with pytest.raises(ValueError):
            msm.convert(damaged, to_form=NATIVE)
    for change in (
        lambda b: b["virtual_sites"].reverse(),
        lambda b: b["virtual_sites"][0].update(weights=np.array([[0.1, 0.9]])),
        lambda b: b["virtual_sites"][2].update(parent_indices=np.array([[0, 1, 2]])),
        lambda b: b["virtual_sites"][2].update(cross_weight=np.array([6.5])),
        lambda b: b["virtual_sites"][5].update(translation=np.zeros((1, 3))),
        lambda b: b["distance_constraints"].update(
            distance=np.array([0.1, 0.11, 0.15])
        ),
    ):
        damaged = typed.copy()
        change(damaged.data["parameter_sets"][0]["parameters"]["particle_parameters"])
        with pytest.raises(ValueError, match="digest"):
            msm.convert(damaged, to_form=NATIVE)


def test_recorda_reopens_geometry_counts_and_digest(tmp_path, monkeypatch):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    model = MolecularMechanics()
    _, view = model.set_parameters(particle_parameters=_geometry(), return_recorda=True)
    update = recorda.inspect_operation(view.journal_path, view.operation_id)
    facts = update.operations[0]["outputs"]["mechanics_update"]["settings"][
        "particle_parameters"
    ]
    typed, view = msm.convert(
        model, to_form=DICT, format_version="1.0", return_recorda=True
    )
    record = recorda.inspect_operation(view.journal_path, view.operation_id)
    projection = record.operations[0]["outputs"]["conversion_path"][-1][
        "mechanics_projection"
    ]
    assert projection["source_particles"] == facts
    assert facts["n_distance_constraints"] == 3 and facts["n_virtual_sites"] == 6
    assert facts["virtual_site_kind_counts"]["weighted_average"] == 2
    assert (
        facts["particle_parameters_sha256"]
        == inspect_pairs(typed)["particle_parameters_sha256"]
    )
    assert "parent_indices" not in str(facts)


def _system(mm):
    system = mm.System()
    for mass in [16.0, 1.0, 1.0] + [0.0] * 7:
        system.addParticle(mass)
    system.setDefaultPeriodicBoxVectors(
        [2.0, 0.0, 0.0], [0.0, 3.0, 0.0], [0.0, 0.0, 4.0]
    )
    return system


def _reference(mm):
    system = _system(mm)
    for a, b, distance in [(1, 0, 0.1), (0, 2, 0.1), (2, 1, 0.15)]:
        system.addConstraint(a, b, distance)
    system.setVirtualSite(4, mm.TwoParticleAverageSite(7, 0, 0.25, 0.75))
    system.setVirtualSite(5, mm.ThreeParticleAverageSite(0, 1, 2, 0.8, 0.1, 0.1))
    system.setVirtualSite(6, mm.OutOfPlaneSite(0, 2, 1, -0.3, 0.2, -6.5))
    system.setVirtualSite(
        7,
        mm.LocalCoordinatesSite(
            [0, 1, 2],
            [1.0, 0.0, 0.0],
            [-1.0, 0.5, 0.5],
            [0.0, -1.0, 1.0],
            [-0.04, 0.01, 0.055],
        ),
    )
    system.setVirtualSite(
        8, mm.SymmetrySite(1, [0, -1, 0], [1, 0, 0], [0, 0, 1], [0.1, 0.2, 0.0], False)
    )
    system.setVirtualSite(
        9, mm.SymmetrySite(2, [1, 0, 0], [0, 1, 0], [0, 0, 1], [0.25, 0.1, -0.1], True)
    )
    return system


def _reconstruct_fixture(mm, block):
    system = _system(mm)
    targets = block["distance_constraints"]
    for pair, distance in zip(
        targets["particle_indices"],
        magnitude(targets["distance"], to_unit="nm"),
        strict=True,
    ):
        system.addConstraint(*map(int, pair), float(distance))
    for group in block["virtual_sites"]:
        (i,) = group["site_indices"]
        parents = group["parent_indices"][0].tolist()
        kind = group["kind"]
        if kind == "weighted_average":
            constructor = {
                2: mm.TwoParticleAverageSite,
                3: mm.ThreeParticleAverageSite,
            }[len(parents)]
            rule = constructor(*parents, *group["weights"][0])
        elif kind == "out_of_plane":
            rule = mm.OutOfPlaneSite(
                *parents,
                *group["weights"][0],
                float(magnitude(group["cross_weight"], to_unit="1/nm")[0]),
            )
        elif kind == "local_coordinates":
            columns = [
                group[k][0].tolist()
                for k in ("origin_weights", "x_weights", "y_weights")
            ]
            rule = mm.LocalCoordinatesSite(
                parents,
                *columns,
                magnitude(group["local_position"], to_unit="nm")[0].tolist(),
            )
        else:
            fractional = kind == "fractional_symmetry"
            offsets = (
                group["translation"]
                if fractional
                else magnitude(group["translation"], to_unit="nm")
            )
            rule = mm.SymmetrySite(
                *parents, *group["matrix"][0].tolist(), offsets[0].tolist(), fractional
            )
        system.setVirtualSite(int(i), rule)
    return system


def _measure(mm, system):
    field = mm.CustomExternalForce("scale*(x*x+2*y*y+3*z*z)")
    field.addPerParticleParameter("scale")
    for i in range(4, 10):
        field.addParticle(i, [0.1 * i])
    system.addForce(field)
    context = mm.Context(
        system, mm.VerletIntegrator(0.001), mm.Platform.getPlatformByName("Reference")
    )
    xyz = np.zeros((10, 3))
    xyz[:3] = [[0.3, 0.4, 0.5], [0.396, 0.4, 0.5], [0.276, 0.492, 0.5]]
    context.setPositions(xyz)
    context.applyConstraints(1e-10)
    context.computeVirtualSites()
    state = context.getState(getPositions=True, getForces=True, getEnergy=True)
    nm = mm.unit.nanometer
    energy = mm.unit.kilojoule_per_mole
    return (
        state.getPositions(asNumpy=True).value_in_unit(nm),
        state.getForces(asNumpy=True).value_in_unit(energy / nm),
        state.getPotentialEnergy().value_in_unit(energy),
    )


def test_openmm_reference_distances_positions_and_parent_forces(tmp_path):
    mm = pytest.importorskip("openmm")
    if not hasattr(mm, "SymmetrySite"):
        pytest.skip("The full synthetic fixture requires OpenMM symmetry sites.")
    parent = _parent()
    parent.save_mechanical_parameters()
    path = tmp_path / "restored.h5msm"
    msm.convert(_typed(parent.molecular_mechanics), to_form=path)
    parent.molecular_mechanics = msm.convert(path, to_form=NATIVE)
    block = msm.get(parent.get_mechanical_parameters(0), particle_parameters=True)
    positions, forces, energy = _measure(mm, _reconstruct_fixture(mm, block))
    xyz, reference_forces, reference_energy = _measure(mm, _reference(mm))
    np.testing.assert_allclose(positions, xyz, atol=1e-12, rtol=0)
    np.testing.assert_allclose(forces, reference_forces, atol=1e-10, rtol=0)
    assert energy == pytest.approx(reference_energy, abs=1e-12, rel=0)
    assert np.all(np.linalg.norm(forces[:3], axis=1) > 0.01)
    lengths = np.linalg.norm(positions[[1, 0, 2]] - positions[[0, 2, 1]], axis=1)
    targets = np.array([0.1, 0.1, 0.15])
    np.testing.assert_allclose(
        magnitude(block["distance_constraints"]["distance"], to_unit="nm"),
        targets,
        atol=1e-16,
        rtol=0,
    )
    # OpenMM ReferenceConstraints stages SETTLE triangles in a float map.
    # Bound that rounding separately from the float64 interchange comparison.
    rounding = np.abs(targets.astype(np.float32).astype(np.float64) - targets)
    assert np.all(np.abs(lengths - targets) <= rounding + 1e-12)
    np.testing.assert_allclose(
        positions[9] - positions[2], [0.5, 0.3, -0.4], atol=1e-12
    )
    np.testing.assert_allclose(
        positions[4], 0.25 * positions[7] + 0.75 * positions[0], atol=1e-12
    )
    block["virtual_sites"][2]["parent_indices"][0] = [0, 1, 2]
    changed, changed_forces, _ = _measure(mm, _reconstruct_fixture(mm, block))
    assert np.linalg.norm(changed[6] - xyz[6]) > 0.01
    assert np.linalg.norm(changed_forces[:3] - forces[:3]) > 0.01
