"""Replay AFDB metadata with a labelled copy of the bundled 1VII coordinates."""

import json
from hashlib import sha256
from io import BytesIO
from pathlib import Path

import msgpack
import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import (
    FormatError,
    NotImplementedMethodError,
    NotWithThisFormError,
)

FORM = "string:alphafold_id"
NAME = "AF-P12345-F2"
ID = "alphafold_id:" + NAME + "-model_v4"
API = "https://alphafold.ebi.ac.uk/api/prediction/P12345"
FILES = "https://alphafold.ebi.ac.uk/files/"
SEQ = "MLSDEDFKAVFGMTRSAFANLPLWKQQNLKKEKGLF"
CONTAINER = "mmcif.PdbxContainers.DataContainer"
EDGES = {
    (FORM, target)
    for target in (
        FORM,
        "file:pdb",
        "file:bcif",
        "file:h5msm",
        CONTAINER,
        "molsysmt.MolSys",
        "molsysmt.Topology",
        "molsysmt.Structures",
        "mdtraj.Topology",
        "mdtraj.Trajectory",
        "openmm.Topology",
        "openmm.Modeller",
        "openmm.PDBFile",
        "string:amino_acids_1",
        "string:pdb_text",
    )
}


def descriptor(name=NAME, version=4):
    return {
        "modelEntityId": name,
        "uniprotAccession": "P12345",
        "latestVersion": version,
        "sequence": SEQ,
        "sequenceStart": 1,
        "sequenceEnd": len(SEQ),
        **{
            ext + "Url": f"{FILES}{name}-model_v{version}.{ext}"
            for ext in ["pdb", "bcif", "cif"]
        },
    }


@pytest.fixture(scope="module")
def payloads():
    # Change the entry and block labels only. This is a transport fixture,
    # not a predicted structure or a confidence reference.
    system = msm.systems["chicken villin HP35"]
    source = Path(system["1vii.bcif"]).read_bytes()
    document = msgpack.unpackb(source, raw=False)
    (block,) = document["dataBlocks"]
    block["header"] = NAME
    entry = next(c for c in block["categories"] if c["name"] == "_entry")
    encoding = entry["columns"][0]["data"]["encoding"][0]
    assert encoding["stringData"] == "1VII" and encoding["offsets"] == bytes([0, 4])
    encoding.update(stringData=NAME, offsets=bytes([0, len(NAME)]))
    return {
        descriptor()["bcifUrl"]: msgpack.packb(document, use_bin_type=True),
        descriptor()["pdbUrl"]: Path(system["1vii.pdb"]).read_bytes(),
    }


@pytest.fixture
def replay(monkeypatch, payloads):
    import urllib.request

    import molsysmt._private.download as provider

    calls = []
    first = descriptor("AF-P12345-F1", 6)
    first["sequence"] = "A" * len(SEQ)
    rows = [first, descriptor()]
    assets = payloads.copy()

    def respond(request, *args, **kwargs):
        url = request.full_url
        calls.append(url)
        response = BytesIO(
            json.dumps(rows).encode("utf-8") if url == API else assets[url]
        )
        response.status = 200
        return response

    def no_network(*args, **kwargs):
        pytest.fail("Unexpected network access outside the replay")

    monkeypatch.setattr(urllib.request, "urlopen", respond)
    monkeypatch.setattr(urllib.request, "urlretrieve", no_network)
    monkeypatch.setattr(provider, "urlopen", respond)
    return calls, rows, assets


