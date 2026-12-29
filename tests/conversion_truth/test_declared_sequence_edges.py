"""Check sequence projections against tokens, record boundaries and source axes."""

from pathlib import Path

import pytest

import molsysmt as msm
from molsysmt._private.smonitor import (
    NotCompatibleConversionError,
    NotImplementedMethodError,
    NotWithThisFormError,
)

ONE, THREE = "string:amino_acids_1", "string:amino_acids_3"
SEQ, RECORD = "biopython.Seq", "biopython.SeqRecord"
FASTA, PIR = "file:fasta", "file:pir"
TEXT_EDGES = {(s, t) for s in (ONE, THREE) for t in (ONE, THREE, SEQ, RECORD)}
RECORD_EDGES = {
    (SEQ, SEQ),
    (RECORD, RECORD),
    (RECORD, FASTA),
    (RECORD, PIR),
    (FASTA, "molsysmt.Topology"),
    (PIR, "molsysmt.Topology"),
    (PIR, "molsysmt.MolSys"),
    (PIR, FASTA),
    *((s, t) for s in (FASTA, PIR) for t in (SEQ, RECORD, ONE, s)),
}
INVENTORY_EDGES = {
    (s, t)
    for s in (
        "molsysmt.MolSys",
        "molsysmt.Topology",
        "file:h5msm",
        "mdtraj.Topology",
        "mmcif.PdbxContainers.DataContainer",
    )
    for t in (ONE, THREE)
} | {("openmm.Topology", THREE), ("molsysmt.MolSys", SEQ), ("molsysmt.MolSys", RECORD)}
EDGES = TEXT_EDGES | RECORD_EDGES | INVENTORY_EDGES


def _run(source, target, item, route, **options):
    from molsysmt.form import _dict_modules, load_converter

    assert msm.get_form(item) == source
    if route == "direct":
        module = _dict_modules[source]
        return load_converter(module, module._convert_to[target])(item, **options)
    return msm.convert(item, to_form=target, **options)


@pytest.mark.parametrize("source,target", sorted(TEXT_EDGES))
@pytest.mark.parametrize("route", ["direct", "public"])
def test_selected_sequence_tokens(source, target, route):
    if target in (SEQ, RECORD):
        pytest.importorskip("Bio")
    item = "amino_acids_1:AGW" if source == ONE else "amino_acids_3:AlaGlyTrp"
    value = _run(source, target, item, route, group_indices=[2, 0, 2])
    if target in (SEQ, RECORD):
        assert msm.get_form(value) == target
        assert str(getattr(value, "seq", value)) == "WAW"
    elif source == target:
        assert value == (
            "amino_acids_1:WAW" if source == ONE else "amino_acids_3:TrpAlaTrp"
        )
    else:
        assert value == ("WAW" if target == ONE else "TrpAlaTrp")


def _records(tmp_path, form):
    path = tmp_path / ("source." + form.split(":")[1])
    path.write_text(
        ">same first\nAGW\n>same second\nLD\n"
        if form == FASTA
        else ">P1;same\nfirst\nAGW*\n>P1;same\nsecond\nLD*\n",
        encoding="utf-8",
    )
    return path


