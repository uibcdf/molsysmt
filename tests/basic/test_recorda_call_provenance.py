"""Recording native operations through the shared per-call journal boundary."""

import re
from pathlib import Path

import numpy as np
import pytest

import molsysmt as msm
from molsysmt.native import MolSys


def test_cookbook_executes_its_optional_recorda_example(recorda):
    page = (
        Path(__file__).resolve().parents[2]
        / "docs/content/user/cookbook/copying_disk_systems.md"
    )
    source = page.read_text().split("## Recording a molecular operation", 1)[1]
    code = re.search(
        r"```\{code-block\} python\n:caption:[^\n]+\n\n(.*?)\n```", source, re.S
    )[1]
    namespace = {}
    exec(compile(code, str(page), "exec"), namespace)
    view = namespace["operation"]
    assert recorda.inspect_operation(view.journal_path, view.operation_id) == view


@pytest.fixture
def recorda(tmp_path, monkeypatch):
    provider = pytest.importorskip("recorda")
    if not hasattr(provider, "call"):
        pytest.skip("The Recorda development API is required.")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "private"))
    return provider


def test_chemical_copy_and_edit_reopen_with_state_and_bond_axis(recorda):
    states = msm.ChemicalStates(n_atoms=3)
    states.append_state()
    states.add_bonds([[0, 1]])
    states.append_state()
    states.add_bonds([[1, 2]], chemical_state=1)
    wire, conversion = msm.convert(
        states, to_form="molsysmt.ChemicalStatesDict", return_recorda=True
    )
    _, edit = msm.set(
        wire,
        element="bond",
        selection=[0],
        chemical_state=1,
        bond_order=2,
        return_recorda=True,
    )
    for view in (conversion, edit):
        assert recorda.inspect_operation(view.journal_path, view.operation_id) == view
    (leg,) = conversion.operations[0]["outputs"]["conversion_path"]
    assert leg["source_form"] == "molsysmt.ChemicalStates"
    assert leg["target_form"] == "molsysmt.ChemicalStatesDict"
    outputs = edit.operations[0]["outputs"]
    assert outputs["selected_elements"] == {"bond": [0]}
    assert outputs["assignments"]["chemical_state"] == 1
    assert outputs["assignments"]["fields"]["bond_order"]["form"] == leg["target_form"]
    assert wire.get(element="bond", chemical_state=1, bond_order=True) == [2]
    assert states.get(element="bond", chemical_state=1, bond_order=True) == [None]


@pytest.fixture
def coordinate_file(tmp_path):
    path = tmp_path / "sample.pdb"
    path.write_text(
        "ATOM      1  N   ALA A   1       1.000   0.000   0.000  1.00  0.00           N\n"
        "ATOM      2  CA  ALA A   1       2.000   0.000   0.000  1.00  0.00           C\n"
        "ATOM      3  C   ALA A   1       3.000   0.000   0.000  1.00  0.00           C\n"
        "ATOM      4  O   ALA A   1       4.000   0.000   0.000  1.00  0.00           O\n"
        "END\n"
    )
    return path


def test_conversion_record_retains_actual_reader_axes_and_native_report(
    recorda, coordinate_file
):
    native = msm.convert(coordinate_file, selection=[0, 2], structure_indices=[0])
    assert type(native) is MolSys
    assert not (coordinate_file.parent / "private").exists()

    (converted, scientific_report), view = msm.convert(
        coordinate_file,
        selection=[0, 2],
        structure_indices=[0],
        return_report=True,
        return_recorda=True,
    )
    assert scientific_report.from_form == "file:pdb"
    assert scientific_report.to_form == "molsysmt.MolSys"
    assert msm.get(converted, element="atom", atom_name=True) == ["N", "C"]
    xyz = msm.get(converted, element="atom", coordinates=True)
    np.testing.assert_allclose(
        msm.pyunitwizard.get_value(xyz, to_unit="nm")[0, :, 0], [0.1, 0.3]
    )
    assert view.status == "succeeded"
    (operation,) = view.operations
    assert operation["name"] == "molsysmt.convert"
    np.testing.assert_array_equal(
        msm.pyunitwizard.get_value(converted.structures.coordinates, to_unit="nm"),
        msm.pyunitwizard.get_value(native.structures.coordinates, to_unit="nm"),
    )
    source = operation["inputs"]["molecular_system"]
    assert source["kind"] == "reference" and source["identifier"] == str(
        coordinate_file
    )
    (leg,) = operation["outputs"]["conversion_path"]
    assert leg["source_form"] == "file:pdb" and leg["target_form"] == "molsysmt.MolSys"
    assert leg["adapter"].endswith("to_molsysmt_MolSys")
    assert leg["adapter_indices"] == {"atom_indices": [0, 2], "structure_indices": [0]}
    assert recorda.inspect_operation(view.journal_path, view.operation_id) == view


