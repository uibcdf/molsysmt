"""Compare deposited PDB text with the selected OpenMM and native poses."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import (
    ArgumentError,
    NotCompatibleConversionError,
    NotImplementedMethodError,
    NotWithThisFormError,
    StructuralInconsistencyError,
)
from molsysmt.form import _dict_modules, load_converter
from tests.form.file_pdb.test_openmm_exports import (
    ATOMS,
    CELL,
    FIXER,
    LAST,
    READER,
    _inventory,
)
from tests.form.file_pdb.test_openmm_exports import (
    ensemble as ensemble,
)

TEXT = "string:pdb_text"
NATIVE = "molsysmt.MolSys"
EDGES = {(TEXT, READER), (TEXT, FIXER), (NATIVE, FIXER)}
PAIRS = [[0, 1], [0, 2], [3, 4], [3, 5]]


def _project(item, target, public, rows, atoms=ATOMS, **kwargs):
    if target == FIXER:
        pytest.importorskip("pdbfixer")
    if public:
        return msm.convert(
            item, to_form=target, selection=atoms, structure_indices=rows, **kwargs
        )
    module = _dict_modules[msm.get_form(item)]
    adapter = load_converter(module, module._convert_to[target])
    return adapter(item, atom_indices=atoms, structure_indices=rows, **kwargs)


def _nm(value):
    return np.asarray(msm.pyunitwizard.get_value(value, to_unit="nm"))


@pytest.mark.parametrize("source,target", sorted(EDGES))
@pytest.mark.parametrize("public", [False, True])
def test_selected_pose(ensemble, source, target, public):
    from openmm import unit

    text = ensemble.read_text()
    item = text if source == TEXT else msm.convert(text)
    rows = [2] if source == TEXT and target == FIXER else [2, 0, 2]
    if source == NATIVE:
        # Make model 2 distinguishable from the rounded PDB export and model 0.
        values = LAST + 0.000004321
        msm.set(
            item,
            selection=[3, 4, 5],
            structure_indices=[2],
            coordinates=msm.pyunitwizard.quantity(values[None], "nm"),
        )
        original = _nm(item.structures.coordinates).copy()
    else:
        values = LAST
    result = _project(item, target, public, rows)
    assert msm.get_form(result) == target
    _inventory(result.topology)
    np.testing.assert_allclose(
        result.positions.value_in_unit(unit.nanometer), values, atol=1e-12, rtol=0
    )
    if target == READER:
        assert result.getNumFrames() == 3
        np.testing.assert_allclose(
            _nm(msm.get(result, coordinates=True)),
            [LAST, LAST - [0.4, 0.2, 0], LAST],
            atol=1e-12,
        )
    else:
        assert result.source is None
    next(result.topology.atoms()).id = "changed"
    result.positions[0] = np.zeros(3) * unit.nanometer
    if source == NATIVE:
        assert item.topology.atoms.atom_id.tolist()[3:] == ["20", "21", "22"]
        np.testing.assert_array_equal(_nm(item.structures.coordinates), original)
    else:
        assert text == ensemble.read_text()


@pytest.mark.parametrize("public", [False, True])
def test_fixer_model_and_atom_boundaries(ensemble, public):
    text = ensemble.read_text()
    for rows in ([], [2, 1], None):
        with pytest.raises(NotImplementedMethodError):
            _project(text, FIXER, public, rows)
    with pytest.raises(ArgumentError):
        _project(text, FIXER, public, [3])
    empty = _project(text, FIXER, public, [1], [])
    assert empty.topology.getNumAtoms() == 0
    assert _nm(empty.positions).shape == (0, 3)
    native = msm.convert(text)
    for rows in ([], None):
        with pytest.raises(NotCompatibleConversionError, match="coordinate structure"):
            _project(native, FIXER, public, rows)
    with pytest.raises(ArgumentError):
        _project(native, FIXER, public, [2, 3])


@pytest.mark.parametrize("target", [READER, FIXER])
def test_model_correspondence_and_explicit_connectivity(ensemble, target):
    lines = ensemble.read_text().splitlines(keepends=True)
    lines[-5], lines[-4] = lines[-4], lines[-5]
    with pytest.raises(
        StructuralInconsistencyError, match="model index 2.*atom record 3"
    ):
        _project("".join(lines), target, True, [2])

    text = (
        "".join(
            f"MODEL     {model:4d}\n"
            + "".join(
                f"HETATM{serial:5d}  C{i}  LIG B   9    {model + i:8.3f}   1.000   2.000  1.00  0.00           C  \n"
                for i, serial in enumerate([41, 52, 63], start=1)
            )
            + "ENDMDL\n"
            for model in (7, 8)
        )
        + "CONECT   41   63\nEND\n"
    )
    result = _project(text, target, True, [1], [2, 0, 2])
    assert [atom.id for atom in result.topology.atoms()] == ["41", "63"]
    assert [(a.index, b.index) for a, b in result.topology.bonds()] == [(0, 1)]
    np.testing.assert_allclose(_nm(result.positions)[:, 0], [0.9, 1.1])
    assert msm.get(result, element="bond", bonded_atom_pairs=True) == [[0, 1]]


@pytest.mark.parametrize("as_text", [True, False])
def test_sequence_records_belong_to_the_full_pdb(as_text, tmp_path, monkeypatch):
    pytest.importorskip("pdbfixer")
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "journal"))
    # A deposited internal gap is meaningful only on the complete chain.
    text = (
        "SEQRES   1 A    3  ALA SER GLY\n"
        "MODRES 1ABC MSE A    5  MET  SELENOMETHIONINE\n"
    )
    for i in range(2):
        text += f"MODEL     {7 + i:4d}\n"
        for serial, group, number in [(41, "ALA", 1), (72, "GLY", 3)]:
            text += f"ATOM  {serial:5d}  CA  {group} A{number:4d}    {i + number:8.3f}   1.000   2.000  1.00  0.00           C  \n"
        text += "ENDMDL\n"
    text += "END\n"
    path = tmp_path / "gap.pdb"
    if not as_text:
        path.write_text(text)
    item = text if as_text else path
    for target, selection, dropped in [
        (FIXER, "all", set()),
        (FIXER, [1], {"SEQRES", "MODRES"}),
        (READER, "all", {"SEQRES", "MODRES"}),
    ]:
        audit = msm.get_conversion_report(
            item, to_form=target, selection=selection, structure_indices=[1]
        )
        assert {
            i.attribute for i in audit.issues if i.scope == "source_metadata"
        } == dropped
    full = _project(item, FIXER, True, [1], "all")
    full.findMissingResidues()
    assert full.missingResidues == {(0, 1): ["SER"]}
    assert len(full.modifiedResidues) == 1
    assert [a.id for a in full.topology.atoms()] == ["41", "72"]
    np.testing.assert_allclose(_nm(full.positions)[:, 0], [0.2, 0.4])
    selected, view = _project(item, FIXER, True, [1], [1], return_recorda=True)
    assert selected.sequences == selected.modifiedResidues == []
    assert next(selected.topology.atoms()).id == "72"
    selected.findMissingResidues()
    assert selected.missingResidues == {}
    op = recorda.inspect_operation(view.journal_path, view.operation_id).operations[0]
    facts = op["outputs"]["conversion_path"][-1]
    assert facts["openmm_inventory"]["source_atom_indices"] == [1]
    pdb = facts["pdb_projection"]
    assert pdb["source_structure_indices"] == [1]
    assert pdb["source_n_sequences"] == pdb["source_n_modified_residues"] == 1
    assert pdb["n_sequences"] == pdb["n_modified_residues"] == 0
    native = msm.convert(item)
    rebuilt = _project(native, FIXER, True, [1], "all")
    assert not rebuilt.sequences and not rebuilt.modifiedResidues


@pytest.mark.parametrize("source,target", sorted(EDGES))
def test_recorda_pose(ensemble, source, target, tmp_path, monkeypatch):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "journal"))
    text = ensemble.read_text()
    item = text if source == TEXT else msm.convert(text)
    result, view = _project(item, target, True, [2], return_recorda=True)
    op = recorda.inspect_operation(view.journal_path, view.operation_id).operations[0]
    leg = op["outputs"]["conversion_path"][-1]
    assert leg["openmm_inventory"]["source_atom_indices"] == [3, 4, 5]
    if source == TEXT:
        assert leg["pdb_projection"]["source_structure_indices"] == [2]
        assert leg["pdb_projection"]["source_bond_count"] == 4
        assert leg["pdb_projection"]["connectivity_policy"] == "openmm_pdb_reader"
    else:
        assert leg["companion_box"]["structure_index"] == 2
        assert leg["pdbfixer_pose"]["source_structure_index"] == 2
        assert leg["pdbfixer_pose"]["positions"] == "native_positions"
        assert leg["pdbfixer_pose"]["n_parser_only_bonds"] == 2
    _inventory(result.topology)


def _source(ensemble, form):
    if form == FIXER:
        pytest.importorskip("pdbfixer")
    text = ensemble.read_text()
    if form == TEXT:
        return text
    return msm.convert(
        text, to_form=form, structure_indices=[2] if form == FIXER else "all"
    )


@pytest.mark.parametrize("form", [TEXT, READER, FIXER])
def test_pose_access_and_both_iterator_axes(ensemble, form):
    item = _source(ensemble, form)
    rows = [0, 0, 0] if form == FIXER else [2, 0, 2]
    middle = LAST if form == FIXER else LAST - [0.4, 0.2, 0]
    expected = np.array([LAST, middle, LAST])[:, [2, 0, 1, 2]]
    request = dict(selection=ATOMS, structure_indices=rows)
    labels = msm.get(
        item,
        element="atom",
        atom_id=True,
        group_id=True,
        atom_name=True,
        chain_id=True,
        output_type="dictionary",
        **request,
    )
    assert labels == {
        "atom_id": ["22", "20", "21", "22"],
        "group_id": ["8"] * 4,
        "chain_id": ["A"] * 4,
        "atom_name": ["H2", "O", "H1", "H2"],
    }
    assert msm.get(item, n_bonds=True, bonded_atom_pairs=True) == [4, PAIRS]
    np.testing.assert_allclose(
        _nm(msm.get(item, coordinates=True, **request)), expected
    )
    np.testing.assert_allclose(
        _nm(msm.get(item, box_lengths=True, structure_indices=rows)), [[2, 3, 4]] * 3
    )
    series = list(
        msm.Iterator(
            item,
            **request,
            chunk=2,
            coordinates=True,
            box=True,
            structure_index=True,
            output_type="dictionary",
        )
    )
    assert [block["structure_index"] for block in series] == [rows[:2], rows[2:]]
    for block, xyz in zip(series, [expected[:2], expected[2:]], strict=True):
        np.testing.assert_allclose(_nm(block["coordinates"]), xyz)
        np.testing.assert_allclose(_nm(block["box"]), [CELL] * len(xyz), atol=1e-14)
    inventory = list(
        msm.Iterator(
            item,
            selection=ATOMS,
            chunk=2,
            atom_id=True,
            atom_name=True,
            output_type="dictionary",
        )
    )
    assert inventory == [
        {"atom_id": ["22", "20"], "atom_name": ["H2", "O"]},
        {"atom_id": ["21", "22"], "atom_name": ["H1", "H2"]},
    ]
    with pytest.raises(NotWithThisFormError):
        list(msm.Iterator(item, coordinates=True, atom_id=True))

    adapter = _dict_modules[form]
    blocks = list(
        adapter.StructuresIterator(
            item, atom_indices=ATOMS, interval=2, coordinates=True
        )
    )
    assert len(blocks) == (1 if form == FIXER else 2)
    np.testing.assert_allclose(_nm(blocks[0]), expected[1:2])
    np.testing.assert_allclose(_nm(blocks[-1]), expected[-1:])
    assert list(
        adapter.TopologyIterator(item, indices=ATOMS, atom_id=True, chunk=2)
    ) == [["22", "20"], ["21", "22"]]


def test_deposited_observations_and_explicit_bonds(ensemble):
    text = ensemble.read_text()
    assert msm.get(text, n_bonds=True, get_missing_bonds=False) == 0
    assert msm.get(text, structure_id=True, structure_indices=[2, 0, 2]) == [
        "9",
        "7",
        "9",
    ]
    assert msm.has_attribute(text, "occupancy") and msm.has_attribute(text, "b_factor")
    assert not msm.has_attribute(text, "alternate_location")
    blocks = list(
        msm.Iterator(
            text,
            selection=ATOMS,
            structure_indices=[2, 0, 2],
            chunk=2,
            occupancy=True,
            b_factor=True,
            output_type="dictionary",
        )
    )
    for block, length in zip(blocks, [2, 1], strict=True):
        np.testing.assert_array_equal(block["occupancy"], np.ones((length, 4)))
        np.testing.assert_array_equal(
            msm.pyunitwizard.get_value(block["b_factor"]), np.zeros((length, 4))
        )
    unboxed = text.split("\n", 1)[1]
    for item in (unboxed, msm.convert(unboxed, to_form=READER)):
        assert not msm.has_attribute(item, "box")
        assert not msm.has_attribute(item, "box_lengths")


@pytest.mark.parametrize("form", [TEXT, READER])
def test_documents_are_read_only(ensemble, form):
    item = _source(ensemble, form)
    before = _nm(msm.get(item, coordinates=True)).copy()
    with pytest.raises(NotWithThisFormError):
        msm.set(
            item,
            selection=[3, 4, 5],
            structure_indices=[0],
            coordinates=msm.pyunitwizard.quantity(LAST[None], "nm"),
        )
    np.testing.assert_array_equal(_nm(msm.get(item, coordinates=True)), before)


def test_fixer_edit_is_a_single_pose_with_an_independent_snapshot(
    ensemble, tmp_path, monkeypatch
):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "edit-journal"))
    item = _source(ensemble, FIXER)
    cursor = msm.Iterator(item, coordinates=True)
    before = _nm(msm.get(item, coordinates=True)).copy()
    expected = before.copy()
    expected[0, [2, 0]] = [[0.8, 0.7, 0.1], [0.1, 0.5, 0.6]]
    topology = item.topology
    item.findMissingResidues()
    decisions = item.missingResidues
    result, view = msm.set(
        item,
        selection=[2, 0],
        structure_indices=[0],
        coordinates=msm.pyunitwizard.quantity(expected[:, [2, 0]] * 10, "angstrom"),
        return_recorda=True,
    )
    assert result is None
    op = recorda.inspect_operation(view.journal_path, view.operation_id).operations[0]
    assert op["status"] == "succeeded"
    assert op["outputs"]["selected_elements"] == {"atom": [2, 0]}
    assert op["outputs"]["structures"] == {"structure_indices": [0]}
    assert op["outputs"]["assignments"]["fields"]["coordinates"] == {
        "form": FIXER,
        "element": "atom",
    }
    np.testing.assert_array_equal(_nm(next(cursor)), before)
    np.testing.assert_allclose(_nm(msm.get(item, coordinates=True)), expected)
    np.testing.assert_allclose(_nm(msm.get(item, box=True)), [CELL], atol=1e-14)
    assert item.topology is topology and item.missingResidues is decisions
    for atoms, xyz in [
        ([2, 2], before[:, :2]),
        ([2, 0], before),
        ([1], np.full((1, 1, 3), np.nan)),
    ]:
        with pytest.raises(ArgumentError):
            msm.set(
                item, selection=atoms, coordinates=msm.pyunitwizard.quantity(xyz, "nm")
            )
        np.testing.assert_allclose(_nm(msm.get(item, coordinates=True)), expected)
    msm.set(item, element="system", coordinates=msm.pyunitwizard.quantity(before, "nm"))
    np.testing.assert_array_equal(_nm(msm.get(item, coordinates=True)), before)
    item.positions = item.positions[:-1]
    with pytest.raises(ArgumentError, match="positions"):
        msm.get(item, coordinates=True)
    with pytest.raises(ArgumentError, match="positions"):
        msm.set(item, coordinates=msm.pyunitwizard.quantity(before, "nm"))


@pytest.mark.parametrize(
    "source,target", sorted(EDGES | {("file:pdb", READER), ("file:pdb", FIXER)})
)
def test_preflight_separates_deposited_labels_and_pose_count(ensemble, source, target):
    if target == FIXER:
        pytest.importorskip("pdbfixer")
    text = ensemble.read_text()
    item = {TEXT: text, "file:pdb": ensemble, NATIVE: msm.convert(text)}[source]
    for rows in ("all", [2]):
        kwargs = dict(to_form=target, selection=ATOMS, structure_indices=rows)
        audit = msm.get_conversion_report(item, **kwargs)
        assert "structures" in audit.audited_scopes
        missing = {i.attribute for i in audit.issues if i.scope == "structures"}
        assert {"structure_id", "occupancy", "b_factor"} <= missing
        assert ("coordinates" in missing) == (target == FIXER and rows == "all")
        assert ("box" in missing) == (source == NATIVE and rows == "all")
        assert "alternate_location" not in missing
        _, actual = msm.convert(item, return_report=True, **kwargs)
        assert actual == audit
        with pytest.raises(NotCompatibleConversionError, match="occupancy"):
            msm.convert(item, strict=True, **kwargs)


def test_empty_fields_do_not_generate_loss_for_an_implicit_model(ensemble):
    atoms = [
        line for line in ensemble.read_text().splitlines() if line.startswith("HETATM")
    ][:6]
    text = (
        "".join(
            line[:54] + ("  1.00  0.00" if i == 0 else " " * 12) + line[66:] + "\n"
            for i, line in enumerate(atoms)
        )
        + "END\n"
    )
    for indices, expected in [([0], {"b_factor", "occupancy"}), ([1], set())]:
        audit = msm.get_conversion_report(text, to_form=READER, selection=indices)
        assert {
            i.attribute for i in audit.issues if i.scope == "structures"
        } == expected


@pytest.mark.parametrize("as_text", [True, False])
@pytest.mark.parametrize("infer", [True, False])
def test_graph_query_does_not_reassign_the_source_inventory(ensemble, as_text, infer):
    source = ensemble.read_text() if as_text else ensemble
    options = dict(get_missing_bonds=infer, structure_indices=[2, 0, 2])
    for name, expected in {
        "n_bonds": 4 if infer else 0,
        "n_molecules": 0,
        "n_entities": 0,
        "n_atoms": 6,
    }.items():
        assert msm.get(source, **options, **{name: True}) == expected
    assert msm.get(
        source, **options, n_bonds=True, n_molecules=True, n_entities=True, n_atoms=True
    ) == [4 if infer else 0, 0, 0, 6]
    atoms = dict(element="atom", selection=ATOMS, **options)
    result = msm.get(
        source,
        **atoms,
        molecule_index=True,
        chain_type=True,
        component_index=True,
        n_bonds=True,
        output_type="dictionary",
    )
    for name in result:
        assert result[name] == msm.get(source, **atoms, **{name: True})
    assert result["molecule_index"] == [None] * 4
    assert result["n_bonds"] == ([1, 2, 1, 1] if infer else [0] * 4)
    reconstructed = msm.convert(source, get_missing_bonds=True)
    assert msm.get(reconstructed, n_molecules=True) == 2


@pytest.mark.parametrize("form", [READER, FIXER])
def test_source_metadata_is_not_advertised_on_openmm_poses(ensemble, form):
    item = _source(ensemble, form)
    for field in (
        "structure_id",
        "time",
        "occupancy",
        "b_factor",
        "alternate_location",
    ):
        assert not msm.has_attribute(item, field, include_none=True)
    assert not msm.has_attribute(ensemble.read_text(), "bioassembly")