@pytest.mark.parametrize("source,target", sorted(RECORD_EDGES))
@pytest.mark.parametrize("route", ["direct", "public"])
def test_copy_metadata_and_multi_record_deliveries(tmp_path, source, target, route):
    seqio = pytest.importorskip("Bio.SeqIO")
    from Bio.Seq import Seq
    from Bio.SeqRecord import SeqRecord

    if source in (FASTA, PIR):
        item = _records(tmp_path, source)
        before = item.read_bytes()
    elif source == SEQ:
        item = Seq("AGW")
    else:
        item = SeqRecord(Seq("AGW"), id="named", name="source", description="first")
    options = {}
    if target in (FASTA, PIR):
        filename = tmp_path / ("out." + target.split(":")[1])
        options["output_filename"] = str(filename)
    result = _run(
        source, target, str(item) if isinstance(item, Path) else item, route, **options
    )
    if source in (FASTA, PIR):
        assert item.read_bytes() == before
    if target in (FASTA, PIR):
        assert Path(result).resolve() == filename.resolve()
        records = list(seqio.parse(filename, target.split(":")[1]))
        if source == target:
            assert filename.read_bytes() == before
        if source == RECORD:
            assert [(r.id, str(r.seq)) for r in records] == [("named", "AGW")]
            assert "first" in records[0].description
        else:
            assert [(r.id, str(r.seq)) for r in records] == [
                ("same", "AGW"),
                ("same", "LD"),
            ]
    elif source == target:
        assert result is not item
        assert msm.get_form(result) == target
        assert str(getattr(result, "seq", result)) == "AGW"
        if target == RECORD:
            assert (result.id, result.name, result.description) == (
                "named",
                "source",
                "first",
            )
    elif target in {"molsysmt.Topology", "molsysmt.MolSys"}:
        assert msm.get_form(result) == target
        if target == "molsysmt.MolSys":
            assert result.chemical_states is None
            assert result.structures.n_structures == 0
            result = result.topology
        assert result.n_atoms == 0
        assert result.groups["group_name"].tolist() == [
            "ALA",
            "GLY",
            "TRP",
            "LEU",
            "ASP",
        ]
        assert result.groups["molecule_index"].tolist() == [0, 0, 0, 1, 1]
        assert result.chain_groups == ((0, 1, 2), (3, 4))
        if source == FASTA:
            assert result.chains["chain_id"].tolist() == ["A", "B"]
            assert result.entities["entity_name"].tolist() == [
                "same first",
                "same second",
            ]
        else:
            assert result.chains["chain_id"].tolist() == ["same", "same"]
            assert result.entities["entity_name"].tolist() == ["first", "second"]
    else:
        assert isinstance(result, list)
        assert [str(getattr(v, "seq", v)) for v in result] == ["AGW", "LD"]
        if target == RECORD:
            assert [r.id for r in result] == ["same", "same"]
            assert [r.description.split()[-1] for r in result] == ["first", "second"]


@pytest.mark.parametrize("source,target", sorted(INVENTORY_EDGES))
@pytest.mark.parametrize("route", ["direct", "public"])
def test_inventory_projection_in_source_order(tmp_path, source, target, route):
    if target in (SEQ, RECORD):
        pytest.importorskip("Bio")
    files = msm.systems["Trp-Cage"]
    path = str(files["1l2y.pdb"])
    if source == "mdtraj.Topology":
        md = pytest.importorskip("mdtraj")
        item = md.load_frame(path, 0).topology
    elif source == "openmm.Topology":
        item = pytest.importorskip("openmm.app").PDBFile(path).topology
    elif source == "mmcif.PdbxContainers.DataContainer":
        pytest.importorskip("mmcif")
        item = msm.convert(files["1l2y.bcif.gz"], to_form=source)
    else:
        system = msm.convert(path, structure_indices=[0])
        if source == "file:h5msm":
            from molsysmt.form.molsysmt_MolSys.to_file_h5msm import to_file_h5msm

            item = str(tmp_path / "legacy.h5msm")
            to_file_h5msm(system, output_filename=item)
        else:
            item = system.topology if source == "molsysmt.Topology" else system
    value = _run(source, target, item, route)
    if target in (SEQ, RECORD):
        assert msm.get_form(value) == target
    expected = (
        "AsnLeuTyrIleGlnTrpLeuLysAspGlyGlyProSerSerGlyArgProProProSer"
        if target == THREE
        else "NLYIQWLKDGGPSSGRPPPS"
    )
    assert str(getattr(value, "seq", value)) == expected


