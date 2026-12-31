"""Keep declared local confidence distinct from the legacy B column."""

import numpy as np
import pytest
import smonitor.integrations
from mmcif.api.DataCategory import DataCategory

import molsysmt as msm
from tests.form.mmcif_PdbxContainers_DataContainer.test_primary_occupancy import (
    _as_file,
    _container,
)


def _prediction(mode="local", metric_id="2"):
    item = _container([[0.8, 1.0]])
    item.append(
        DataCategory(
            "ma_qa_metric",
            attributeNameList=["id", "mode", "type"],
            rowList=[["1", "global", "pLDDT"], ["2", mode, "pLDDT"]],
        )
    )
    item.append(
        DataCategory(
            "ma_qa_metric_local",
            attributeNameList=["metric_id", "metric_value"],
            rowList=[[metric_id, "98.3"]],
        )
    )
    return item


@pytest.fixture
def events(monkeypatch):
    captured = []
    monkeypatch.setattr(
        smonitor.integrations,
        "emit_from_catalog",
        lambda event, **options: (
            captured.append(event["code"])
            if event["code"].startswith("MSM-WARN-")
            else None
        ),
    )
    return captured


@pytest.mark.parametrize("form", ["container", "cif", "cif.gz", "bcif", "bcif.gz"])
def test_confidence_omission_is_audited_by_metric_id(tmp_path, form, events):
    source = _prediction()
    item = source if form == "container" else _as_file(source, tmp_path, form)
    target = "molsysmt.MolSys"
    with pytest.raises(msm.NotCompatibleConversionError, match="ma_qa_metric_local"):
        msm.convert(item, to_form=target, strict=True)
    assert not events
    system, report = msm.convert(item, to_form=target, return_report=True)
    assert report == msm.get_conversion_report(item, to_form=target)
    assert report.outcome == "lossy"
    assert "source_metadata" in report.audited_scopes
    assert any(i.attribute == "ma_qa_metric_local" for i in report.issues)
    assert events == ["MSM-WARN-IO-003"]
    # The source B values deliberately differ from the quality score.
    np.testing.assert_allclose(
        msm.pyunitwizard.get_value(
            msm.get(system, b_factor=True), to_unit="angstrom**2"
        ),
        [[20, 21]],
    )


@pytest.mark.parametrize("form", ["cif", "cif.gz", "bcif", "bcif.gz"])
def test_report_inspects_one_block_without_announcing_a_conversion(
    form, tmp_path, events, monkeypatch
):
    from molsysmt.native.bcif_file_handler import BinaryCifFileHandler
    from molsysmt.native.cif_file_handler import CifFileHandler

    source = _prediction()
    source.getObj("atom_site").setValue("+1", "pdbx_formal_charge", 0)
    path = _as_file(source, tmp_path, form)
    handler = BinaryCifFileHandler if form.startswith("b") else CifFileHandler
    read = handler.read_containers
    reads = []

    def observed(instance):
        reads.append(instance)
        return read(instance)

    monkeypatch.setattr(handler, "read_containers", observed)
    assert msm.has_attribute(path, "formal_charge")
    assert events == []
    for target in ("molsysmt.MolSys", "molsysmt.Structures"):
        reads.clear()
        report = msm.get_conversion_report(path, to_form=target)
        assert len(reads) == 1
        reference = msm.get_conversion_report(source, to_form=target)
        assert report.issues == reference.issues
        issues = {issue.attribute for issue in report.issues}
        assert "ma_qa_metric_local" in issues
        assert ("formal_charge" in issues) == (target == "molsysmt.Structures")
        assert events == []


@pytest.mark.parametrize("kind", ["experimental", "global", "foreign_metric"])
def test_b_range_alone_never_indicates_local_plddt(kind, events):
    item = _container([[0.8, 1.0]])
    if kind == "global":
        item = _prediction(mode="global")
    if kind == "foreign_metric":
        item = _prediction(metric_id="3")
    _, report = msm.convert(item, to_form="molsysmt.MolSys", return_report=True)
    assert all(i.attribute != "ma_qa_metric_local" for i in report.issues)
    assert not events


@pytest.mark.parametrize("native_reader", [False, True])
@pytest.mark.parametrize("form", ["cif", "cif.gz", "bcif", "bcif.gz"])
def test_conversion_records_block_evidence_without_copying_scores(
    tmp_path, monkeypatch, events, native_reader, form
):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    source = _as_file(_prediction(), tmp_path, form)
    series, record = msm.convert(
        source,
        to_form="molsysmt.Structures",
        cif_block_index=0 if native_reader else None,
        return_recorda=True,
    )
    path = record.operations[0]["outputs"]["conversion_path"]
    if native_reader:
        assert path[0]["cif_reader"] == {"engine": "rust", "data_block_index": 0}
    np.testing.assert_allclose(
        msm.pyunitwizard.get_value(series.b_factor, to_unit="angstrom**2"), [[20, 21]]
    )
    facts = [leg["modelcif_quality"] for leg in path if "modelcif_quality" in leg]
    assert facts == [
        dict(
            metric="pLDDT",
            scope="source_block",
            local_row_count=1,
            projection="omitted",
            b_iso_or_equiv="semantics_unverified",
        )
    ]
    assert events == ["MSM-WARN-IO-003"]
    assert recorda.inspect_operation(record.journal_path, record.operation_id) == record


def test_missing_b_is_independent_of_the_metric(events):
    item = _prediction()
    item.getObj("atom_site").removeAttribute("B_iso_or_equiv")
    molsys, report = msm.convert(item, to_form="molsysmt.MolSys", return_report=True)
    assert molsys.structures.b_factor is None
    assert any(i.attribute == "ma_qa_metric_local" for i in report.issues)
    assert not events
