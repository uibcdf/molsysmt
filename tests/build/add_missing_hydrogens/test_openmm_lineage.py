"""Check exact atom correspondence through the OpenMM pH route."""

import random
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import ArgumentError

openmm = pytest.importorskip("openmm")


@pytest.fixture
def heavy_peptide():
    return msm.convert(
        msm.systems["Met-enkephalin"]["met_enkephalin.pdb"], selection='atom_type!="H"'
    )


@pytest.fixture
def cpu_platform():
    try:
        platform = openmm.Platform.getPlatformByName("CPU")
    except openmm.OpenMMException:
        pytest.skip("The seeded policy requires the OpenMM CPU plugin.")
    if "Threads" not in platform.getPropertyNames():
        pytest.skip("The seeded policy requires per-context CPU thread control.")
    return platform


def _check_atom_map(source, result, *, attribute_policy=None):
    output, report = result["molecular_system"], result["report"]
    atom_map = report["atom_map"]
    retained = atom_map["source_to_output_atom_indices"]
    generated = report["generated_output_atom_indices"]
    np.testing.assert_array_equal(
        atom_map["output_to_source_atom_indices"][retained], np.arange(len(retained))
    )
    np.testing.assert_array_equal(
        atom_map["output_to_source_atom_indices"][generated], -1
    )
    np.testing.assert_array_equal(
        puw.get_value(output.structures.coordinates, to_unit="nm")[:, retained],
        puw.get_value(source.structures.coordinates, to_unit="nm"),
    )
    bonds = set(map(tuple, msm.get(output, bonded_atom_pairs=True)))
    for child, parent in zip(generated, report["generated_parent_output_atom_indices"]):
        assert tuple(sorted([child, parent])) in bonds
    expected = {"pH": 7.4, "variants": "automatic"}
    if attribute_policy is not None:
        expected["attribute_policy"] = attribute_policy
    assert report["parameters"] == expected
    assert report["source_structure_indices"].tolist() == [0]
    return output, atom_map


def test_seeded_openmm_placement_is_local_and_reproducible(
    heavy_peptide, cpu_platform, monkeypatch
):
    source = heavy_peptide
    source_coordinates = puw.get_value(
        source.structures.coordinates, to_unit="nm"
    ).copy()
    default = msm.build.add_missing_hydrogens(source, return_report=True)["report"]
    assert default["placement_policy"] == {
        "method": "openmm_default",
        "random_seed": None,
        "platform_selection": "openmm_default",
    }
    cpu_defaults = {
        name: cpu_platform.getPropertyDefaultValue(name)
        for name in cpu_platform.getPropertyNames()
    }
    random_state = random.getstate()
    numpy_state = np.random.get_state()

    def reject_global_random(*args, **kwargs):
        pytest.fail("Hydrogen placement accessed a process-wide random generator.")

    monkeypatch.setattr(random, "seed", reject_global_random)
    monkeypatch.setattr(random, "random", reject_global_random)
    monkeypatch.setattr(np.random, "seed", reject_global_random)

    baseline = msm.build.add_missing_hydrogens(
        source, random_seed=17, return_report=True
    )
    ready = Barrier(3)

    def place(seed):
        ready.wait(timeout=10)
        return msm.build.add_missing_hydrogens(
            source, random_seed=seed, return_report=True
        )

    with ThreadPoolExecutor(max_workers=3) as executor:
        first, other, second = executor.map(place, (17, 18, 17))
    positions = []
    for hit, seed in zip(
        (baseline, first, other, second), (17, 17, 18, 17), strict=True
    ):
        output, atom_map = _check_atom_map(source, hit)
        report = hit["report"]
        generated = report["generated_output_atom_indices"]
        assert len(generated) > 0
        assert report["selected_group_variants"] == default["selected_group_variants"]
        for key in (
            "source_to_output_atom_indices",
            "output_to_source_atom_indices",
            "parent_atom_pairs",
        ):
            np.testing.assert_array_equal(atom_map[key], default["atom_map"][key])
        policy = report["placement_policy"]
        assert policy["method"] == "seeded_openmm_cpu"
        assert policy["random_seed"] == seed
        assert policy["platform"] == "CPU"
        assert policy["platform_properties"]["Threads"] == "1"
        if "DeterministicForces" in cpu_defaults:
            assert policy["platform_properties"]["DeterministicForces"] == "true"
        output_nm = puw.get_value(output.structures.coordinates, to_unit="nm")
        positions.append(output_nm[:, generated].tobytes())

    assert positions[0] == positions[1] == positions[3]
    assert positions[0] != positions[2]
    np.testing.assert_array_equal(
        puw.get_value(source.structures.coordinates, to_unit="nm"), source_coordinates
    )
    assert random.getstate() == random_state
    current_numpy_state = np.random.get_state()
    np.testing.assert_array_equal(current_numpy_state[1], numpy_state[1])
    assert current_numpy_state[0] == numpy_state[0]
    assert current_numpy_state[2:] == numpy_state[2:]
    assert {
        name: cpu_platform.getPropertyDefaultValue(name) for name in cpu_defaults
    } == cpu_defaults