@pytest.mark.parametrize(
    "source,target",
    [
        (FASTA, SEQ),
        (FASTA, ONE),
        (PIR, RECORD),
        (PIR, FASTA),
        (RECORD, FASTA),
        (RECORD, PIR),
        (RECORD, RECORD),
    ],
)
def test_partial_records_are_never_exported_as_whole(tmp_path, source, target):
    pytest.importorskip("Bio")
    from Bio.Seq import Seq
    from Bio.SeqRecord import SeqRecord

    item = (
        _records(tmp_path, source)
        if source in (FASTA, PIR)
        else SeqRecord(Seq("AGW"), id="one")
    )
    dest = (
        tmp_path / ("copy." + target.split(":")[1])
        if target in (FASTA, PIR)
        else target
    )
    if isinstance(dest, Path):
        dest.write_text("unchanged")
    report = msm.get_conversion_report(item, to_form=dest, selection=[2, 0, 2])
    assert report.outcome == "rejected"
    assert report.issues[0].kind == "unsupported_selection"
    with pytest.raises(NotImplementedMethodError):
        msm.convert(item, to_form=dest, selection=[2, 0, 2])
    if isinstance(dest, Path):
        assert dest.read_text() == "unchanged"


@pytest.mark.parametrize(
    "source,target",
    [
        (ONE, THREE),
        (THREE, RECORD),
        (SEQ, SEQ),
        (RECORD, PIR),
        (PIR, ONE),
        (FASTA, RECORD),
    ],
)
def test_structure_requests_rejected_before_any_sequence_writes(
    tmp_path, source, target
):
    pytest.importorskip("Bio")
    from Bio.Seq import Seq
    from Bio.SeqRecord import SeqRecord

    item = (
        _records(tmp_path, source)
        if source in (FASTA, PIR)
        else {
            ONE: "amino_acids_1:AG",
            THREE: "amino_acids_3:AlaGly",
            SEQ: Seq("AG"),
            RECORD: SeqRecord(Seq("AG")),
        }[source]
    )
    dest = tmp_path / "out.pir" if target == PIR else target
    report = msm.get_conversion_report(item, to_form=dest, structure_indices=[0])
    assert report.outcome == "rejected"
    assert report.issues[0].attribute == "structure_indices"
    with pytest.raises(NotWithThisFormError):
        msm.convert(item, to_form=dest, structure_indices=[0])
    assert not (tmp_path / "out.pir").exists()


@pytest.mark.parametrize("target", [FASTA, PIR])
def test_report_distinguishes_metadata_from_unsupported_axes(tmp_path, target):
    Seq = pytest.importorskip("Bio.Seq").Seq
    SeqRecord = pytest.importorskip("Bio.SeqRecord").SeqRecord
    item = SeqRecord(
        Seq("AGW"),
        id="one",
        annotations={"source": "derived"},
        letter_annotations={"confidence": [1, 2, 3]},
    )
    out = tmp_path / ("out." + target.split(":")[1])
    report = msm.get_conversion_report(item, to_form=out)
    assert report.is_lossy
    assert {"annotations", "letter_annotations"} <= {x.attribute for x in report.issues}
    with pytest.raises(NotCompatibleConversionError):
        msm.convert(item, to_form=out, strict=True)
    assert not out.exists()
    _, actual = msm.convert(item, to_form=out, return_report=True)
    assert actual == report
    assert item.annotations == {"source": "derived"}


def test_native_hub_projects_group_only_records_and_preserves_file_boundaries(tmp_path):
    pytest.importorskip("Bio")
    for source in ("amino_acids_1:AGW", "amino_acids_3:AceAlaGlyTrpNme"):
        system = msm.convert(source)
        assert system.topology.n_atoms == 0
        direct = msm.convert(source, to_form=RECORD)
        staged = msm.convert(system, to_form=RECORD)
        assert str(staged.seq) == str(direct.seq) == "AGW"
    path = _records(tmp_path, FASTA)
    records = msm.convert(path, to_form=RECORD)
    assert [(r.id, str(r.seq)) for r in records] == [("same", "AGW"), ("same", "LD")]
    whole = msm.convert(path)
    assert str(msm.convert(whole, to_form=RECORD).seq) == "AGWLD"
    assert whole.topology.chains.chain_id.tolist() == ["A", "B"]


