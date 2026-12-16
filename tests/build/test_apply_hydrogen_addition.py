"""Check OpenMM placements against the independent native graph on both axes."""

from copy import deepcopy

import numpy as np
import pandas as pd
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import (
    ArgumentError,
    StructuralAttributeDropWarning,
    StructuralInconsistencyError,
)
from tests.native.test_preparation_history import assert_tree

pytest.importorskip("openmm")
POLICY = dict(occupancy="preserve", b_factor="preserve")


def xyz(system):
    return puw.get_value(system.structures.coordinates, to_unit="nm")


@pytest.fixture(scope="module")
def original():
    source = msm.convert(
        msm.systems["Met-enkephalin"]["met_enkephalin.pdb"], selection='atom_type!="H"'
    )
    source.topology.atoms["atom_id"] = [
        str(200 + 3 * i) for i in range(source.get_n_atoms())
    ]
    source.structures.occupancy[0, :2] = [0.0, np.nan]
    source.structures.b_factor = None
    addition = msm.build.add_missing_hydrogens(
        source, pH=7.4, return_report=True, random_seed=732
    )
    return source, addition


@pytest.fixture
def example(original):
    s, a = original
    return s.copy(), dict(
        molecular_system=a["molecular_system"].copy(), report=deepcopy(a["report"])
    )


def apply(source, addition, **options):
    return msm.build.apply_hydrogen_addition(
        source, addition, attribute_policy=POLICY, return_report=True, **options
    )


def test_selected_placement_uses_both_axes_and_survives_storage(example, tmp_path):
    source, addition = example
    before_history = source.chemical_states.get_preparation_history()
    engine = addition["molecular_system"]
    original = xyz(source).copy()
    positions = xyz(engine).copy()
    moved = positions[0] * 10 + np.arange(engine.get_n_atoms())[:, None] * 0.002 + 0.01
    supplied = puw.quantity(moved.copy(), "angstrom")
    old_bonds = source.chemical_states.get_bonds().copy()
    n = source.get_n_atoms()
    parents = np.array([0, 2])
    result = apply(source, addition, parent_selection=[2, 0, 2], coordinates=supplied)
    report = result["report"]
    output = result["molecular_system"]
    old = addition["report"]
    retained = old["atom_map"]["source_to_output_atom_indices"]
    assert np.any(np.diff(retained) > 1)
    # Independent parent assignments from the actual engine bonds.
    by_child = {}
    for i, j in msm.get(engine, bonded_atom_pairs=True):
        if i in retained and j not in retained:
            by_child[j] = np.flatnonzero(retained == i).item()
        elif j in retained and i not in retained:
            by_child[i] = np.flatnonzero(retained == j).item()
    attached = sorted(i for i, p in by_child.items() if p in parents)
    skipped = sorted(set(by_child) - set(attached))
    assert attached and skipped
    np.testing.assert_array_equal(
        report["selected_parent_source_atom_indices"], parents
    )
    np.testing.assert_array_equal(report["attached_addition_atom_indices"], attached)
    np.testing.assert_array_equal(report["skipped_addition_atom_indices"], skipped)
    assert report["coordinate_evidence"] == "supplied"
    assert report["structural_attributes"] == dict(
        occupancy=dict(status="partial", n_missing_entries=1 + len(attached)),
        b_factor=dict(status="absent", n_missing_entries=None),
    )
    path = str(tmp_path / "placed.h5msm")
    msm.h5msm.write(output, path)
    for system in [output, msm.h5msm.read(path)]:
        current = system.chemical_states.get_preparation_history()[-1]["report"]
        assert_tree(current, report)
        for key in ("atom_map", "addition_atom_map"):
            mapping = msm.element.atom.compose_atom_maps([current[key]])
            assert (
                mapping["n_output_atoms"] == system.get_n_atoms() == n + len(attached)
            )
        native = current["atom_map"]
        placed = current["addition_atom_map"]
        np.testing.assert_array_equal(
            native["source_to_output_atom_indices"], np.arange(n)
        )
        np.testing.assert_array_equal(
            native["output_to_source_atom_indices"],
            list(range(n)) + [-1] * len(attached),
        )
        np.testing.assert_array_equal(
            native["parent_atom_pairs"],
            [[by_child[i], n + k] for k, i in enumerate(attached)],
        )
        np.testing.assert_array_equal(
            placed["output_to_source_atom_indices"], np.r_[retained, attached]
        )
        np.testing.assert_array_equal(
            placed["source_to_output_atom_indices"][skipped], -1
        )
        np.testing.assert_array_equal(
            placed["source_to_output_atom_indices"][attached],
            np.arange(n, n + len(attached)),
        )
        np.testing.assert_array_equal(xyz(system)[:, :n], original)
        np.testing.assert_allclose(
            xyz(system)[0, n:], moved[attached] / 10, atol=1e-12, rtol=0
        )
        atoms = system.topology.atoms
        assert atoms.atom_id.iloc[:n].tolist() == source.topology.atoms.atom_id.tolist()
        assert atoms.atom_id.is_unique
        assert atoms.atom_type.iloc[n:].tolist() == ["H"] * len(attached)
        assert (
            atoms.atom_name.iloc[n:].tolist()
            == engine.topology.atoms.atom_name.iloc[attached].tolist()
        )
        assert atoms.group_index.iloc[n:].tolist() == [
            source.topology.atoms.group_index.iloc[by_child[i]] for i in attached
        ]
        np.testing.assert_array_equal(
            system.structures.occupancy[:, :n], source.structures.occupancy
        )
        assert np.isnan(system.structures.occupancy[:, n:]).all()
        assert system.structures.b_factor is None
        bonds = system.chemical_states.get_bonds()
        pd.testing.assert_frame_equal(
            bonds.loc[bonds.atom2_index < n, old_bonds.columns].reset_index(drop=True),
            old_bonds,
            check_dtype=False,
        )
        new = bonds.loc[bonds.atom2_index >= n].sort_values("atom2_index")
        assert new["bond_type"].tolist() == ["covalent"] * len(attached)
        np.testing.assert_array_equal(
            new[["atom1_index", "atom2_index"]], native["parent_atom_pairs"]
        )
    np.testing.assert_array_equal(xyz(engine), positions)
    np.testing.assert_array_equal(xyz(source), original)
    np.testing.assert_array_equal(puw.get_value(supplied, to_unit="angstrom"), moved)
    pd.testing.assert_frame_equal(source.chemical_states.get_bonds(), old_bonds)
    assert_tree(source.chemical_states.get_preparation_history(), before_history)
    report["atom_map"]["source_to_output_atom_indices"][0] = -1
    assert (
        output.chemical_states.get_preparation_history()[-1]["report"]["atom_map"][
            "source_to_output_atom_indices"
        ][0]
        == 0
    )