def test_periodic_pdbfixer_import_records_selected_box(recorda, openmm_pdb_ensemble):
    pytest.importorskip("pdbfixer")
    structures = msm.convert(openmm_pdb_ensemble, to_form="molsysmt.Structures")
    result, view = msm.convert(
        [openmm_pdb_ensemble.topology, structures],
        to_form="pdbfixer.PDBFixer",
        selection=[3, 1, 3],
        structure_indices=[2],
        return_recorda=True,
    )
    assert result.topology.getNumAtoms() == 2
    assert recorda.inspect_operation(view.journal_path, view.operation_id) == view
    (leg,) = view.operations[0]["outputs"]["conversion_path"]
    assert leg["source_form"] == "openmm.Topology"
    assert leg["target_form"] == "pdbfixer.PDBFixer"
    assert leg["adapter_indices"]["atom_indices"] == [1, 3]
    assert leg["companion_box"] == {
        "source_form": "molsysmt.Structures",
        "structure_index": 2,
    }


def test_nested_requests_keep_the_same_session_and_exclude_sibling_calls(
    recorda, coordinate_file, tmp_path
):
    with recorda.session("notebook", path=tmp_path / "notebook.jsonl") as session:
        molsys = msm.convert(coordinate_file)
        with recorda.call("user.method", return_recorda=True) as parent:
            unchanged, extraction = msm.extract(
                molsys, copy_if_all=False, return_recorda=True
            )
            assert unchanged is molsys
            subset = msm.extract(molsys, selection=[2, 0], to_form="molsysmt.MolSys")
            assert msm.get(subset, element="atom", atom_name=True) == ["N", "C"]
        msm.extract(molsys)
    assert extraction.session_id == parent.record.session_id == session.id
    operations = parent.record.operations
    assert [event["name"] for event in operations] == [
        "user.method",
        "molsysmt.extract",
        "molsysmt.extract",
        "molsysmt.convert",
    ]
    assert (
        operations[1]["parent_id"] == operations[2]["parent_id"] == parent.operation_id
    )
    assert operations[3]["parent_id"] == operations[2]["id"]
    assert [event["id"] for event in extraction.operations] == [operations[1]["id"]]
    assert extraction.operations[0]["outputs"]["adapter_indices"] == {
        "atom_indices": "all"
    }
    assert operations[1]["inputs"]["molecular_system"]["reason"] == "unsupported_type"
    assert len(session.record.operations) == 6
    assert not (tmp_path / "private").exists()
    path = tmp_path / "notebook.jsonl"
    parent_view = recorda.inspect_operation(path, parent.operation_id)
    child_view = recorda.inspect_operation(path, extraction.operation_id)
    assert [op["id"] for op in parent_view.operations] == [
        op["id"] for op in operations
    ]
    assert child_view.operations == extraction.operations
    assert child_view.operations[0]["parent_id"] == parent_view.operation_id