@pytest.mark.parametrize(
    "source", ["mdtraj.Topology", "mdtraj.Trajectory", "file:h5msm"]
)
def test_sequence_matches_protein_atoms_in_mixed_181l(tmp_path, source):
    """Compare each route against the actual alpha carbon labels in 181L."""
    files = msm.systems["T4 lysozyme L99A"]
    labels = [
        line[17:20]
        for line in files["181l.pdb"].read_text().splitlines()
        if line.startswith("ATOM  ") and line[12:16].strip() == "CA" and line[21] == "A"
    ]
    assert len(labels) == 162
    letters = (
        "MNIFEMLRIDEGLRLKIYKDTEGYYTIGIGHLLTKSPSLNAAKSELDKAIGRNTNGVITK"
        "DEAEKLFNQDVDAAVRGILRNAKLKPVYDSLDAVRRAAAINMVFQMGETGVAGFTNSLRM"
        "LQQKRWDEAAVNLAKSRWYNQTPNRAKRVITTFRTGTWDAYK"
    )
    mol = msm.convert(files["181l.h5msm"])
    if source == "file:h5msm":
        from molsysmt.form.molsysmt_MolSys.to_file_h5msm import to_file_h5msm

        value = str(tmp_path / "legacy.h5msm")
        to_file_h5msm(mol, output_filename=value)
    else:
        pytest.importorskip("mdtraj")
        value = msm.convert(mol, to_form=source)
    topology = msm.convert(value, to_form="molsysmt.Topology")
    assert topology.n_groups > len(labels)
    for target, expected in [
        (ONE, letters),
        (THREE, "".join(x.title() for x in labels)),
    ]:
        assert msm.convert(topology, to_form=target) == expected
        assert msm.convert(value, to_form=target) == expected
    if source == "file:h5msm":
        assert (
            msm.convert(value, selection=[len(labels)], to_form=ONE) == "amino_acids_1:"
        )
        assert (
            msm.convert(value, selection=[161, len(labels), 0, 161], to_form=ONE)
            == "KMK"
        )
        assert (
            msm.convert(value, selection=[161, len(labels), 0, 161], to_form=THREE)
            == "LysMetLys"
        )
    else:
        top = value.topology if source == "mdtraj.Trajectory" else value
        positions = [next(iter(top.residue(i).atoms)).index for i in (161, 162, 0, 161)]
        assert (
            msm.convert(value, selection=[positions[1]], to_form=ONE)
            == "amino_acids_1:"
        )
        assert msm.convert(value, selection=positions, to_form=ONE) == "MK"
        assert msm.convert(value, selection=positions, to_form=THREE) == "MetLys"


@pytest.mark.parametrize("source", [FASTA, PIR])
def test_plain_sequence_reports_header_loss(tmp_path, source):
    pytest.importorskip("Bio")
    item = _records(tmp_path, source)
    for target in [ONE, SEQ]:
        results, report = msm.convert(item, to_form=target, return_report=True)
        assert [str(s) for s in results] == ["AGW", "LD"]
        assert report.is_lossy
        assert [i.attribute for i in report.issues] == ["record_header"]
        with pytest.raises(NotCompatibleConversionError):
            msm.convert(item, to_form=target, strict=True)


@pytest.mark.parametrize("capture", [True, False])
def test_recorda_reopens_unsupported_axis_without_sequence_contents(tmp_path, capture):
    import re

    recorda = pytest.importorskip("recorda")
    pytest.importorskip("Bio")
    source = _records(tmp_path, FASTA)
    path = tmp_path / "audit.jsonl"
    policy = recorda.CapturePolicy(profiles=["molecular_conversion"], outputs=capture)
    with recorda.session("sequence_axis", path=path, capture_policy=policy):
        with pytest.raises(NotImplementedMethodError) as err:
            msm.convert(source, selection=[0], to_form=SEQ, return_recorda=True)
    oid = re.search(r"operation_id=([0-9a-f-]+)", str(err.value.__notes__))[1]
    journal = recorda.inspect_operation(path, oid)
    assert journal.status == "failed"
    (op,) = journal.operations
    expected = dict(
        reason="unsupported_selection",
        source=FASTA,
        target=SEQ,
        scope="topology",
        fields=["selection"],
    )
    assert op["outputs"] == ({"rejection": expected} if capture else {})