def test_all_and_empty_are_independent_and_preserve_the_placement(example):
    source, addition = example
    before_history = source.chemical_states.get_preparation_history()
    result = msm.build.apply_hydrogen_addition(
        source, addition, attribute_policy=POLICY
    )
    generated = addition["report"]["generated_output_atom_indices"]
    np.testing.assert_array_equal(
        xyz(result)[:, source.get_n_atoms() :],
        xyz(addition["molecular_system"])[:, generated],
    )
    for selection in ([], 'atom_name == "NO_SUCH_ATOM"'):
        empty = apply(source, addition, parent_selection=selection)
        assert empty["report"]["status"] == "unchanged"
        assert empty["molecular_system"] is not source
        np.testing.assert_array_equal(xyz(empty["molecular_system"]), xyz(source))
        np.testing.assert_array_equal(
            empty["report"]["skipped_addition_atom_indices"], generated
        )
    with pytest.raises(StructuralInconsistencyError):
        apply(result, addition)
    assert_tree(source.chemical_states.get_preparation_history(), before_history)


def test_selected_group_in_larger_system():
    source = msm.convert(
        msm.systems["Trp-Cage"]["1l2y.pdb"],
        selection='atom_type!="H"',
        structure_indices=[0],
    )
    addition = msm.build.add_missing_hydrogens(
        source, return_report=True, random_seed=732
    )
    trial = apply(source, addition, parent_selection="group_index == 4")
    n = source.get_n_atoms()
    assert trial["molecular_system"].get_n_atoms() > n
    assert set(trial["molecular_system"].topology.atoms.group_index.iloc[n:]) == {4}
    assert len(trial["report"]["skipped_addition_atom_indices"]) > 0