@pytest.mark.parametrize("source,target", sorted(EDGES))
@pytest.mark.parametrize("direct", [False, True])
def test_replay_model(source, target, direct, replay, tmp_path):
    from tests.conversion_truth.test_declared_native_edges import _execute_direct

    if target.startswith(("mdtraj.", "openmm.")):
        pytest.importorskip(target.split(".")[0])
    calls, rows, assets = replay
    options = {}
    if target.startswith("file:"):
        options["output_filename"] = str(tmp_path / ("entry." + target.split(":")[1]))
    if direct:
        result = _execute_direct(source, target, ID, **options)
    else:
        result = msm.convert(ID, to_form=target, **options)
    assert msm.get_form(result) == target
    if target == FORM:
        assert calls == [] and result == ID
        return
    if target == "string:amino_acids_1":
        assert calls == [API]
        assert result == SEQ
        return
    key = "pdbUrl" if target == "file:pdb" else "bcifUrl"
    assert calls == [API, rows[1][key]]
    if target in {"file:pdb", "file:bcif"}:
        assert Path(result).read_bytes() == assets[calls[-1]]
    elif target == CONTAINER:
        assert (
            result.getName() == NAME and result.getObj("atom_site").getRowCount() == 596
        )
    elif target == "string:pdb_text":
        assert (
            sum(line.startswith(("ATOM  ", "HETATM")) for line in result.splitlines())
            == 596
        )
    elif target == "molsysmt.Structures":
        assert result.coordinates.shape == (1, 596, 3)
    elif target == "file:h5msm":
        import h5py

        with h5py.File(result) as archive:
            assert archive.attrs["version"] == "1.0"
        assert msm.get(msm.convert(result), n_atoms=True, n_groups=True) == [596, 36]
    else:
        t = getattr(result, "topology", result)
        if target.startswith("openmm."):
            assert (t.getNumAtoms(), t.getNumResidues()) == (596, 36)
        else:
            assert t.n_atoms == 596
            assert (t.n_residues if target.startswith("mdtraj.") else t.n_groups) == 36


def test_whole_accession_and_readonly_operations_are_local(replay, tmp_path):
    calls, _, _ = replay
    assert msm.copy(ID) == msm.extract(ID) == ID
    assert msm.has_attribute(ID, "occupancy", include_none=True)
    assert not msm.has_attribute(ID, "time")
    with pytest.raises(NotWithThisFormError):
        msm.set(ID, selection=[0], atom_name=["X"])
    for target in (FORM, CONTAINER, "file:bcif", "file:pdb", "string:amino_acids_1"):
        for axis in ("selection", "structure_indices"):
            kwargs = {axis: [0]}
            report = msm.get_conversion_report(ID, to_form=target, **kwargs)
            assert report.outcome == "rejected"
            assert report.issues[0].attribute == axis
            if target.startswith("file:"):
                kwargs["output_filename"] = str(tmp_path / ("out." + target[5:]))
            with pytest.raises(NotImplementedMethodError):
                msm.convert(ID, to_form=target, **kwargs)
    assert calls == [] and not list(tmp_path.iterdir())


def test_selected_version_and_legacy_fields(replay):
    calls, rows, _ = replay
    old = rows[1]
    old["entryId"] = old.pop("modelEntityId")
    old["uniprotSequence"] = old.pop("sequence")
    rows.insert(0, descriptor(version=5))
    assert msm.convert(ID, to_form="string:amino_acids_1") == SEQ
    with pytest.raises(FormatError):
        msm.convert(NAME, to_form="string:amino_acids_1")
    rows.pop(0)
    assert msm.convert(NAME, to_form="string:amino_acids_1") == SEQ
    assert calls == [API] * 3


@pytest.mark.parametrize(
    "problem",
    [
        "missing",
        "version",
        "fragment",
        "duplicate",
        "alias",
        "conflict",
        "accession",
        "asset",
        "empty",
        "bounds",
    ],
)
def test_missing_or_ambiguous_model_preserves_file(problem, replay, tmp_path):
    calls, rows, _ = replay
    model = rows[-1]
    if problem == "missing":
        rows.pop()
    if problem == "version":
        rows[-1] = descriptor(version=6)
    if problem == "fragment":
        model["modelEntityId"] = "AF-P12345-F3"
    if problem == "alias":
        model["entryId"] = "AF-P12345-F1"
    if problem == "duplicate":
        rows.append(model.copy())
    if problem == "conflict":
        model["uniprotSequence"] = "K" * len(SEQ)
    if problem == "accession":
        model["uniprotAccession"] = "P00001"
    if problem == "asset":
        model["bcifUrl"] = descriptor(version=6)["bcifUrl"]
    if problem == "empty":
        model.pop("sequence")
    if problem == "bounds":
        model["sequenceEnd"] += 3
    target = tmp_path / "out.bcif"
    target.write_bytes(b"preserve")
    with pytest.raises(FormatError):
        if problem in {"conflict", "empty", "bounds"}:
            msm.convert(ID, to_form="string:amino_acids_1")
        else:
            msm.convert(ID, to_form=str(target))
    assert target.read_bytes() == b"preserve"
    assert list(tmp_path.iterdir()) == [target]
    assert calls == [API]


