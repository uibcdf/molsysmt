"""Qualifying the private CIF-to-Structures route against the public converter."""

import gzip

import numpy as np
import pytest
from mmcif.api.DataCategory import DataCategory
from mmcif.api.PdbxContainers import DataContainer
from mmcif.io.PdbxWriter import PdbxWriter

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import ArgumentError, FormatError
from molsysmt.form.file_cif._structures import read_structures
from tests.form.mmcif_PdbxContainers_DataContainer.test_primary_occupancy import (
    _container,
)
from tests.form.mmcif_PdbxContainers_DataContainer.test_structure_ids import (
    source_with_labels,
)


def _write_cif(container, path):
    blocks = container if isinstance(container, list) else [container]
    if ".bcif" in path.suffixes:
        from mmcif.io import IoAdapter

        plain = path.with_suffix("") if path.suffix == ".gz" else path
        assert IoAdapter().writeFile(
            str(plain),
            blocks,
            fmt="bcif",
            applyTypes=False,
            useStringTypes=True,
            copyInputData=True,
        )
        if plain != path:
            path.write_bytes(gzip.compress(plain.read_bytes()))
        return path
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "wt", encoding="utf-8") as stream:
        PdbxWriter(stream).write(blocks)
    return path


def _assert_value(observed, expected, unit=None):
    if expected is None:
        assert observed is None
    elif unit is None:
        np.testing.assert_array_equal(observed, expected)
    else:
        np.testing.assert_array_equal(
            puw.get_value(observed, to_unit=unit),
            puw.get_value(expected, to_unit=unit),
        )


def _assert_structures(observed, expected):
    for attribute, unit in (
        ("structure_id", None),
        ("coordinates", "nm"),
        ("occupancy", None),
        ("b_factor", "nm**2"),
        ("box", "nm"),
    ):
        _assert_value(getattr(observed, attribute), getattr(expected, attribute), unit)

    if expected.alternate_location is None:
        assert observed.alternate_location is None
    else:
        for result, reference in zip(
            observed.alternate_location, expected.alternate_location, strict=True
        ):
            assert set(result) == set(reference)
            for index in reference:
                assert set(result[index]) == set(reference[index])
                for label, unit in (
                    ("location_id", None),
                    ("occupancy", None),
                    ("atom_id", None),
                    ("coordinates", "nm"),
                    ("b_factor", "nm**2"),
                ):
                    _assert_value(result[index][label], reference[index][label], unit)
    if expected.bioassembly is None:
        assert observed.bioassembly is None
    else:
        assert observed.bioassembly.keys() == expected.bioassembly.keys()
        for key, expected_entry in expected.bioassembly.items():
            entry = observed.bioassembly[key]
            assert entry["chain_indices"] == expected_entry["chain_indices"]
            _assert_value(entry["rotations"], expected_entry["rotations"])
            for result, reference in zip(
                entry["translations"], expected_entry["translations"], strict=True
            ):
                _assert_value(result, reference, "nm")


@pytest.mark.parametrize(
    ("system", "name", "suffix"),
    [
        ("chicken villin HP35", "1vii", ".cif"),
        ("TcTIM", "1tcd", ".cif.gz"),
    ],
)
def test_direct_structures_match_real_cif_with_and_without_atom_selection(
    system, name, suffix, tmp_path
):
    container = msm.convert(
        msm.systems[system][f"{name}.bcif.gz"],
        to_form="mmcif.PdbxContainers.DataContainer",
    )
    path = _write_cif(container, tmp_path / f"{name}{suffix}")
    original = path.read_bytes()

    for selection, structures in [("all", "all"), ([15, 1], [0, 0])]:
        expected = msm.convert(
            path,
            to_form="molsysmt.Structures",
            selection=selection,
            structure_indices=structures,
        )
        observed = read_structures(
            path, atom_indices=selection, structure_indices=structures
        )
        _assert_structures(observed, expected)
    assert path.read_bytes() == original


