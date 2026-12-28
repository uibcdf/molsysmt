"""Replay the PDB identifier routes at the HTTP boundary with local bytes."""

from hashlib import sha256
from io import BytesIO
from pathlib import Path

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import NotImplementedMethodError, NotWithThisFormError

FORM = "string:pdb_id"
ID = "pdb_id:1VII"
ENSEMBLE = "pdbid:1L2Y"
CONTAINER = "mmcif.PdbxContainers.DataContainer"
EDGES = {
    (FORM, target)
    for target in (
        FORM,
        "file:bcif",
        "file:bcif.gz",
        "file:cif",
        "file:cif.gz",
        "file:fasta",
        "file:h5msm",
        "file:pdb",
        "mdtraj.Topology",
        "mdtraj.Trajectory",
        CONTAINER,
        "molsysmt.MolSys",
        "molsysmt.Structures",
        "molsysmt.Topology",
        "openmm.Modeller",
        "openmm.PDBFile",
        "openmm.Topology",
        "pdbfixer.PDBFixer",
        "string:pdb_text",
    )
}


@pytest.fixture
def replay(monkeypatch, hp35_cif_file, hp35_cif_gz_file):
    import molsysmt._private.download as provider

    villin = msm.systems["chicken villin HP35"]
    payloads = {
        "https://models.rcsb.org/1vii.bcif.gz": Path(
            villin["1vii.bcif.gz"]
        ).read_bytes(),
        "https://models.rcsb.org/1vii.bcif": Path(villin["1vii.bcif"]).read_bytes(),
        "https://models.rcsb.org/1l2y.bcif.gz": Path(
            msm.systems["Trp-Cage"]["1l2y.bcif.gz"]
        ).read_bytes(),
        "https://files.rcsb.org/download/1vii.cif": Path(hp35_cif_file).read_bytes(),
        "https://files.rcsb.org/download/1vii.cif.gz": Path(
            hp35_cif_gz_file
        ).read_bytes(),
        "https://files.rcsb.org/download/1vii.pdb": Path(
            villin["1vii.pdb"]
        ).read_bytes(),
        # Sequence transcribed from the bundled PDB SEQRES records.
        "https://www.rcsb.org/fasta/entry/1vii": b">1VII_1|Chain A\nMLSDEDFKAVFGMTRSAFANLPLWKQQNLKKEKGLF\n",
    }
    requests = []

    def respond(request, timeout):
        requests.append(request.full_url)
        return BytesIO(payloads[request.full_url])

    monkeypatch.setattr(provider, "urlopen", respond)
    return requests, payloads


@pytest.mark.parametrize("source,target", sorted(EDGES))
@pytest.mark.parametrize("route", ["direct", "public"])
def test_replay_entry(source, target, route, replay, tmp_path):
    from tests.conversion_truth.test_declared_native_edges import _execute_direct

    if target.startswith(("mdtraj.", "openmm.", "pdbfixer.")):
        pytest.importorskip(target.split(".")[0])
    calls, payloads = replay
    options = {}
    if target.startswith("file:"):
        options["output_filename"] = str(tmp_path / ("entry." + target.split(":")[1]))
    if route == "direct":
        result = _execute_direct(source, target, ID, **options)
    else:
        result = msm.convert(ID, to_form=target, **options)
    assert msm.get_form(result) == target
    if target == FORM:
        assert result == ID
        assert calls == []
        return
    assert len(calls) == 1
    if target.startswith("file:") and target != "file:h5msm":
        suffix = target.split(":")[1]
        assert calls[0].endswith(
            "/1vii." + suffix if suffix != "fasta" else "/entry/1vii"
        )
        assert Path(result).read_bytes() == payloads[calls[0]]
        return
    if target == "pdbfixer.PDBFixer":
        assert calls[0].endswith("/1vii.pdb")
        assert result.source == calls[0]
    else:
        assert calls[0].endswith("/1vii.bcif.gz")
    if target == CONTAINER:
        assert result.getName().lower() == "1vii"
        assert result.getObj("atom_site").getRowCount() == 596
    elif target == "string:pdb_text":
        assert (
            sum(line.startswith(("ATOM  ", "HETATM")) for line in result.splitlines())
            == 596
        )
    elif target == "molsysmt.Structures":
        assert result.coordinates.shape == (1, 596, 3)
    elif target == "file:h5msm":
        import h5py

        with h5py.File(result, "r") as archive:
            assert archive.attrs["version"] == "1.0"
        assert msm.get(msm.convert(result), n_atoms=True, n_groups=True) == [596, 36]
    else:
        topology = getattr(result, "topology", result)
        if target.startswith(("openmm.", "pdbfixer.")):
            assert topology.getNumAtoms() == 596
            assert topology.getNumResidues() == 36
        else:
            assert topology.n_atoms == 596
            assert (
                topology.n_residues
                if target.startswith("mdtraj.")
                else topology.n_groups
            ) == 36