def test_seeded_openmm_placement_records_effective_policy(
    heavy_peptide, cpu_platform, tmp_path
):
    recorda = pytest.importorskip("recorda")
    if not hasattr(recorda, "call"):
        pytest.skip("The Recorda development API is required.")
    with recorda.session("hydrogen-placement", path=tmp_path / "full.jsonl"):
        result, view = msm.build.add_missing_hydrogens(
            heavy_peptide, random_seed=0, return_report=True, return_recorda=True
        )
    report = result["report"]
    facts = view.operations[0]["outputs"]["hydrogen_placement"]
    assert facts == {
        "engine": "OpenMM",
        "mode": "pH",
        "pH": 7.4,
        "openmm_version": report["software"]["openmm"],
        "placement_policy": report["placement_policy"],
        "n_added_atoms": len(report["generated_output_atom_indices"]),
    }
    policy = recorda.CapturePolicy(profiles=["molecular_preparation"], outputs=False)
    with recorda.session(
        "limited", path=tmp_path / "limited.jsonl", capture_policy=policy
    ):
        placed, limited = msm.build.add_missing_hydrogens(
            heavy_peptide, random_seed=0, return_recorda=True
        )
    assert limited.operations[0]["outputs"] == {}
    np.testing.assert_array_equal(
        puw.get_value(placed.structures.coordinates, to_unit="nm"),
        puw.get_value(result["molecular_system"].structures.coordinates, to_unit="nm"),
    )


def test_placement_seed_requires_nonnegative_integer_and_openmm_ph(heavy_peptide):
    for seed in (-1, True, 1.5):
        with pytest.raises(ArgumentError, match="nonnegative integer"):
            msm.build.add_missing_hydrogens(heavy_peptide, random_seed=seed)
    with pytest.raises(ArgumentError, match="requires OpenMM in pH mode"):
        msm.build.add_missing_hydrogens(heavy_peptide, engine="PDBFixer", random_seed=0)
    with pytest.raises(ArgumentError, match="requires OpenMM in pH mode"):
        msm.build.add_missing_hydrogens(
            heavy_peptide,
            pH=None,
            engine="RDKit",
            mode="fixed_chemical_state",
            random_seed=0,
        )


def test_openmm_lineage_composes_after_terminal_completion_with_181l():
    path = msm.systems["T4 lysozyme L99A"]["181l.pdb"]
    source = msm.convert(path, selection="molecule_type=='protein'")
    anchors = msm.select(source, selection="atom_name=='CA'")
    caps = msm.build.add_missing_terminal_cappings(source, return_report=True)
    result = msm.build.add_missing_hydrogens(
        caps["molecular_system"], return_report=True
    )
    output, atom_map = _check_atom_map(caps["molecular_system"], result)

    combined = msm.element.atom.compose_atom_maps([caps["report"], atom_map])
    mapped = combined["source_to_output_atom_indices"][anchors]
    assert len(mapped) == 162
    assert len(set(mapped)) == 162
    assert all(output.topology.atoms["atom_name"].iloc[mapped] == "CA")
    np.testing.assert_array_equal(
        puw.get_value(output.structures.coordinates, to_unit="nm")[:, mapped],
        puw.get_value(source.structures.coordinates, to_unit="nm")[:, anchors],
    )