@pytest.mark.parametrize("method", ["X-RAY DIFFRACTION", "SOLUTION NMR"])
def test_direct_structures_keep_variant_sites_and_apply_cell_policy(method, tmp_path):
    container = _container([[0.25, 0.75, "?"]], alternatives=True)
    sites = container.getObj("atom_site")
    sites.setValue("007", "pdbx_PDB_model_num", 0)
    sites.setValue("007", "pdbx_PDB_model_num", 1)
    sites.setValue("007", "pdbx_PDB_model_num", 2)
    sites.setValue("?", "B_iso_or_equiv", 1)
    container.append(
        DataCategory("exptl", attributeNameList=["method"], rowList=[[method]])
    )
    container.append(
        DataCategory(
            "cell",
            attributeNameList=[
                "length_a",
                "length_b",
                "length_c",
                "angle_alpha",
                "angle_beta",
                "angle_gamma",
            ],
            rowList=[["30.2", "31.6", "29.8", "92", "94", "80"]],
        )
    )
    path = _write_cif(container, tmp_path / "observations.cif")
    expected = msm.convert(
        path, to_form="molsysmt.Structures", selection=[0], structure_indices=[0, 0]
    )
    result = read_structures(path, atom_indices=[0], structure_indices=[0, 0])
    _assert_structures(result, expected)
    assert list(result.structure_id) == ["007", "007"]
    assert np.isnan(puw.get_value(result.b_factor)).all()
    assert (result.box is None) == ("NMR" in method)
    assert result.alternate_location[1][0]["atom_id"].tolist() == ["1", "2"]


def test_reordered_repeated_atoms_keep_their_alternates(tmp_path):
    source = _container([[0.25, 0.75, 1.0]], alternatives=True)
    path = _write_cif(source, tmp_path / "ordered.cif")
    selection = [1, 0, 0]
    for result in (
        read_structures(path, atom_indices=selection),
        msm.convert(source, to_form="molsysmt.Structures", selection=selection),
        msm.convert(path, to_form="molsysmt.Structures", selection=selection),
    ):
        np.testing.assert_allclose(result.occupancy, [[1.0, 0.75, 0.75]])
        sites = result.alternate_location[0]
        assert set(sites) == {1, 2}
        for index in (1, 2):
            assert sites[index]["atom_id"].tolist() == ["1", "2"]
        sites[1]["occupancy"][0] = 0.9
        assert sites[2]["occupancy"][0] == 0.25


def test_multiple_models_keep_model_labels_and_per_model_alternates(tmp_path):
    source = _container(
        [[0.4, 0.6, 1.0], [0.7, 0.3, 1.0], [0.1, 0.9, "?"]], alternatives=True
    )
    sites = source.getObj("atom_site")
    for rows, label in ((range(0, 3), "009"), (range(3, 6), "2"), (range(6, 9), "51")):
        for row in rows:
            sites.setValue(label, "pdbx_PDB_model_num", row)
    path = _write_cif(source, tmp_path / "models.cif")

    expected = msm.convert(
        path, to_form="molsysmt.Structures", structure_indices=[2, 0, 2]
    )
    result = read_structures(path, structure_indices=[2, 0, 2])
    _assert_structures(result, expected)
    assert result.structure_id.tolist() == ["51", "2", "51"]
    assert result.alternate_location[0][0]["atom_id"].tolist() == ["7", "8"]
    np.testing.assert_array_equal(
        puw.get_value(result.coordinates, to_unit="angstrom")[:, 0, 0],
        [31.0, 20.0, 31.0],
    )


def test_nmr_models_match_the_established_converter(tmp_path):
    source = msm.convert(
        msm.systems["Trp-Cage"]["1l2y.bcif.gz"],
        to_form="mmcif.PdbxContainers.DataContainer",
    )
    path = _write_cif(source, tmp_path / "1l2y.cif.gz")
    selection = [37, 0, 9, 37]
    expected = msm.convert(
        path, to_form="molsysmt.Structures", structure_indices=selection
    )
    result = read_structures(path, structure_indices=selection)
    _assert_structures(result, expected)
    assert result.structure_id.tolist() == ["38", "1", "10", "38"]
    assert result.coordinates.shape == (4, 304, 3)


def test_different_atom_inventories_can_be_read_as_independent_models(tmp_path):
    source = source_with_labels(["009", "2"])
    source.getObj("atom_site").data.pop()
    path = _write_cif(source, tmp_path / "different.cif")
    with pytest.raises(FormatError, match="different deposited atom axes"):
        read_structures(path)

    frames = read_structures(path, split_models=True, structure_indices=[1, 0, 1])
    assert [frame.structure_id.tolist() for frame in frames] == [
        ["009"],
        ["2"],
        ["009"],
    ]
    assert [frame.coordinates.shape for frame in frames] == [
        (1, 2, 3),
        (1, 1, 3),
        (1, 2, 3),
    ]
    assert frames[0] is not frames[2]
    assert read_structures(path, structure_indices=[0]).coordinates.shape == (1, 1, 3)