def test_entry_identity_and_declarations_are_offline(replay):
    calls, _ = replay
    key = "PDB_00001VII"
    assert msm.get_form(key) == FORM
    assert msm.copy(key) == msm.extract(key) == key
    assert msm.has_attribute(key, "occupancy", include_none=True)
    assert {"bonded_atom_pairs", "inner_bonded_atom_pairs", "occupancy"} <= set(
        msm.get_attributes(key, include_none=True)
    )
    for field in ("time", "velocities", "partial_charge"):
        assert not msm.has_attribute(key, field)
    for options in (
        {"atom_name": ["X"]},
        {"coordinates": puw.quantity(np.zeros((1, 1, 3)), "nm")},
    ):
        with pytest.raises(NotWithThisFormError):
            msm.set(key, selection=[1], structure_indices=[0], **options)
    assert calls == []


@pytest.mark.parametrize("target", [FORM, CONTAINER, "file:fasta"])
@pytest.mark.parametrize("axis", ["atom_indices", "structure_indices"])
def test_whole_entry_targets_do_not_silently_ignore_selection(
    target, axis, replay, tmp_path
):
    from tests.conversion_truth.test_declared_native_edges import _execute_direct

    calls, _ = replay
    path = tmp_path / "sequence.fasta"
    options = {"output_filename": str(path)} if target.startswith("file:") else {}
    path.write_bytes(b"preserve")
    with pytest.raises(NotImplementedMethodError):
        _execute_direct(FORM, target, ID, **{axis: [0]}, **options)
    assert not calls
    with pytest.raises(NotImplementedMethodError):
        key = "selection" if axis == "atom_indices" else axis
        msm.convert(ID, to_form=target, **{key: [0]}, **options)
    report = msm.get_conversion_report(ID, to_form=target, **{key: [0]})
    assert report.outcome == "rejected"
    assert report.issues[0].attribute == key
    assert not calls
    assert path.read_bytes() == b"preserve"


def test_grouped_get_respects_disabled_inference(replay):
    calls, _ = replay
    assert msm.get(ID, n_atoms=True, n_bonds=True, get_missing_bonds=False) == [
        596,
        565,
    ]
    assert msm.get(ID, n_atoms=True, n_bonds=True) == [596, 602]
    assert len(calls) == 2


def test_accession_aliases_and_fresh_reads(replay):
    calls, payloads = replay
    url = "https://models.rcsb.org/1vii.bcif.gz"
    assert (
        sha256(payloads[url]).hexdigest()
        == "f83178c87d20d4cc97058b0d06a2c6f30578d57053c5762b300f6ffa49994ac8"
    )
    for key in ("1VII", "PDB_00001VII", "PDB:1VII", ID):
        assert msm.get(key, n_atoms=True, n_groups=True) == [596, 36]
    assert calls == [url] * 4
    assert list(msm.select(ID, selection="atom_name=='CA' and group_index==0")) == [1]
    assert calls == [url] * 5


def test_grouped_and_direct_reads_match_local_observations(replay):
    from molsysmt.form import string_pdb_id as form

    calls, _ = replay
    native = msm.convert(msm.systems["chicken villin HP35"]["1vii.bcif.gz"])
    indices = [3, 1, 0, 3]
    actual = msm.get(
        ID,
        element="atom",
        selection=indices,
        atom_id=True,
        b_factor=True,
        occupancy=True,
        coordinates=True,
        output_type="dictionary",
    )
    assert len(calls) == 1
    assert actual["atom_id"] == ["4", "2", "1", "4"]
    np.testing.assert_array_equal(
        actual["occupancy"], native.structures.occupancy[:, indices]
    )
    for field, unit in (("b_factor", "nm**2"), ("coordinates", "nm")):
        np.testing.assert_array_equal(
            puw.get_value(actual[field], to_unit=unit),
            puw.get_value(getattr(native.structures, field), to_unit=unit)[:, indices],
        )
    assert form.get_atom_id_from_atom(ID, indices=indices) == actual["atom_id"]
    assert form.get_bonded_atom_pairs_from_group(ID, indices=[2, 0]) == msm.get(
        native, element="group", selection=[2, 0], bonded_atom_pairs=True
    )
    assert len(calls) == 3
    assigned = msm.get_attributes(ID)
    assert len(calls) == 4
    assert {"b_factor", "occupancy", "bonded_atom_pairs", "coordinates"} <= set(
        assigned
    )
    assert not {
        "velocities",
        "time",
        "box",
        "alternate_location",
        "partial_charge",
    } & set(assigned)


