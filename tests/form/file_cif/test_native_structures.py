"""Qualifying the private CIF-to-Structures route against the public converter."""

import gzip

import numpy as np
import pytest
from mmcif.api.DataCategory import DataCategory
from mmcif.io.PdbxWriter import PdbxWriter

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt.form.file_cif._structures import read_structures
from tests.form.mmcif_PdbxContainers_DataContainer.test_primary_occupancy import (
    _container,
)
from tests.form.mmcif_PdbxContainers_DataContainer.test_structure_ids import (
    source_with_labels,
)


def _write_cif(container, path):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "wt", encoding="utf-8") as stream:
        PdbxWriter(stream).write([container])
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
    system, name, suffix, tmp_path, monkeypatch
):
    from molsysmt.form.file_cif import _structures

    def fail_if_fallback(*args, **kwargs):
        pytest.fail("A single deposited model should use the direct path.")

    monkeypatch.setattr(_structures, "_read_with_provider", fail_if_fallback)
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


def test_multiple_models_use_existing_model_and_selection_semantics(
    tmp_path, monkeypatch
):
    from molsysmt.form.file_cif import _structures

    path = _write_cif(source_with_labels(["009", "2", "51"]), tmp_path / "models.cif")

    def fail_if_direct(*args, **kwargs):
        pytest.fail(
            "The direct path cannot certify chemical equivalence across models."
        )

    monkeypatch.setattr(_structures, "read_observations", fail_if_direct)
    expected = msm.convert(
        path, to_form="molsysmt.Structures", structure_indices=[2, 0, 2]
    )
    result = read_structures(path, structure_indices=[2, 0, 2])
    _assert_structures(result, expected)
    assert result.structure_id.tolist() == ["51", "2", "51"]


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