def test_openmm_lineage_reordered_repeated_ids_and_noop():
    source = msm.convert(msm.systems["Met-enkephalin"]["met_enkephalin.pdb"])
    source = msm.remove(source, selection="atom_type=='H'")
    order = np.concatenate(
        [
            atoms.index.to_numpy()[::-1]
            for _, atoms in source.topology.atoms.groupby("group_index")
        ]
    )
    source = msm.permute_atoms(source, order)
    source.topology.atoms["atom_id"] = "repeated"
    result = msm.build.add_missing_hydrogens(source, return_report=True)
    output, atom_map = _check_atom_map(source, result)
    assert len(result["report"]["generated_output_atom_indices"]) > 0
    assert all(atom_map["source_atom_ids"] == "repeated")

    noop = msm.build.add_missing_hydrogens(output, return_report=True)
    _, noop_map = _check_atom_map(output, noop)
    assert noop["report"]["generated_output_atom_indices"].size == 0
    np.testing.assert_array_equal(
        noop_map["source_to_output_atom_indices"], np.arange(output.get_n_atoms())
    )
    with pytest.raises(ArgumentError, match="pH reports require OpenMM"):
        msm.build.add_missing_hydrogens(source, engine="MolSysMT", return_report=True)


@pytest.mark.parametrize("with_report", [False, True])
def test_openmm_projects_only_original_measurements_after_validating_map(
    heavy_peptide, cpu_platform, tmp_path, monkeypatch, with_report
):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "journal"))
    source = heavy_peptide
    values = np.arange(source.get_n_atoms(), dtype=float)[None, :]
    values[0, 2] = np.nan
    source.structures.b_factor = puw.quantity(values, "angstrom**2")
    source.structures.occupancy = values / 100
    before = puw.get_value(source.structures.b_factor, to_unit="nm**2").copy()
    policy = {"occupancy": "preserve", "b_factor": "preserve"}
    result, view = msm.build.add_missing_hydrogens(
        source,
        engine="OpenMM",
        attribute_policy=policy,
        return_report=with_report,
        random_seed=744,
        return_recorda=True,
    )
    out = result["molecular_system"] if with_report else result
    kept = np.flatnonzero(out.topology.atoms.atom_type != "H")
    new = np.flatnonzero(out.topology.atoms.atom_type == "H")
    assert new.size and (kept != np.arange(len(kept))).any()
    coverage = recorda.inspect_operation(
        view.journal_path, view.operation_id
    ).operations[0]["outputs"]["hydrogen_observations"]
    assert coverage["attribute_policy"] == policy
    for name in policy:
        assert coverage["structural_attributes"][name] == dict(
            status="partial", n_missing_entries=len(new) + 1
        )
    if with_report:
        _check_atom_map(source, result, attribute_policy=policy)
        assert (
            result["report"]["structural_attributes"]
            == coverage["structural_attributes"]
        )
        assert result["report"]["parameters"]["attribute_policy"] == policy
    for item in (
        out,
        msm.convert(msm.convert(out, to_form=str(tmp_path / "ph.h5msm"))),
    ):
        b = puw.get_value(item.structures.b_factor, to_unit="nm**2")
        np.testing.assert_array_equal(b[:, kept], before)
        np.testing.assert_array_equal(item.structures.occupancy[:, kept], values / 100)
        assert np.isnan(b[:, new]).all()
        assert np.isnan(item.structures.occupancy[:, new]).all()
    np.testing.assert_array_equal(
        puw.get_value(source.structures.b_factor, to_unit="nm**2"), before
    )


def test_partial_observations_need_a_verifiable_map(heavy_peptide):
    policy = {"occupancy": "preserve"}
    for engine, source in (
        ("PDBFixer", heavy_peptide),
        ("OpenMM", msm.extract(heavy_peptide, structure_indices=[0, 0])),
    ):
        with pytest.raises(ArgumentError):
            msm.build.add_missing_hydrogens(
                source, engine=engine, attribute_policy=policy
            )