def test_structure_positions_and_observations(replay):
    from molsysmt.form import string_pdb_id as form

    calls, payloads = replay
    url = "https://models.rcsb.org/1l2y.bcif.gz"
    assert (
        sha256(payloads[url]).hexdigest()
        == "5d957e071343a8779ad3bae8d79e85f7271d29aa8ff078700b03a1f89fe65cc4"
    )
    rows, atoms = [37, 0, 37], [3, 1, 3]
    series = msm.convert(
        msm.systems["Trp-Cage"]["1l2y.bcif.gz"], to_form="molsysmt.Structures"
    )
    result = msm.convert(
        ENSEMBLE, to_form="molsysmt.Structures", selection=atoms, structure_indices=rows
    )
    assert calls == [url]
    assert list(result.structure_id) == list(series.structure_id[rows])
    coords = puw.get_value(series.coordinates, to_unit="nm")[rows][:, atoms]
    np.testing.assert_array_equal(
        puw.get_value(result.coordinates, to_unit="nm"), coords
    )
    factors = form.get_b_factor_from_atom(
        ENSEMBLE, indices=atoms, structure_indices=rows
    )
    np.testing.assert_array_equal(
        puw.get_value(factors, to_unit="nm**2"),
        puw.get_value(series.b_factor, to_unit="nm**2")[rows][:, atoms],
    )
    assert calls == [url] * 2


@pytest.mark.parametrize("route", ["direct", "public"])
def test_selected_entry_keeps_assembly_and_repeated_models_in_h5msm(
    replay, tmp_path, route
):
    from tests.conversion_truth.test_declared_native_edges import _execute_direct

    calls, _ = replay
    atoms, rows = [0, 1, 3, 8], [37, 0, 37]
    path = str(tmp_path / "projected.h5msm")
    if route == "direct":
        _execute_direct(
            FORM,
            "file:h5msm",
            ENSEMBLE,
            output_filename=path,
            atom_indices=atoms,
            structure_indices=rows,
        )
    else:
        msm.convert(ENSEMBLE, to_form=path, selection=atoms, structure_indices=rows)
    assert calls == ["https://models.rcsb.org/1l2y.bcif.gz"]
    source = msm.convert(msm.systems["Trp-Cage"]["1l2y.bcif.gz"])
    result = msm.convert(path)
    assert result.topology.atoms.atom_id.tolist() == ["1", "2", "4", "9"]
    assert list(result.structures.structure_id) == ["38", "1", "38"]
    assert result.structures.bioassembly
    for key, original in source.structures.bioassembly.items():
        assert (
            result.structures.bioassembly[key]["chain_indices"]
            == original["chain_indices"]
        )
    np.testing.assert_array_equal(
        result.structures.occupancy, source.structures.occupancy[rows][:, atoms]
    )
    for field, unit in (("coordinates", "nm"), ("b_factor", "nm**2")):
        np.testing.assert_array_equal(
            puw.get_value(getattr(result.structures, field), to_unit=unit),
            puw.get_value(getattr(source.structures, field), to_unit=unit)[rows][
                :, atoms
            ],
        )