def test_models_with_nonunique_site_identity_cannot_share_an_axis(tmp_path):
    source = source_with_labels(["1", "2"])
    sites = source.getObj("atom_site")
    for row in (1, 3):
        sites.setValue("C1", "auth_atom_id", row)
        sites.setValue("C1", "label_atom_id", row)
        sites.setValue("C", "type_symbol", row)
    path = _write_cif(source, tmp_path / "ambiguous.cif")
    with pytest.raises(FormatError, match="nonunique deposited sites"):
        read_structures(path)
    assert len(read_structures(path, split_models=True)) == 2


def test_ensemble_atom_selection_keeps_only_applicable_assembly_operations(tmp_path):
    from tests.form.mmcif_PdbxContainers_DataContainer.test_bioassembly_generators import (
        _container as with_assembly,
    )

    source = source_with_labels(["5", "9"])
    sites = source.getObj("atom_site")
    for row in (1, 3):
        sites.setValue("B", "auth_asym_id", row)
        sites.setValue("B", "label_asym_id", row)
    source.getObj("struct_asym").append(["B", "1"])
    source = with_assembly(source, [["1", "A", "1"], ["1", "B", "2"]])
    path = _write_cif(source, tmp_path / "assembly.cif")

    result = read_structures(path, atom_indices=[1], structure_indices=[1, 0])
    expected = msm.convert(
        path, to_form="molsysmt.Structures", selection=[1], structure_indices=[1, 0]
    )
    _assert_structures(result, expected)
    assert result.bioassembly["1"]["chain_indices"] == [[0]]
    assert len(result.bioassembly["1"]["translations"]) == 1
    np.testing.assert_allclose(
        puw.get_value(result.bioassembly["1"]["translations"][0], to_unit="nm"),
        [1, 0, 0],
    )


@pytest.mark.parametrize("suffix", [".cif", ".cif.gz"])
def test_data_blocks_are_selected_or_returned_as_independent_results(
    tmp_path, monkeypatch, suffix
):
    import smonitor.integrations

    first = source_with_labels(["3", "17"])
    first.setName("First")
    last = source_with_labels(["8"])
    last.setName("Last")
    metadata = DataContainer("About")
    metadata.append(
        DataCategory("entry", attributeNameList=["id"], rowList=[["About"]])
    )
    path = _write_cif([first, metadata, last], tmp_path / f"blocks{suffix}")
    warnings = []
    monkeypatch.setattr(
        smonitor.integrations,
        "emit_from_catalog",
        lambda event, **options: warnings.append(event["code"]),
    )
    assert read_structures(path).structure_id.tolist() == ["3", "17"]
    assert warnings == ["MSM-WARN-IO-002"]
    assert read_structures(path, block_index=2).structure_id.tolist() == ["8"]
    blocks = read_structures(path, block_index="all")
    assert list(blocks) == ["First", "Last"]
    assert blocks["First"].coordinates.shape == (2, 2, 3)
    assert blocks["Last"].coordinates.shape == (1, 2, 3)
    assert warnings == ["MSM-WARN-IO-002"]
    with pytest.raises(FormatError, match="About.*no atom-site"):
        read_structures(path, block_index=1)
    with pytest.raises(ArgumentError, match="block indices"):
        read_structures(path, block_index=3)