@pytest.mark.parametrize("width", [1, 3])
@pytest.mark.parametrize("target", [ONE, THREE, "molsysmt.Topology", "molsysmt.MolSys"])
@pytest.mark.parametrize("indices", [[2, 0, 2], []])
def test_text_projection_preflight_and_execution_cover_selected_tokens(
    width, target, indices
):
    source = "amino_acids_1:BGW" if width == 1 else "amino_acids_3:AsxGlyTrp"
    report = msm.get_conversion_report(source, to_form=target, selection=indices)
    assert report.is_exhaustive and report.audited_scopes == ("all",)
    assert report.outcome == (
        "exact" if target == msm.get_form(source) else "equivalent"
    )
    value, actual = msm.convert(
        source, to_form=target, group_indices=indices, strict=True, return_report=True
    )
    assert actual == report
    if target in (ONE, THREE):
        assert value.removeprefix(target.removeprefix("string:") + ":") == (
            ("WBW" if target == ONE else "TrpAsxTrp") if indices else ""
        )
    else:
        topology = value.topology if target == "molsysmt.MolSys" else value
        assert topology.groups.group_name.tolist() == (
            ["TRP", "ASX", "TRP"] if indices else []
        )
        assert topology.n_atoms == 0


@pytest.mark.parametrize(
    "item,target,field,kept",
    [
        ("amino_acids_1:A?", THREE, "group_name", "Ala"),
        ("amino_acids_3:AlaGlyNme", ONE, "terminal_capping", "A"),
        ("amino_acids_3:AlaGlyNme", SEQ, "terminal_capping", "A"),
    ],
)
def test_preflight_reports_actual_sequence_loss_only_on_selected_groups(
    item, target, field, kept
):
    if target == SEQ:
        pytest.importorskip("Bio")
    report = msm.get_conversion_report(item, to_form=target)
    assert report.outcome == "lossy"
    assert {issue.attribute for issue in report.issues} == {field}
    with pytest.raises(NotCompatibleConversionError):
        msm.convert(item, to_form=target, strict=True)
    result, subset = msm.convert(
        item, to_form=target, selection=[0], strict=True, return_report=True
    )
    assert str(result) == kept and not subset.issues


@pytest.mark.parametrize(
    "item,target",
    [
        ("amino_acids_1:AG-", "molsysmt.Topology"),
        ("amino_acids_3:AlaGl", "molsysmt.MolSys"),
        ("amino_acids_3:AlaHid", ONE),
    ],
)
def test_unrepresentable_text_is_rejected_by_preview_and_adapter(item, target):
    report = msm.get_conversion_report(item, to_form=target)
    assert report.outcome == "rejected"
    assert report.issues[0].attribute == "group_name"
    with pytest.raises(msm.ArgumentError):
        msm.convert(item, to_form=target)


@pytest.mark.parametrize("source", [FASTA, PIR])
def test_record_scope_is_shared_for_readers_and_detached_for_mutable_results(
    tmp_path, monkeypatch, source
):
    seqio = pytest.importorskip("Bio.SeqIO")
    path = _records(tmp_path, source)
    parses = []
    parse = seqio.parse

    def counted(*args, **kwargs):
        parses.append(args[1])
        return parse(*args, **kwargs)

    monkeypatch.setattr(seqio, "parse", counted)
    (letters, sequences), reports = msm.convert(
        path, to_form=[ONE, SEQ], return_report=True
    )
    assert letters == [str(x) for x in sequences] == ["AGW", "LD"]
    assert all(report.is_lossy for report in reports)
    assert parses == [source.split(":")[1]]
    assert msm.get_conversion_report(path, to_form=[ONE, SEQ]) == reports
    assert parses == [source.split(":")[1]] * 2
    first, second = msm.convert(path, to_form=[RECORD, RECORD])
    first[0].annotations["changed"] = True
    assert "changed" not in second[0].annotations


def test_pir_annotations_require_explicit_acceptance_of_fasta_loss(tmp_path):
    pytest.importorskip("Bio")
    path = _records(tmp_path, PIR)
    out = tmp_path / "prior.fasta"
    out.write_text("previous content")
    report = msm.get_conversion_report(path, to_form=out)
    assert report.outcome == "lossy" and [i.attribute for i in report.issues] == [
        "annotations"
    ]
    with pytest.raises(NotCompatibleConversionError):
        msm.convert(path, to_form=out, strict=True)
    assert out.read_text() == "previous content"