def test_iterators_read_one_entry_each_and_keep_axis_order(replay):
    calls, _ = replay
    groups = msm.Iterator(
        ID, element="group", selection=[4, 2, 3], group_name=True, chunk=2
    )
    assert list(groups) == [["GLU", "SER"], ["ASP"]]
    assert len(calls) == 1
    rows, atoms = [37, 0, 37], [3, 1, 3]
    cursor = msm.Iterator(
        ENSEMBLE, selection=atoms, coordinates=True, structure_indices=rows, chunk=2
    )
    assert len(calls) == 2
    blocks = [puw.get_value(block, to_unit="nm") for block in cursor]
    assert [block.shape for block in blocks] == [(2, 3, 3), (1, 3, 3)]
    local = msm.convert(
        msm.systems["Trp-Cage"]["1l2y.bcif.gz"], to_form="molsysmt.Structures"
    )
    np.testing.assert_array_equal(
        np.concatenate(blocks),
        puw.get_value(local.coordinates, to_unit="nm")[rows][:, atoms],
    )
    assert len(calls) == 2


@pytest.mark.parametrize(
    "target",
    ["mdtraj.Topology", "openmm.Topology", "openmm.Modeller", "mdtraj.Trajectory"],
)
def test_engine_topologies_retain_ids_names_and_the_requested_graph(replay, target):
    pytest.importorskip(target.split(".")[0])
    calls, _ = replay
    _check_engine_topology(ID, target)
    assert len(calls) == 3


def _check_engine_topology(identifier, target):
    for infer, expected in ((False, 565), (True, 602)):
        result = msm.convert(identifier, to_form=target, get_missing_bonds=infer)
        topology = getattr(result, "topology", result)
        if target.startswith("mdtraj."):
            assert topology.n_bonds == expected
        else:
            assert topology.getNumBonds() == expected
    subset = msm.convert(identifier, to_form=target, selection=[0, 1, 3, 8])
    topology = getattr(subset, "topology", subset)
    if target.startswith("mdtraj."):
        names = [(str(a.serial), a.name) for a in topology.atoms]
    else:
        names = [(a.id, a.name) for a in topology.atoms()]
    assert names == [("1", "N"), ("2", "CA"), ("4", "O"), ("9", "H1")]


def test_recorda_identifies_the_successful_fallback_document(
    replay, monkeypatch, tmp_path
):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    calls, payloads = replay
    del payloads["https://models.rcsb.org/1vii.bcif.gz"]
    result, view = msm.convert(ID, selection=[0, 1, 3], return_recorda=True)
    assert result.topology.atoms.atom_id.tolist() == ["1", "2", "4"]
    assert calls == [
        "https://models.rcsb.org/1vii.bcif.gz",
        "https://models.rcsb.org/1vii.bcif",
    ]
    saved = recorda.inspect_operation(view.journal_path, view.operation_id)
    path = saved.operations[0]["outputs"]["conversion_path"]
    (source,) = [leg["pdb_entry"] for leg in path if "pdb_entry" in leg]
    assert source == {
        "accession": "1vii",
        "format": "bcif",
        "failed_formats": ["bcif.gz"],
        "sha256": sha256(payloads[calls[1]]).hexdigest(),
    }


def test_public_containers_share_retrieval_but_not_mutations(replay):
    calls, _ = replay
    first, second = msm.convert(ID, to_form=[CONTAINER, CONTAINER])
    assert len(calls) == 1
    first.getObj("atom_site").setValue("999", "id", 0)
    assert str(second.getObj("atom_site").getValue("id", 0)) == "1"


@pytest.mark.parametrize("target", ["openmm.PDBFile", "pdbfixer.PDBFixer"])
def test_pdb_readers_refuse_to_claim_deposited_only_bonds(replay, target):
    from molsysmt._private.smonitor import NotCompatibleConversionError

    calls, _ = replay
    with pytest.raises(NotCompatibleConversionError):
        msm.convert(ID, to_form=target, get_missing_bonds=False)
    assert calls == []


def test_fasta_download_failure_preserves_existing_file(replay, tmp_path):
    _, responses = replay
    del responses["https://www.rcsb.org/fasta/entry/1vii"]
    path = tmp_path / "original.fasta"
    path.write_bytes(b">old\nACD\n")
    with pytest.raises(RuntimeError, match="entry/1vii"):
        msm.convert(ID, to_form=str(path))
    assert path.read_bytes() == b">old\nACD\n"
    assert list(tmp_path.iterdir()) == [path]