@pytest.mark.parametrize("suffix", [".cif", ".cif.gz", ".bcif", ".bcif.gz"])
def test_public_selected_block_owns_atom_and_model_indices(tmp_path, suffix):
    first = source_with_labels(["1"])
    first.setName("First")
    second = source_with_labels(["4", "22"])
    second.setName("Second")
    rows = second.getObj("atom_site").data
    rows[:] = [rows[1], rows[0], rows[3], rows[2]]
    path = _write_cif([first, second], tmp_path / f"selection{suffix}")
    kwargs = dict(
        to_form="molsysmt.Structures", cif_block_index=1, structure_indices=[1, 0, 1]
    )

    by_index = msm.convert(path, selection=[1], **kwargs)
    by_name = msm.convert(path, selection='atom_name == "C1"', **kwargs)
    _assert_structures(by_index, by_name)
    assert by_index.structure_id.tolist() == ["22", "4", "22"]
    np.testing.assert_allclose(
        puw.get_value(by_name.coordinates, to_unit="angstrom")[:, 0, 0],
        [20.0, 10.0, 20.0],
        rtol=0,
        atol=1e-12,
    )
    audited, report = msm.convert(
        path, selection='atom_name == "C1"', return_report=True, **kwargs
    )
    _assert_structures(audited, by_index)
    assert report.from_form == f"file:{suffix[1:]}"
    assert report.to_form == "molsysmt.Structures"

    with pytest.raises(ArgumentError, match="block indices"):
        msm.convert(path, to_form="molsysmt.Structures", cif_block_index=2)
    with pytest.raises(ArgumentError, match="out-of-range structure indices"):
        msm.convert(
            path,
            to_form="molsysmt.Structures",
            cif_block_index=1,
            structure_indices=[2],
        )
    with pytest.raises(ArgumentError, match="out-of-range atom indices"):
        msm.convert(
            path, to_form="molsysmt.Structures", cif_block_index=1, selection=[2]
        )


def test_public_block_index_rejects_other_form_routes_and_invalid_values(tmp_path):
    container = source_with_labels(["1"])
    path = _write_cif(container, tmp_path / "input.cif")
    with pytest.raises(ArgumentError, match="native Structures"):
        msm.convert(path, to_form="mdtraj.Topology", cif_block_index=0)
    with pytest.raises(ArgumentError, match="requires one CIF"):
        msm.convert(container, to_form="molsysmt.Structures", cif_block_index=0)
    for position in (-1, True, 1.0, "first"):
        with pytest.raises(ArgumentError, match="nonnegative integer index"):
            msm.convert(path, to_form="molsysmt.Structures", cif_block_index=position)
    with pytest.raises(
        ArgumentError, match="either selection or explicit element indices"
    ):
        msm.convert(
            path,
            to_form="molsysmt.Structures",
            cif_block_index=0,
            selection=[0],
            atom_indices=[0],
        )
    with pytest.raises(ArgumentError, match="cif_split_models"):
        msm.convert(path, to_form="molsysmt.Structures", cif_split_models="yes")


def test_reporting_keeps_selected_model_from_a_block_with_distinct_atom_axes(tmp_path):
    source = source_with_labels(["3", "7"])
    source.getObj("atom_site").data.pop()
    path = _write_cif(source, tmp_path / "report.cif")
    arguments = dict(
        to_form="molsysmt.Structures", cif_block_index=0, structure_indices=[1]
    )

    direct = msm.convert(path, **arguments)
    audited, report = msm.convert(path, **arguments, return_report=True)
    _assert_structures(audited, direct)
    assert audited.coordinates.shape == (1, 1, 3)
    assert audited.structure_id.tolist() == ["7"]
    assert report.from_form == "file:cif"


@pytest.mark.parametrize("suffix", [".cif", ".cif.gz", ".bcif", ".bcif.gz"])
def test_public_all_blocks_resolve_their_own_selected_atoms(tmp_path, suffix):
    first = source_with_labels(["3", "12"])
    first.setName("First")
    metadata = DataContainer("Metadata")
    metadata.append(
        DataCategory("entry", attributeNameList=["id"], rowList=[["Metadata"]])
    )
    second = source_with_labels(["8", "21"])
    second.setName("Second")
    rows = second.getObj("atom_site").data
    rows[:] = [rows[1], rows[0], rows[3], rows[2]]
    path = _write_cif([first, metadata, second], tmp_path / f"collection{suffix}")
    args = dict(
        to_form="molsysmt.Structures",
        cif_block_index="all",
        structure_indices=[1, 0, 1],
    )

    numeric = msm.convert(path, selection=[0], **args)
    output, reports = msm.convert(
        path, selection='atom_name == "C1"', return_report=True, **args
    )
    assert list(output) == list(reports) == list(numeric) == ["First", "Second"]
    assert output["First"].structure_id.tolist() == ["12", "3", "12"]
    assert output["Second"].structure_id.tolist() == ["21", "8", "21"]
    np.testing.assert_allclose(
        puw.get_value(output["Second"].coordinates, to_unit="angstrom")[:, 0, 0],
        [20, 10, 20],
    )
    np.testing.assert_allclose(
        puw.get_value(numeric["Second"].coordinates, to_unit="angstrom")[:, 0, 0],
        [21, 11, 21],
    )
    assert reports["Second"].from_form == f"file:{suffix[1:]}"