@pytest.mark.parametrize("strict", [False, True])
def test_recorda_reports_cap_projection_and_strict_refusal(tmp_path, strict):
    import re

    recorda = pytest.importorskip("recorda")
    path = tmp_path / "sequence.jsonl"
    with recorda.session(
        "projection",
        path=path,
        capture_policy=recorda.CapturePolicy(profiles=["molecular_conversion"]),
    ):

        def project():
            return msm.convert(
                "amino_acids_3:AceAlaNme",
                to_form=ONE,
                strict=strict,
                return_report=True,
                return_recorda=True,
            )

        if strict:
            with pytest.raises(NotCompatibleConversionError) as err:
                project()
            oid = re.search(r"operation_id=([0-9a-f-]+)", str(err.value.__notes__))[1]
        else:
            (letters, report), receipt = project()
            assert letters == "A" and report.is_lossy
            oid = receipt.operation_id
    journal = recorda.inspect_operation(path, oid)
    assert journal.status == ("failed" if strict else "succeeded")
    (op,) = journal.operations
    expected = dict(
        source=THREE,
        target=ONE,
        fields=["terminal_capping"],
        scopes=["all"],
        outcome="lossy",
    )
    if strict:
        assert op["outputs"] == {"rejection": dict(reason="strict_loss", **expected)}
    else:
        assert op["outputs"]["sequence_preflight"] == expected


@pytest.mark.parametrize("kind,code", [("protein", "P1"), ("DNA", "D1"), ("RNA", "RL")])
def test_pir_representable_class_survives_strict_export(tmp_path, kind, code):
    seqio = pytest.importorskip("Bio.SeqIO")
    from Bio.Seq import Seq
    from Bio.SeqRecord import SeqRecord

    source = SeqRecord(
        Seq("AG"),
        id="id",
        name="id",
        description="",
        annotations={"molecule_type": kind, "PIR-type": code},
    )
    path = tmp_path / "record.pir"
    result, report = msm.convert(source, to_form=path, strict=True, return_report=True)
    read = seqio.read(result, "pir")
    assert read.annotations == source.annotations
    assert (read.id, read.name, read.seq) == (source.id, source.name, source.seq)
    assert not report.is_exhaustive and not report.is_lossy


@pytest.mark.parametrize("field", ["name", "annotations"])
def test_pir_merging_names_or_generalizing_fragment_code_requires_consent(
    tmp_path, field
):
    seqio = pytest.importorskip("Bio.SeqIO")
    from Bio.Seq import Seq
    from Bio.SeqRecord import SeqRecord

    source = SeqRecord(
        Seq("AG"), id="id", name="other" if field == "name" else "id", description=""
    )
    if field == "annotations":
        source.annotations = {"molecule_type": "protein", "PIR-type": "F1"}
    path = tmp_path / "record.pir"
    report = msm.get_conversion_report(source, to_form=path)
    assert [issue.attribute for issue in report.issues] == [field]
    with pytest.raises(NotCompatibleConversionError):
        msm.convert(source, to_form=path, strict=True)
    assert not path.exists()
    read = seqio.read(msm.convert(source, to_form=path), "pir")
    assert getattr(read, field) != getattr(source, field)


def test_fasta_identifier_with_spaces_is_truncated_by_header_reader(tmp_path):
    seqio = pytest.importorskip("Bio.SeqIO")
    from Bio.Seq import Seq
    from Bio.SeqRecord import SeqRecord

    source = SeqRecord(Seq("AG"), id="first suffix", description="")
    path = tmp_path / "record.fasta"
    report = msm.get_conversion_report(source, to_form=path)
    assert [issue.attribute for issue in report.issues] == ["id"]
    with pytest.raises(NotCompatibleConversionError):
        msm.convert(source, to_form=path, strict=True)
    assert not path.exists()
    assert seqio.read(msm.convert(source, to_form=path), "fasta").id == "first"