@pytest.mark.parametrize("form", ["string:pdb_id", "string:alphafold_id"])
def test_delegated_getters_keep_the_public_axes_and_signatures(form):
    """Check the pre-migration levels independently of the adapter's declarations."""
    from inspect import signature

    from molsysmt.form import _dict_modules

    adapter = _dict_modules[form]

    levels = "atom group component molecule entity chain".split()
    counts = set(
        """n_atoms n_groups n_components n_molecules n_entities n_chains
        n_amino_acids n_nucleotides n_ions n_waters n_small_molecules n_peptides
        n_proteins n_dnas n_rnas n_lipids n_polysaccharides n_saccharides n_bonds""".split()
    )
    links = {"bond_index", "bonded_atom_pairs", "bonded_atoms"}
    system = counts | links | {"inner_" + field for field in links}
    inventory = (
        system
        | {"bond_type", "bond_order", "n_inner_bonds"}
        | {
            f"{level}_{suffix}"
            for level in levels
            for suffix in ("index", "id", "name", "type")
        }
    )
    indexed = "(item, indices='all', skip_digestion=False)"
    whole = "(item, skip_digestion=False)"
    expected = {
        f"get_{field}_from_{level}": indexed for field in inventory for level in levels
    }
    expected.update({f"get_{field}_from_system": whole for field in system})
    expected.update(
        {
            f"get_{field}_from_bond": indexed
            for field in links | {"n_bonds", "bond_order", "bond_type"}
        }
    )
    assert len(expected) == 343
    structural = {}
    for field in ("formal_charge", "partial_charge"):
        structural[f"get_{field}_from_atom"] = indexed
    for field in ("coordinates", "occupancy", "b_factor", "alternate_location"):
        structural[f"get_{field}_from_atom"] = (
            "(item, indices='all', structure_indices='all', skip_digestion=False)"
        )
    for field in (
        "coordinates",
        "box",
        "structure_id",
        "time",
        "n_structures",
        "alternate_location",
    ):
        structural[f"get_{field}_from_system"] = (
            "(item, structure_indices='all', skip_digestion=False)"
        )
    for field in ("bioassembly", "n_bioassemblies"):
        structural[f"get_{field}_from_system"] = whole

    for module, required in (
        (adapter.get_topological_attributes, expected),
        (adapter.get_structural_attributes, structural),
    ):
        for name, parameters in required.items():
            function = getattr(module, name)
            assert function is getattr(adapter, name)
            assert function.__module__ == module.__name__
            assert str(signature(function)) == parameters, name


def test_all_delegated_getters_against_the_same_local_entry(replay):
    from molsysmt.form import string_pdb_id as adapter

    calls, _ = replay
    local = msm.convert(msm.systems["chicken villin HP35"]["1vii.bcif.gz"])
    _check_entry_getters(ID, adapter, local)
    assert len(calls) == 1


def _check_entry_getters(identifier, adapter, local):
    """Call each imported getter at its own level, including nullable fields."""
    from inspect import signature

    from molsysmt._private.query_readers import reader_scope
    from molsysmt.form import molsysmt_MolSys as native

    with reader_scope({identifier: {}}):
        for module in (
            adapter.get_topological_attributes,
            adapter.get_structural_attributes,
        ):
            for name in module.__all__:
                query = getattr(module, name)
                kwargs = {
                    k: [0]
                    for k in signature(query).parameters
                    if k in {"indices", "structure_indices"}
                }
                actual = query(identifier, **kwargs)
                expected = getattr(native, name)(local, **kwargs)
                if name == "get_bioassembly_from_system":
                    assert actual.keys() == expected.keys()
                    for key, assembly in expected.items():
                        operation = actual[key]
                        assert operation["chain_indices"] == assembly["chain_indices"]
                        np.testing.assert_array_equal(
                            operation["rotations"], assembly["rotations"]
                        )
                        for left, right in zip(
                            operation["translations"],
                            assembly["translations"],
                            strict=True,
                        ):
                            np.testing.assert_array_equal(
                                puw.get_value(left, to_unit="nm"),
                                puw.get_value(right, to_unit="nm"),
                            )
                elif puw.is_quantity(expected):
                    assert puw.get_unit(actual) == puw.get_unit(expected), name
                    np.testing.assert_equal(
                        puw.get_value(actual), puw.get_value(expected), err_msg=name
                    )
                else:
                    np.testing.assert_equal(actual, expected, err_msg=name)


def test_bounds_use_the_model_axis_instead_of_row_count(replay):
    from molsysmt._private.smonitor import ArgumentError

    # 1L2Y has 38 models. Position 304 is absent even though row 304 exists.
    with pytest.raises(ArgumentError):
        msm.convert(ENSEMBLE, selection=[304])