@pytest.mark.parametrize("suffix", [".cif", ".cif.gz", ".bcif", ".bcif.gz"])
def test_public_split_selects_and_audits_each_distinct_model(tmp_path, suffix):
    source = source_with_labels(["3", "7"])
    sites = source.getObj("atom_site")
    sites.data.pop(2)
    path = _write_cif(source, tmp_path / f"distinct{suffix}")
    arguments = dict(
        to_form="molsysmt.Structures",
        cif_split_models=True,
        structure_indices=[1, 0, 1],
    )
    independent = msm.convert(path, **arguments)
    audited, reports = msm.convert(path, return_report=True, **arguments)
    selected = msm.convert(path, selection='atom_name == "O1"', **arguments)

    assert independent[0] is not independent[2]
    assert [value.structure_id.tolist() for value in independent] == [
        ["7"],
        ["3"],
        ["7"],
    ]
    assert [value.coordinates.shape for value in independent] == [
        (1, 1, 3),
        (1, 2, 3),
        (1, 1, 3),
    ]
    for exact, reference in zip(audited, independent, strict=True):
        _assert_structures(exact, reference)
    assert len(reports) == 3 and all(
        report.from_form == f"file:{suffix[1:]}" for report in reports
    )
    for value in selected:
        assert value.coordinates.shape == (1, 1, 3)
    np.testing.assert_allclose(
        [
            puw.get_value(value.coordinates, to_unit="angstrom")[0, 0, 0]
            for value in selected
        ],
        [21, 11, 21],
    )


def test_public_split_report_matches_nested_block_results(tmp_path):
    first = source_with_labels(["4", "9"])
    first.setName("First")
    second = source_with_labels(["21"])
    second.setName("Second")
    path = _write_cif([first, second], tmp_path / "nested.cif")
    arguments = dict(
        to_form="molsysmt.Structures", cif_block_index="all", cif_split_models=True
    )
    expected = msm.convert(path, **arguments)
    output, reports = msm.convert(path, return_report=True, **arguments)
    assert list(output) == list(reports) == ["First", "Second"]
    assert len(output["First"]) == len(reports["First"]) == 2
    assert len(output["Second"]) == len(reports["Second"]) == 1
    for block, models in output.items():
        for model, reference in zip(models, expected[block], strict=True):
            _assert_structures(model, reference)
    assert all(
        report.to_form == "molsysmt.Structures"
        for group in reports.values()
        for report in group
    )


def test_audited_block_collection_requires_unique_source_names(tmp_path, monkeypatch):
    from molsysmt.native.cif_file_handler import CifFileHandler

    first = source_with_labels(["3"])
    first.setName("Duplicate")
    second = source_with_labels(["8"])
    second.setName("duplicate")
    path = tmp_path / "blocks.cif"
    monkeypatch.setattr(CifFileHandler, "read_containers", lambda _: [first, second])
    with pytest.raises(FormatError, match="Duplicate CIF data block"):
        msm.convert(
            path,
            to_form="molsysmt.Structures",
            cif_block_index="all",
            return_report=True,
        )


@pytest.mark.parametrize("suffix", [".cif", ".cif.gz", ".bcif", ".bcif.gz"])
@pytest.mark.parametrize(
    ("selection", "engine"), [([0], "rust"), ('atom_name == "C1"', "py-mmcif")]
)
def test_public_block_uses_recorda_for_the_effective_parser(
    tmp_path, monkeypatch, selection, engine, suffix
):
    recorda = pytest.importorskip("recorda")
    if not hasattr(recorda, "call"):
        pytest.skip("Requires per-call provenance.")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    first = source_with_labels(["1"])
    first.setName("First")
    second = source_with_labels(["12"])
    second.setName("Second")
    path = _write_cif([first, second], tmp_path / f"blocks{suffix}")

    output, receipt = msm.convert(
        path,
        to_form="molsysmt.Structures",
        cif_block_index=1,
        selection=selection,
        return_recorda=True,
    )
    assert output.structure_id.tolist() == ["12"]
    first_leg = receipt.operations[0]["outputs"]["conversion_path"][0]
    assert first_leg["source_form"] == f"file:{suffix[1:]}"
    assert first_leg["cif_reader"] == {"engine": engine, "data_block_index": 1}
    assert (
        recorda.inspect_operation(receipt.journal_path, receipt.operation_id) == receipt
    )