def test_alignment_both_flags_use_one_alignment_and_retain_its_source_maps(
    recorda, monkeypatch
):
    align = pytest.importorskip("Bio.Align")
    provider_version = pytest.importorskip("Bio").__version__
    calls = []

    class CountingAligner(align.PairwiseAligner):
        def align(self, *args, **kwargs):
            calls.append(args)
            return super().align(*args, **kwargs)

    monkeypatch.setattr(align, "PairwiseAligner", CountingAligner)
    report, view = msm.topology.get_sequence_alignment(
        "ACDEFG",
        reference_molecular_system="ACDFG",
        return_report=True,
        return_recorda=True,
    )
    assert len(calls) == 1
    assert report["aligned_reference"] == "ACD-FG"
    assert report["reference_coverage"] == 1.0 and report["query_coverage"] == 5 / 6
    (operation,) = view.operations
    assert operation["outputs"]["alignment"]["engine_version"] == provider_version
    assert operation["outputs"]["alignment"]["alignment_index"] == 0
    assert operation["outputs"]["alignment_columns"]["reference_indices"] == [
        0,
        1,
        2,
        None,
        3,
        4,
    ]
    assert "ACDEFG" not in view.journal_path.read_text()
    native, _ = msm.topology.get_sequence_alignment(
        "ACDEFG", reference_molecular_system="ACDFG", return_recorda=True
    )
    assert native == ("ACDEFG", "ACD-FG")


def test_policy_and_output_axis_limits_use_the_provider_record(
    recorda, coordinate_file, tmp_path
):
    pytest.importorskip("Bio")
    policy = recorda.CapturePolicy(
        profiles=["sequence_alignment"], inputs=False, outputs=False
    )
    with recorda.session(
        "limited", path=tmp_path / "policy.jsonl", capture_policy=policy
    ):
        molsys, excluded = msm.convert(coordinate_file, return_recorda=True)
        assert molsys.get_n_atoms() == 4
        value, retained = msm.topology.get_sequence_alignment(
            "ACDEFG", reference_molecular_system="ACDFG", return_recorda=True
        )
    assert excluded.operation_id is None and excluded.operations == []
    assert excluded.status == "excluded_by_policy"
    assert value == ("ACDEFG", "ACD-FG")
    (operation,) = retained.operations
    assert operation["inputs"] == operation["outputs"] == {}
    assert (
        operation["capture"]["inputs"]
        == operation["capture"]["outputs"]
        == "omitted_by_policy"
    )

    seq = "amino_acids_1:" + "A" * 260
    report, bounded = msm.topology.get_sequence_alignment(
        seq, reference_molecular_system=seq, return_report=True, return_recorda=True
    )
    assert len(report["query_indices"]) == 260
    counts = bounded.operations[0]["outputs"]["alignment_columns"]
    assert (
        counts["query_indices"]
        == counts["reference_indices"]
        == {"count": 260, "status": "omitted_by_size"}
    )


def test_validation_failure_has_a_recoverable_journal(
    recorda, coordinate_file, tmp_path
):
    with pytest.raises(msm.ArgumentError) as ordinary:
        msm.extract(coordinate_file, structure_indices=[999])
    with pytest.raises(msm.ArgumentError) as caught:
        msm.extract(coordinate_file, structure_indices=[999], return_recorda=True)
    assert type(caught.value) is type(ordinary.value)
    (journal,) = (tmp_path / "private").glob("*.jsonl")
    note = next(note for note in caught.value.__notes__ if str(journal) in note)
    operation_id = re.search(r"operation_id=([0-9a-f-]+)", note)[1]
    view = recorda.inspect_operation(journal, operation_id)
    assert view.status == "failed" and view.operations[0]["name"] == "molsysmt.extract"


def test_previous_recorda_package_keeps_ordinary_calls_working(
    recorda, coordinate_file, monkeypatch
):
    monkeypatch.delattr(recorda, "call")
    assert msm.convert(coordinate_file).get_n_atoms() == 4
    with pytest.raises(msm.LibraryNotFoundError, match=r"recorda\.call"):
        msm.convert(coordinate_file, return_recorda=True)