@pytest.mark.parametrize(
    "changed",
    [
        "source_id",
        "source_xyz",
        "source_chemistry",
        "parent",
        "child",
        "map",
        "name",
        "element",
        "bond",
        "placement",
        "missing",
        "pH",
    ],
)
def test_mismatched_additions_fail_before_attachment(example, changed):
    source, addition = example
    before_history = source.chemical_states.get_preparation_history()
    report = addition["report"]
    engine = addition["molecular_system"]
    index = report["generated_output_atom_indices"][0]
    if changed == "source_id":
        source.topology.atoms.at[0, "atom_id"] = "other"
    elif changed == "source_xyz":
        source.structures.coordinates = puw.quantity(xyz(source) + 0.01, "nm")
    elif changed == "source_chemistry":
        source.chemical_states._states[0].bonds.at[0, "bond_type"] = "dative"
    elif changed == "parent":
        report["generated_parent_source_atom_indices"][0] += 1
    elif changed == "child":
        report["generated_output_atom_indices"][0] = report[
            "generated_output_atom_indices"
        ][1]
    elif changed == "map":
        report["atom_map"]["output_to_source_atom_indices"][index] = 0
    elif changed == "name":
        engine.topology.atoms.at[index, "atom_name"] = "XH"
    elif changed == "element":
        engine.topology.atoms.at[index, "atom_type"] = "N"
    elif changed == "bond":
        engine.chemical_states._states[0].bonds.at[0, "atom1_index"] = 3
    elif changed == "placement":
        engine.structures.coordinates = puw.quantity(xyz(engine) + 0.01, "nm")
    elif changed == "missing":
        del report["projection_evidence"]
    elif changed == "pH":
        report["parameters"]["pH"] = 11
    with pytest.raises(StructuralInconsistencyError):
        apply(source, addition)
    assert_tree(source.chemical_states.get_preparation_history(), before_history)


@pytest.mark.parametrize(
    "invalid",
    [
        "short",
        "units",
        "unitless",
        "nan",
        "structures",
        "parent",
        "mask",
        "strict",
        "unreported",
    ],
)
def test_invalid_axes_and_attributes_are_rejected(example, invalid):
    source, addition = example
    before_history = source.chemical_states.get_preparation_history()
    coords = xyz(addition["molecular_system"]).copy()
    kwargs = dict(parent_selection=[0])
    if invalid == "short":
        kwargs["coordinates"] = puw.quantity(coords[:, 1:], "nm")
    elif invalid == "units":
        kwargs["coordinates"] = puw.quantity(coords, "ps")
    elif invalid == "unitless":
        kwargs["coordinates"] = coords
    elif invalid == "nan":
        coords[0, -1, 0] = np.nan
        kwargs["coordinates"] = puw.quantity(coords, "nm")
    elif invalid == "structures":
        kwargs["coordinates"] = puw.quantity(np.repeat(coords, 2, axis=0), "nm")
    elif invalid == "parent":
        kwargs["parent_selection"] = [source.get_n_atoms()]
    elif invalid == "mask":
        kwargs["parent_selection"] = [False, True]
    elif invalid == "strict":
        kwargs["attribute_policy"] = "strict"
    elif invalid == "unreported":
        addition = addition["molecular_system"]
    with pytest.raises((ArgumentError, StructuralInconsistencyError)):
        msm.build.apply_hydrogen_addition(source, addition, **kwargs)
    assert_tree(source.chemical_states.get_preparation_history(), before_history)


def test_projection_drops_mechanical_inventory_only_when_attaching(example):
    from tests.build.test_mechanical_inventory_expansion import _prepare

    source, addition = example
    _prepare(source)
    n = source.get_n_atoms()
    unchanged = apply(source, addition, parent_selection=[])
    assert unchanged["report"]["dropped_attributes"] == []
    assert (
        unchanged["molecular_system"].get_mechanical_parameters().n_particles == n + 1
    )
    with pytest.warns(StructuralAttributeDropWarning, match="particle_parameters"):
        result = apply(source, addition, parent_selection=[0])
    assert set(result["report"]["dropped_attributes"]) == {
        "particle_parameters",
        "parameter_sets",
    }
    mechanics = result["molecular_system"].molecular_mechanics
    assert mechanics.n_particles is None and mechanics.n_parameter_sets == 0
    assert source.get_mechanical_parameters().n_particles == n + 1


def test_recorda_receipt_tracks_attachment_without_full_coordinates(
    example, tmp_path, monkeypatch
):
    recorda = pytest.importorskip("recorda")
    if not hasattr(recorda, "call"):
        pytest.skip("The Recorda development API is required.")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    source, addition = example
    before_history = source.chemical_states.get_preparation_history()
    (result, view) = apply(source, addition, parent_selection=[0], return_recorda=True)
    facts = view.operations[0]["outputs"]["hydrogen_projection"]
    assert (
        facts["n_attached"]
        == result["molecular_system"].get_n_atoms() - source.get_n_atoms()
    )
    assert facts["n_skipped"] == len(result["report"]["skipped_addition_atom_indices"])
    assert facts["placement_policy"]["random_seed"] == 732
    assert facts["addition_evidence"] == addition["report"]["projection_evidence"]
    assert facts["coordinate_evidence"] == "placement"
    assert recorda.inspect_operation(view.journal_path, view.operation_id) == view
    assert_tree(source.chemical_states.get_preparation_history(), before_history)
