"""Check real deliveries and input requirements from the deferred-route audit."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import ArgumentError, NotCompatibleConversionError

EDGES = {
    ("openmm.Topology", "string:amino_acids_1"),
    ("openmm.Topology", "openmm.PDBFile"),
    ("biopython.Seq", "biopython.SeqRecord"),
    ("biopython.Seq", "file:fasta"),
    ("biopython.Seq", "file:pir"),
    ("string:smiles", "file:smi"),
    ("openmm.CharmmCrdFile", "openmm.CharmmCrdFile"),
    ("mmcif.PdbxContainers.DataContainer", "mdtraj.Trajectory"),
}


def test_sequence_respects_atom_selection_and_topology_order():
    app = pytest.importorskip("openmm.app")
    top = app.PDBFile(str(msm.systems["Trp-Cage"]["1l2y.pdb"])).topology
    assert msm.convert(top, to_form="string:amino_acids_1") == "NLYIQWLKDGGPSSGRPPPS"
    atoms = [a.index for a in top.atoms() if a.residue.index in (0, 2, 7)]
    assert (
        msm.convert(top, selection=atoms[::-1], to_form="string:amino_acids_1") == "NYK"
    )
    assert (
        msm.convert(top, group_indices=[0, 2, 7], to_form="string:amino_acids_3")
        == "AsnTyrLys"
    )


@pytest.mark.parametrize(
    "target",
    [
        "openmm.PDBFile",
        "string:pdb_text",
        "file:pdb",
        "openmm.Modeller",
        "openmm.Simulation",
    ],
)
def test_openmm_topology_requires_coordinates(target, tmp_path):
    app = pytest.importorskip("openmm.app")
    path = msm.systems["Trp-Cage"]["1l2y.pdb"]
    reader = app.PDBFile(str(path))
    top = reader.topology
    report = msm.get_conversion_report(top, to_form=target)
    assert report.outcome == "rejected"
    assert [(i.kind, i.attribute) for i in report.issues] == [
        ("missing_input", "coordinates")
    ]
    out = tmp_path / "refused.pdb"
    with pytest.raises(NotCompatibleConversionError, match="coordinates"):
        msm.convert(top, to_form=out if target == "file:pdb" else target)
    assert not out.exists()
    if target == "openmm.PDBFile":
        xyz = msm.get(path, coordinates=True, structure_indices=[2])
        obj, report = msm.convert(
            top, to_form=target, coordinates=xyz, return_report=True
        )
        assert report.outcome != "rejected"
        assert obj.topology.getNumAtoms() == 304
        np.testing.assert_allclose(
            msm.pyunitwizard.get_value(msm.get(obj, coordinates=True), to_unit="nm"),
            msm.pyunitwizard.get_value(xyz, to_unit="nm"),
            atol=0.00005,
        )


@pytest.mark.parametrize("target", ["file:top", "parmed.GromacsTopologyFile"])
def test_mdtraj_inventory_cannot_supply_parameters(target, tmp_path):
    md = pytest.importorskip("mdtraj")
    top = md.load_frame(str(msm.systems["Trp-Cage"]["1l2y.pdb"]), 0).topology
    out = tmp_path / "preserve.top"
    out.write_text("existing data\n")
    report = msm.get_conversion_report(top, to_form=target)
    assert report.outcome == "rejected"
    assert {i.attribute for i in report.issues if i.kind == "missing_input"} >= {
        "partial_charge",
        "atom_ff_type",
    }
    for dest in [target, out] if target == "file:top" else [target]:
        with pytest.raises(NotCompatibleConversionError, match="parameter"):
            msm.convert(top, to_form=dest)
    assert out.read_text() == "existing data\n"


@pytest.mark.parametrize("target", ["file:fasta", "file:pir", "biopython.SeqRecord"])
@pytest.mark.parametrize("named", [False, True])
def test_sequence_metadata_and_contents(tmp_path, target, named):
    BioSeq = pytest.importorskip("Bio.Seq")
    SeqIO = pytest.importorskip("Bio.SeqIO")
    original = BioSeq.Seq("ACDGK")
    kw = dict(id="chain_A", name="example", description="short chain") if named else {}
    if target.startswith("file:"):
        fmt = target.split(":")[1]
        path = tmp_path / ("seq." + fmt)
        msm.convert(original, to_form=target, output_filename=path, **kw)
        record = SeqIO.read(path, fmt)
        assert record.id == ("chain_A" if named else "sequence")
    else:
        record = msm.convert(original, to_form=target, **kw)
        if named:
            assert (record.name, record.id) == ("example", "chain_A")
    assert str(record.seq) == "ACDGK"
    if named:
        assert "short chain" in record.description


@pytest.mark.parametrize("name", [None, "ethanol"])
def test_smiles_metadata(tmp_path, name):
    out = tmp_path / "molecule.smi"
    msm.convert("smiles:CCO", to_form=out, **({"name": name} if name else {}))
    assert out.read_text() == ("CCO ethanol\n" if name else "CCO\n")
    with pytest.raises(ArgumentError):
        msm.convert("smiles:CCO", to_form=out, name="ethanol\nCC methane")


def test_charmm_crd_ownership():
    app = pytest.importorskip("openmm.app")
    crd = app.CharmmCrdFile(str(msm.systems["POPC"]["popc.crd"]))
    clone = msm.convert(crd, to_form="openmm.CharmmCrdFile")
    assert clone is not crd and clone.positions is not crd.positions
    assert clone.atomno == crd.atomno
    clone.atomno[0] = -1
    assert crd.atomno[0] != -1
    assert msm.convert(crd, to_form="openmm.CharmmCrdFile", copy_if_all=False) is crd


def test_cif_to_mdtraj_does_not_require_a_filename():
    md = pytest.importorskip("mdtraj")
    pytest.importorskip("mmcif")
    source = msm.convert(
        msm.systems["Trp-Cage"]["1l2y.bcif.gz"],
        to_form="mmcif.PdbxContainers.DataContainer",
    )
    traj = msm.convert(source, to_form="mdtraj.Trajectory", structure_indices=[2, 0, 2])
    assert isinstance(traj, md.Trajectory)
    assert traj.xyz.shape == (3, 304, 3)
    assert not np.array_equal(traj.xyz[0], traj.xyz[1])
    np.testing.assert_array_equal(traj.xyz[0], traj.xyz[2])


@pytest.mark.parametrize("capture", [False, True])
@pytest.mark.parametrize("case", ["coordinates", "parameters", "unresolved"])
def test_recorda_reports_conversion_requirements(tmp_path, case, capture):
    import re
    from pathlib import Path

    recorda = pytest.importorskip("recorda")
    pdb = str(msm.systems["Trp-Cage"]["1l2y.pdb"])
    if case == "coordinates":
        source = pytest.importorskip("openmm.app").PDBFile(pdb).topology
        target = "openmm.Modeller"
        expected = ("openmm.Topology", "structures", ["coordinates"])
    elif case == "parameters":
        source = pytest.importorskip("mdtraj").load_frame(pdb, 0).topology
        target = "file:top"
        expected = (
            "mdtraj.Topology",
            "molecular_mechanics",
            ["atom_ff_type", "partial_charge", "force_field_parameters"],
        )
    else:
        parmed = pytest.importorskip("parmed")
        source = tmp_path / "incomplete.top"
        original = (
            Path(__file__).parents[1]
            / "form/parmed_GromacsTopologyFile/data/two_copies.top"
        )
        source.write_text(original.read_text().replace("1 2 1 0.145 135000.0", "1 2 1"))
        target = "parmed.GromacsTopologyFile"
        expected = ("file:top", "molecular_mechanics", ["force_field_parameters"])

    path = tmp_path / "record.jsonl"
    policy = recorda.CapturePolicy(profiles=["molecular_conversion"], outputs=capture)
    with recorda.session("missing_inputs", path=path, capture_policy=policy):
        with pytest.raises(NotCompatibleConversionError) as failure:
            msm.convert(source, to_form=target, return_recorda=True)
    if case == "unresolved":
        assert isinstance(failure.value.__cause__, parmed.exceptions.ParameterError)
        assert "TPR" in str(failure.value)
    oid = re.search(r"operation_id=([0-9a-f-]+)", str(failure.value.__notes__))[1]
    journal = recorda.inspect_operation(path, oid)
    assert journal.status == "failed"
    (op,) = journal.operations
    expected_output = dict(
        reason="unresolved_parameters"
        if case == "unresolved"
        else "missing_conversion_inputs",
        source=expected[0],
        target=target,
        scope=expected[1],
        fields=expected[2],
    )
    assert op["outputs"] == ({"rejection": expected_output} if capture else {})


@pytest.mark.parametrize("extension", ["fasta", "pir"])
def test_sequence_file_respects_group_positions(extension, tmp_path):
    Seq = pytest.importorskip("Bio.Seq").Seq
    SeqIO = pytest.importorskip("Bio.SeqIO")
    original = Seq("ACDGK")
    path = tmp_path / f"selected.{extension}"
    msm.convert(original, to_form=path, selection=[4, 0, 4], id="test")
    reopened = SeqIO.read(path, extension)
    assert (reopened.id, str(reopened.seq)) == ("test", "KAK")
    assert str(original) == "ACDGK"