@pytest.mark.parametrize("suffix", ["dcd", "xtc"])
def test_recorded_trajectory_read_distinguishes_source_runs_from_output_rows(
    recorda, tmp_path, mdtraj_selection_ensemble, suffix
):
    md = pytest.importorskip("mdtraj")
    path = tmp_path / ("ensemble." + suffix)
    mdtraj_selection_ensemble.save(str(path))
    result, view = msm.convert(
        path,
        to_form="molsysmt.Structures",
        selection=[3, 1],
        structure_indices=[4, 0, 1, 4],
        return_recorda=True,
    )
    (leg,) = view.operations[0]["outputs"]["conversion_path"]
    assert leg["adapter_indices"] == {
        "atom_indices": [3, 1],
        "structure_indices": [4, 0, 1, 4],
    }
    assert leg["trajectory_read"] == {
        "engine": "molsysmt.rust" if suffix == "xtc" else "mdtraj",
        "engine_version": msm.__version__ if suffix == "xtc" else md.__version__,
        "format": suffix,
        "source_intervals": 2,
        "distinct_structures": 3,
        "distinct_structures_without_box": 0,
        "output_structures": 4,
        "output_atoms": 2,
        "reordered_or_repeated": True,
        "empty_axis_probe": False,
    }
    np.testing.assert_allclose(
        msm.pyunitwizard.get_value(result.coordinates, to_unit="nm"),
        mdtraj_selection_ensemble.xyz[[4, 0, 1, 4]][:, [3, 1]],
        atol=1e-6,
    )
    assert recorda.inspect_operation(view.journal_path, view.operation_id) == view


def test_resident_trajectory_facts_and_pdb_label_copy(
    recorda, openmm_pdb_ensemble, tmp_path
):
    md = pytest.importorskip("mdtraj")
    source = openmm_pdb_ensemble
    original = list(source.topology.atoms())
    for i, atom in enumerate(original):
        atom.id = str(901 + i * 3)
    selection = [3, 0, 1, 0]
    rows = [2, 0, 2]
    direct, view = msm.convert(
        source,
        to_form="mdtraj.Trajectory",
        selection=selection,
        structure_indices=rows,
        return_recorda=True,
    )
    (leg,) = view.operations[0]["outputs"]["conversion_path"]
    assert leg["openmm_inventory"]["source_atom_indices"] == [0, 1, 3]
    assert leg["mdtraj_topology"]["serial_source"] == "atom.id"
    assert leg["mdtraj_trajectory"] == {
        "via": "molsysmt.Structures",
        "n_structures": 3,
        "length_unit": "nm",
        "periodic_box": True,
        "time_source": "output_index",
    }
    assert recorda.inspect_operation(view.journal_path, view.operation_id) == view
    native = msm.convert(
        source, to_form="molsysmt.MolSys", selection=selection, structure_indices=rows
    )
    via = msm.convert(native, to_form="mdtraj.Trajectory")
    for name, trajectory in [("direct", direct), ("native", via)]:
        serials = [a.serial for a in trajectory.topology.atoms]
        groups = [g.resSeq for g in trajectory.topology.residues]
        path = tmp_path / (name + ".pdb")
        _, view = msm.convert(trajectory, to_form=path, return_recorda=True)
        (leg,) = view.operations[0]["outputs"]["conversion_path"]
        assert leg["mdtraj_pdb"]["integer_labels_on_copy"] is (name == "native")
        assert recorda.inspect_operation(view.journal_path, view.operation_id) == view
        assert [a.serial for a in trajectory.topology.atoms] == serials
        assert [g.resSeq for g in trajectory.topology.residues] == groups
        reopened = md.load_pdb(str(path))
        assert [a.serial for a in reopened.topology.atoms] == [901, 904, 910]
        np.testing.assert_array_equal(reopened.unitcell_lengths, [[4, 5, 6]] * 3)
        np.testing.assert_allclose(reopened.xyz, direct.xyz, atol=5.1e-5, rtol=0)
    assert [atom.id for atom in original] == ["901", "904", "907", "910"]


def test_mdanalysis_record_lists_absent_series_and_source_frame(recorda):
    mda = pytest.importorskip("MDAnalysis")
    item = mda.Universe.empty(2, trajectory=True)
    result, view = msm.convert(
        item,
        to_form="molsysmt.Structures",
        structure_indices=[0, 0],
        return_recorda=True,
    )
    (leg,) = view.operations[0]["outputs"]["conversion_path"]
    facts = leg["mdanalysis_structures"]
    assert facts["n_structures"] == result.coordinates.shape[0] == 2
    assert facts["restored_frame"] == item.trajectory.frame == 0
    assert facts["fields"] == ["coordinates", "time"]
    assert facts["unavailable"] == ["velocities", "box"]
    assert result.velocities is result.box is None
    assert recorda.inspect_operation(view.journal_path, view.operation_id) == view