def test_candidate_records_the_parser_and_observation_policy(tmp_path, monkeypatch):
    recorda = pytest.importorskip("recorda")
    if not hasattr(recorda, "call"):
        pytest.skip("Requires per-call provenance.")
    from molsysmt.form import file_cif

    def candidate(item, atom_indices, structure_indices, skip_digestion=False):
        return read_structures(item, atom_indices, structure_indices)

    monkeypatch.setitem(file_cif._convert_to, "molsysmt.Structures", candidate)
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    container = _container([[0.25, 0.75, 1]], alternatives=True)
    container.getObj("atom_site").setValue("?", "B_iso_or_equiv", 1)
    path = _write_cif(container, tmp_path / "observations.cif")
    structures, receipt = msm.convert(
        path, to_form="molsysmt.Structures", return_recorda=True
    )

    assert structures.occupancy.tolist() == [[0.75, 1.0]]
    leg = receipt.operations[0]["outputs"]["conversion_path"][0]
    assert leg["cif_reader"] == {"engine": "rust", "data_block_index": 0}
    assert leg["alternate_sites"]["nonfirst_primary_count"] == 1
    assert leg["cif_b_factor"]["missing_indices"] == [0]
    assert (
        recorda.inspect_operation(receipt.journal_path, receipt.operation_id) == receipt
    )


@pytest.mark.parametrize("suffix", [".cif", ".cif.gz", ".bcif", ".bcif.gz"])
@pytest.mark.parametrize(("audited", "engine"), [(False, "rust"), (True, "py-mmcif")])
def test_recorda_keeps_each_block_model_axis_and_measurement_coverage(
    tmp_path, monkeypatch, audited, engine, suffix
):
    recorda = pytest.importorskip("recorda")
    if not hasattr(recorda, "call"):
        pytest.skip("Requires per-call provenance.")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    first = source_with_labels(["3", "17"])
    first.setName("First")
    last = source_with_labels(["8"])
    last.setName("Last")
    last.getObj("atom_site").setValue("?", "B_iso_or_equiv", 1)
    metadata = DataContainer("About")
    metadata.append(
        DataCategory("entry", attributeNameList=["id"], rowList=[["About"]])
    )
    path = _write_cif([first, metadata, last], tmp_path / f"blocks{suffix}")

    value, receipt = msm.convert(
        path,
        to_form="molsysmt.Structures",
        cif_block_index="all",
        return_report=audited,
        return_recorda=True,
    )
    result = value[0] if audited else value
    assert list(result) == ["First", "Last"]
    reader = receipt.operations[0]["outputs"]["conversion_path"][0]["cif_reader"]
    assert reader["engine"] == engine
    assert reader["data_block_count"] == 3
    assert reader["skipped_block_indices"] == [1]
    first, last = reader["blocks"]
    assert first["data_block_index"] == 0
    assert first["models"] == {
        "source_count": 2,
        "indices": [0, 1],
        "axis": "deposited_atom_sites",
    }
    assert first["cif_b_factor"]["missing_count"] == 0
    assert last["data_block_index"] == 2
    assert last["cif_b_factor"]["missing_indices"] == [1]
    assert (
        recorda.inspect_operation(receipt.journal_path, receipt.operation_id) == receipt
    )


@pytest.mark.parametrize("suffix", ["cif", "cif.gz", "bcif", "bcif.gz"])
def test_explicit_structure_projection_needs_no_provider_table(
    tmp_path, suffix, monkeypatch
):
    source = _container([[1, "."], [0.5, 0.75]])
    path = _write_cif(source, tmp_path / f"direct.{suffix}")
    expected = msm.convert(
        path, to_form="molsysmt.Structures", structure_indices=[1, 0, 1]
    )

    def reject(*args, **kwargs):
        pytest.fail("Explicit coordinate projection built an external table")

    monkeypatch.setattr(DataCategory, "__init__", reject)
    monkeypatch.setattr(DataContainer, "__init__", reject)
    observed = msm.convert(
        path,
        to_form="molsysmt.Structures",
        cif_block_index=0,
        structure_indices=[1, 0, 1],
    )
    _assert_structures(observed, expected)