def test_public_queries_and_iterators_use_one_snapshot_each(replay):
    calls, rows, _ = replay
    expected = msm.convert(msm.systems["chicken villin HP35"]["1vii.bcif"])
    ids = [8, 0, 8]
    values = msm.get(
        ID,
        element="atom",
        selection=ids,
        atom_id=True,
        coordinates=True,
        occupancy=True,
        b_factor=True,
        output_type="dictionary",
    )
    assert values["atom_id"] == ["9", "1", "9"]
    for key, unit in (("coordinates", "nm"), ("b_factor", "nm**2")):
        np.testing.assert_array_equal(
            puw.get_value(values[key], to_unit=unit),
            puw.get_value(getattr(expected.structures, key), to_unit=unit)[:, ids],
        )
    np.testing.assert_array_equal(
        values["occupancy"], expected.structures.occupancy[:, ids]
    )
    assert calls == [API, rows[-1]["bcifUrl"]]
    assert list(
        msm.Iterator(
            NAME, element="group", selection=[4, 2, 3], group_name=True, chunk=2
        )
    ) == [["GLU", "SER"], ["ASP"]]
    blocks = list(
        msm.Iterator(
            ID, selection=ids, coordinates=True, structure_indices=[0, 0], chunk=1
        )
    )
    assert len(blocks) == 2
    for block in blocks:
        np.testing.assert_array_equal(
            puw.get_value(block, to_unit="nm"),
            puw.get_value(expected.structures.coordinates, to_unit="nm")[:, ids],
        )
    assert calls == [API, rows[-1]["bcifUrl"]] * 3


def test_model_digest_and_selected_graph(replay, monkeypatch, tmp_path):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    calls, rows, assets = replay
    model, view = msm.convert(
        ID, selection=[0, 1, 3, 8], get_missing_bonds=False, return_recorda=True
    )
    assert model.topology.atoms.atom_id.tolist() == ["1", "2", "4", "9"]
    assert calls == [API, rows[-1]["bcifUrl"]]
    saved = recorda.inspect_operation(view.journal_path, view.operation_id)
    entry = saved.operations[0]["outputs"]["conversion_path"][-1]["alphafold_entry"]
    assert entry["model_id"] == NAME
    assert entry["model_version"] == 4
    assert entry["sha256"] == sha256(assets[calls[-1]]).hexdigest()
    assert entry["format"] == "bcif"
    assert msm.get(ID, n_atoms=True, n_bonds=True, get_missing_bonds=False) == [
        596,
        565,
    ]
    assert msm.get(ID, n_atoms=True, n_bonds=True) == [596, 602]


def test_model_getters_match_local_structure(replay):
    from molsysmt.form import string_alphafold_id as adapter
    from tests.form.string_pdb_id.test_offline_access import _check_entry_getters

    calls, rows, _ = replay
    local = msm.convert(msm.systems["chicken villin HP35"]["1vii.bcif"])
    _check_entry_getters(ID, adapter, local)
    assert calls == [API, rows[-1]["bcifUrl"]]
    assigned = set(msm.get_attributes(ID))
    assert {"coordinates", "occupancy", "b_factor", "bonded_atom_pairs"} <= assigned
    assert not assigned.intersection(
        {"time", "velocities", "box", "partial_charge", "alternate_location"}
    )
    assert calls == [API, rows[-1]["bcifUrl"]] * 2


def test_reject_an_unrelated_structure_at_the_advertised_url(replay):
    calls, rows, assets = replay
    url = rows[-1]["bcifUrl"]
    assets[url] = Path(msm.systems["chicken villin HP35"]["1vii.bcif"]).read_bytes()
    with pytest.raises(FormatError, match="does not match"):
        msm.convert(ID)
    assert calls == [API, url]


def test_exported_containers_are_independent(replay):
    calls, rows, _ = replay
    first, second = msm.convert(ID, to_form=[CONTAINER, CONTAINER])
    first.getObj("atom_site").setValue("999", "id", 0)
    assert str(second.getObj("atom_site").getValue("id", 0)) == "1"
    assert calls == [API, rows[-1]["bcifUrl"]]


def test_openmm_pdb_reader_rejects_no_inference_before_io(replay):
    from molsysmt._private.smonitor import NotCompatibleConversionError

    with pytest.raises(NotCompatibleConversionError):
        msm.convert(ID, to_form="openmm.PDBFile", get_missing_bonds=False)
    assert replay[0] == []


def test_h5msm_preserves_selected_atom_identity_and_geometry(replay, tmp_path):
    native = msm.convert(msm.systems["chicken villin HP35"]["1vii.bcif"])
    ids = [0, 2, 12, 23, 80, 203, 415, 580]
    path = tmp_path / "selected.h5msm"
    msm.convert(ID, to_form=str(path), selection=ids)
    reopened = msm.convert(path)
    np.testing.assert_array_equal(
        reopened.topology.atoms.atom_id, native.topology.atoms.atom_id[ids]
    )
    np.testing.assert_array_equal(
        puw.get_value(reopened.structures.coordinates, to_unit="nm"),
        puw.get_value(native.structures.coordinates, to_unit="nm")[:, ids],
    )


@pytest.mark.parametrize(
    "target",
    ["openmm.Topology", "mdtraj.Topology", "openmm.Modeller", "mdtraj.Trajectory"],
)
def test_engine_exports_preserve_selected_ids_and_bond_policy(replay, target):
    from tests.form.string_pdb_id.test_offline_access import _check_engine_topology

    pytest.importorskip(target.split(".")[0])
    calls, rows, _ = replay
    _check_engine_topology(ID, target)
    assert calls == [API, rows[-1]["bcifUrl"]] * 3


def test_advertised_cif_without_binary_resource(replay, hp35_cif_file):
    import re

    calls, rows, assets = replay
    row = rows[-1]
    del row["bcifUrl"]
    original = Path(hp35_cif_file).read_text()
    text = re.sub(r"(?im)^data_1vii\b", "data_" + NAME, original)
    text, hits = re.subn(r"(?im)^_entry\.id\s+1vii\b", "_entry.id " + NAME, text)
    assert hits == 1
    assets[row["cifUrl"]] = text.encode()
    expected = msm.convert(hp35_cif_file)
    actual = msm.convert(ID)
    assert calls == [API, row["cifUrl"]]
    assert expected.topology.atoms.equals(actual.topology.atoms)
    np.testing.assert_array_equal(
        puw.get_value(actual.structures.coordinates, to_unit="nm"),
        puw.get_value(expected.structures.coordinates, to_unit="nm"),
    )


def test_recorded_sequence_is_from_the_matched_descriptor(
    replay, monkeypatch, tmp_path
):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    calls, rows, _ = replay
    result, view = msm.convert(ID, to_form="string:amino_acids_1", return_recorda=True)
    assert result == SEQ and calls == [API]
    saved = recorda.inspect_operation(view.journal_path, view.operation_id)
    facts = saved.operations[0]["outputs"]["conversion_path"][-1]["alphafold_entry"]
    assert facts == {
        "accession": "P12345",
        "model_id": NAME,
        "version_requested": 4,
        "model_version": 4,
        "format": "sequence",
        "metadata_sha256": sha256(json.dumps(rows).encode()).hexdigest(),
        "n_positions": len(SEQ),
    }


@pytest.mark.parametrize("infer", [True, False])
def test_index_bounds_do_not_rebuild_a_simple_entry(replay, monkeypatch, infer):
    from importlib import import_module

    from molsysmt._private.smonitor import ArgumentError

    module = import_module(
        "molsysmt.form.mmcif_PdbxContainers_DataContainer.to_molsysmt_MolSys"
    )
    original = module.to_molsysmt_MolSys
    reads = []

    def observe(*args, **kwargs):
        reads.append(kwargs.get("get_missing_bonds", True))
        return original(*args, **kwargs)

    monkeypatch.setattr(module, "to_molsysmt_MolSys", observe)
    with pytest.raises(ArgumentError):
        msm.convert(ID, selection=[0, 596], get_missing_bonds=infer)
    assert reads == []
    system = msm.convert(ID, selection=[0, 8, 595], get_missing_bonds=infer)
    assert system.topology.atoms.atom_id.tolist() == ["1", "9", "596"]
    assert reads == [infer]


@pytest.mark.parametrize("infer", [True, False])
def test_bounds_follow_primary_sites_when_a_model_has_alternates(monkeypatch, infer):
    from molsysmt._private.smonitor import ArgumentError
    from molsysmt.form.string_alphafold_id import _entry
    from tests.form.mmcif_PdbxContainers_DataContainer.test_primary_occupancy import (
        _container,
    )

    # Three rows represent two atoms. The second row supplies the first atom.
    document = _container([[0.3, 0.7, 1.0]], alternatives=True)
    monkeypatch.setattr(_entry, "_read_container", lambda item: (document, {}))
    with pytest.raises(ArgumentError):
        msm.convert(ID, selection=[2], get_missing_bonds=infer)
    result = msm.convert(ID, selection=[0], get_missing_bonds=infer)
    assert result.topology.atoms.atom_id.tolist() == ["2"]
