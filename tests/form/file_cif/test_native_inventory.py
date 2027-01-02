"""Compare explicit block inventories against independently decoded PDBx tables."""

import numpy as np
import pandas as pd
import pytest
from mmcif.api.DataCategory import DataCategory
from mmcif.api.PdbxContainers import DataContainer

import molsysmt as msm
from molsysmt._private.smonitor import (
    ArgumentError,
    FormatError,
    StructuralInconsistencyError,
)
from molsysmt.form.file_cif._structures import _handler
from tests.form.file_cif.test_native_structures import (
    _assert_structures,
    _write_cif,
    source_with_labels,
)

FORMATS = (".cif", ".cif.gz", ".bcif", ".bcif.gz")


def _block(name, labels, bonded):
    source = source_with_labels(labels)
    source.setName(name)
    if bonded:
        source.append(
            DataCategory(
                "chem_comp_bond",
                attributeNameList=["comp_id", "atom_id_1", "atom_id_2", "value_order"],
                rowList=[["LIG", "C1", "O1", "DOUB"]],
            )
        )
    return source


def _assert_inventory(left, right):
    for attr in ("atoms", "groups", "chains", "molecules", "entities"):
        pd.testing.assert_frame_equal(getattr(left, attr), getattr(right, attr))


@pytest.mark.parametrize("suffix", FORMATS)
def test_native_inventory_by_block_without_pdbx(tmp_path, monkeypatch, suffix):
    block = _block("Example", ["017", "2"], True)
    before = msm.convert(block, structure_indices=[1, 0, 1], get_missing_bonds=False)
    path = _write_cif(
        [_block("Other", ["3"], False), block], tmp_path / f"case{suffix}"
    )
    original = path.read_bytes()

    def forbidden(*args, **kwargs):
        pytest.fail("Explicit native inventory must not construct a provider table")

    monkeypatch.setattr(type(_handler(path)), "read_containers", forbidden)
    monkeypatch.setattr(DataCategory, "__init__", forbidden)
    options = dict(cif_block_index=1, get_missing_bonds=False)
    result = msm.convert(path, structure_indices=[1, 0, 1], **options)
    _assert_inventory(result.topology, before.topology)
    _assert_structures(result.structures, before.structures)
    pd.testing.assert_frame_equal(
        result.chemical_states.get_bonds(), before.chemical_states.get_bonds()
    )
    assert msm.get(result, element="bond", bond_order=True) == [2.0]
    assert msm.get(result, element="atom", atom_id=True) == ["3", "4"]
    top = msm.convert(path, to_form="molsysmt.Topology", selection=[1], **options)
    assert msm.get(top, element="atom", atom_id=True) == ["4"]
    copies = msm.convert(
        path, cif_split_models=True, structure_indices=[1, 0, 1], **options
    )
    assert [msm.get(m, element="atom", atom_id=True) for m in copies] == [
        ["1", "2"],
        ["3", "4"],
        ["1", "2"],
    ]
    msm.set(copies[0], element="atom", selection=[0], atom_name=["changed"])
    assert msm.get(copies[2], element="atom", atom_name=True) == ["C1", "O1"]
    assert path.read_bytes() == original


@pytest.mark.parametrize("suffix", FORMATS)
@pytest.mark.parametrize("target", ["molsysmt.Topology", "molsysmt.MolSys"])
def test_block_maps_and_provider_audit(tmp_path, suffix, target):
    info = DataContainer("Metadata")
    info.append(DataCategory("entry", attributeNameList=["id"], rowList=[["example"]]))
    path = _write_cif(
        [_block("First", ["2", "9"], True), info, _block("Last", ["4"], False)],
        tmp_path / f"all{suffix}",
    )
    opts = dict(
        to_form=target,
        cif_block_index="all",
        cif_split_models=True,
        get_missing_bonds=False,
    )
    direct = msm.convert(path, selection=[1], **opts)
    result, reports = msm.convert(
        path, selection="atom_name=='O1'", return_report=True, **opts
    )
    assert list(result) == list(reports) == list(direct) == ["First", "Last"]
    assert [len(v) for v in result.values()] == [2, 1]
    for name, rows in result.items():
        for value, other, report in zip(rows, direct[name], reports[name], strict=True):
            assert report.from_form == f"file:{suffix[1:]}"
            assert report.to_form == target
            assert msm.get_form(value) == msm.get_form(other) == target
            assert msm.get(value, element="atom", atom_id=True) == msm.get(
                other, element="atom", atom_id=True
            )
            assert msm.get(value, element="atom", atom_name=True) == ["O1"]
    with pytest.raises(FormatError, match="no atom-site"):
        msm.convert(path, cif_block_index=1, to_form=target)


def test_different_inventories_and_repeated_selections(tmp_path):
    block = _block("Different", ["5", "17"], False)
    for key in ("auth_atom_id", "label_atom_id"):
        block.getObj("atom_site").setValue("O2", key, 3)
    path = _write_cif(block, tmp_path / "models.bcif")
    options = dict(
        cif_block_index=0, to_form="molsysmt.Topology", get_missing_bonds=False
    )
    with pytest.raises(
        StructuralInconsistencyError, match="different atom inventories"
    ):
        msm.convert(path, **options)
    result = msm.convert(
        path,
        cif_split_models=True,
        structure_indices=[1, 0, 1],
        atom_indices=[1],
        **options,
    )
    assert [msm.get(t, element="atom", atom_name=True) for t in result] == [
        ["O2"],
        ["O1"],
        ["O2"],
    ]
    assert result[0] is not result[2]


@pytest.mark.parametrize("target", ["molsysmt.MolSys", "molsysmt.Topology"])
@pytest.mark.parametrize("suffix", FORMATS)
def test_single_incompatible_model_matches_audited_selection(tmp_path, target, suffix):
    block = _block("Different", ["5", "17"], False)
    for key in ("auth_atom_id", "label_atom_id"):
        block.getObj("atom_site").setValue("O2", key, 3)
    path = _write_cif(block, tmp_path / f"models{suffix}")
    options = dict(
        cif_block_index=0,
        to_form=target,
        get_missing_bonds=False,
        structure_indices=[1],
    )
    direct = msm.convert(path, **options)
    audited, report = msm.convert(path, return_report=True, **options)
    assert msm.get_form(direct) == msm.get_form(audited) == report.to_form == target
    ordinary = msm.convert(
        path, to_form=target, structure_indices=[1], get_missing_bonds=False
    )
    for item in (direct, audited, ordinary):
        assert msm.get(item, element="atom", atom_name=True) == ["C1", "O2"]


def test_strict_conversion_cannot_bypass_inventory_losses(tmp_path):
    from molsysmt._private.smonitor import NotCompatibleConversionError

    path = _write_cif(_block("Bonded", ["1"], True), tmp_path / "entry.cif")
    options = dict(cif_block_index=0, get_missing_bonds=False)
    with pytest.raises(NotCompatibleConversionError, match="bond_order"):
        msm.convert(path, to_form="molsysmt.Topology", strict=True, **options)
    result = msm.convert(path, strict=True, **options)
    assert msm.get(result, element="bond", bond_order=True) == [2.0]


@pytest.mark.parametrize("split", [False, True])
def test_recorda_retains_distinct_inventory_evidence(tmp_path, monkeypatch, split):
    pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    path = _write_cif(
        [_block("Bonded", ["1", "2"], True), _block("Bare", ["1", "2"], False)],
        tmp_path / "blocks.cif.gz",
    )
    models, view = msm.convert(
        path,
        cif_block_index="all",
        cif_split_models=split,
        structure_indices=[1, 0, 1],
        get_missing_bonds=False,
        return_recorda=True,
    )
    assert list(models) == ["Bonded", "Bare"]
    path = view.operations[0]["outputs"]["conversion_path"]
    assert len(path) == 1
    assert "cif_connectivity" not in path[0]
    reader = path[0]["cif_reader"]
    assert reader["engine"] == "rust"
    assert reader["data_block_count"] == 2
    for block, declared in zip(reader["blocks"], (1, 0), strict=True):
        assert block["models"]["indices"] == [1, 0, 1]
        if split:
            assert [m["structure_index"] for m in block["projections"]] == [1, 0, 1]
        for projection in block["projections"] if split else [block]:
            from molsysmt import _rust

            assert projection["cif_site_projection"] == {
                "engine": "rust"
                if hasattr(_rust, "_cif_site_observations")
                else "python",
                "n_source_rows": 2 if split else 4,
            }
            assert projection["cif_connectivity"]["inference_enabled"] is False
            assert projection["cif_connectivity"]["declared_bond_count"] == (
                declared if split else 2 * declared
            )


def test_recorda_reopens_column_projection_and_respects_policy(tmp_path):
    recorda = pytest.importorskip("recorda")
    from molsysmt import _rust

    path = _write_cif(_block("Bonded", ["017", "2"], True), tmp_path / "sites.bcif")
    options = dict(
        cif_block_index=0, structure_indices=[1, 0, 1], get_missing_bonds=False
    )
    ordinary = msm.convert(path, **options)
    journal = tmp_path / "projection.jsonl"
    with recorda.session("projection", path=journal):
        with recorda.call("user.method", return_recorda=True) as parent:
            observed, view = msm.convert(path, return_recorda=True, **options)
    _assert_inventory(observed.topology, ordinary.topology)
    _assert_structures(observed.structures, ordinary.structures)
    pd.testing.assert_frame_equal(
        observed.chemical_states.get_bonds(), ordinary.chemical_states.get_bonds()
    )
    reopened = recorda.inspect_operation(journal, view.operation_id)
    assert reopened.operations == view.operations
    operation = reopened.operations[0]
    assert operation["parent_id"] == parent.operation_id
    reader = operation["outputs"]["conversion_path"][0]["cif_reader"]
    assert reader["engine"] == "rust"
    assert reader["data_block_index"] == 0
    assert reader["models"]["indices"] == [1, 0, 1]
    assert reader["cif_site_projection"] == {
        "engine": "rust" if hasattr(_rust, "_cif_site_observations") else "python",
        "n_source_rows": 4,
    }
    assert reader["cif_connectivity"]["inference_enabled"] is False

    policy = recorda.CapturePolicy(outputs=False)
    with recorda.session(
        "limited", path=tmp_path / "limited.jsonl", capture_policy=policy
    ):
        filtered, view = msm.convert(path, return_recorda=True, **options)
    _assert_structures(filtered.structures, ordinary.structures)
    assert view.operations[0]["outputs"] == {}
    assert view.operations[0]["capture"]["outputs"] == "omitted_by_policy"


def test_recorda_reopens_failed_model_projection(tmp_path):
    recorda = pytest.importorskip("recorda")
    path = _write_cif(_block("Invalid", ["1", "01"], False), tmp_path / "bad.cif")
    journal = tmp_path / "failed.jsonl"
    with recorda.session("failed", path=journal) as session:
        with pytest.raises(FormatError, match="model"):
            msm.convert(path, cif_block_index=0, return_recorda=True)
    (operation,) = session.record.operations
    view = recorda.inspect_operation(journal, operation["id"])
    assert view.status == "failed"
    assert view.operations[0]["name"] == "molsysmt.convert"


def test_inventory_requires_labels_and_chemistry_beyond_coordinates(tmp_path):
    block = _block("Partial", ["1"], False)
    block.remove("entity")
    path = _write_cif(block, tmp_path / "sites.cif")
    assert msm.convert(
        path, to_form="molsysmt.Structures", cif_block_index=0
    ).coordinates.shape == (1, 2, 3)
    with pytest.raises(FormatError, match="entity"):
        msm.convert(path, cif_block_index=0)


@pytest.mark.parametrize(
    "options",
    [
        {"atom_indices": [-1]},
        {"selection": [2]},
        {"selection": [1, 0, 1]},
        {"get_missing_bonds": "no"},
        {"structure_indices": [2]},
        {"cif_block_index": 3},
    ],
)
def test_guarded_native_axes(tmp_path, options):
    path = _write_cif(_block("Example", ["1"], True), tmp_path / "input.cif")
    with pytest.raises(ArgumentError):
        msm.convert(path, **({"cif_block_index": 0} | options))


@pytest.mark.parametrize(
    "system, key", [("chicken villin HP35", "1vii.bcif.gz"), ("TcTIM", "1tcd.bcif.gz")]
)
def test_independent_real_source(system, key):
    path = msm.systems[system][key]
    expected = msm.convert(path)
    native = msm.convert(path, cif_block_index=0)
    _assert_inventory(native.topology, expected.topology)
    _assert_structures(native.structures, expected.structures)
    pd.testing.assert_frame_equal(
        native.chemical_states.get_bonds(), expected.chemical_states.get_bonds()
    )
    np.testing.assert_equal(
        msm.get(native, element="atom", formal_charge=True),
        msm.get(expected, element="atom", formal_charge=True),
    )


@pytest.mark.parametrize("suffix", FORMATS)
def test_explicit_links_use_label_names_and_preserve_author_chemistry(tmp_path, suffix):
    from tests.form.mmcif_PdbxContainers_DataContainer.test_declared_covalent_links import (
        source_with_link,
    )

    source = source_with_link(models=2, different_names=True, insertion=True)
    links = source.getObj("struct_conn")
    links.appendAttribute("pdbx_value_order")
    links.setValue("DOUB", "pdbx_value_order", 0)
    for i in range(4):
        source.getObj("atom_site").setValue(str(i % 2), "pdbx_formal_charge", i)
    path = _write_cif(source, tmp_path / f"typed{suffix}")
    for result in msm.convert(
        path, cif_split_models=True, get_missing_bonds=False, structure_indices=[1, 0]
    ):
        assert result.topology.groups.group_id.tolist() == ["1A"]
        assert result.topology.atoms.atom_name.tolist() == ["CAUTH", "OAUTH"]
        np.testing.assert_equal(
            msm.get(result, element="atom", formal_charge=True), [0, 1]
        )
        bonds = result.chemical_states.get_bonds()
        assert bonds.evidence.tolist() == ["explicit"]
        assert bonds.bond_order.tolist() == [2.0]
        assert bonds[["atom1_index", "atom2_index"]].values.tolist() == [[0, 1]]


@pytest.mark.parametrize("suffix", [".cif", ".bcif"])
def test_name_fallback_is_local_to_the_source_row(tmp_path, suffix):
    source = _block("Names", ["1"], False)
    sites = source.getObj("atom_site")
    sites.setValue("CAUTH", "auth_atom_id", 0)
    sites.setValue("?", "auth_atom_id", 1)
    sites.setValue(".", "auth_comp_id", 0)
    path = _write_cif(source, tmp_path / f"names{suffix}")
    for item, options in ((source, {}), (path, {"cif_block_index": 0})):
        result = msm.convert(item, get_missing_bonds=False, **options)
        assert result.topology.atoms.atom_name.tolist() == ["CAUTH", "O1"]
        assert result.topology.groups.group_name.tolist() == ["LIG"]

    sites.setValue(".", "label_atom_id", 1)
    path = _write_cif(source, tmp_path / f"missing{suffix}")
    for item, options in ((source, {}), (path, {"cif_block_index": 0})):
        with pytest.raises(FormatError, match="auth_atom_id.*label_atom_id"):
            msm.convert(item, get_missing_bonds=False, **options)


def test_recorda_projection_limit_does_not_truncate_results(tmp_path, monkeypatch):
    pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    path = _write_cif(_block("Example", ["1"], True), tmp_path / "repeated.cif")
    models, view = msm.convert(
        path,
        cif_split_models=True,
        structure_indices=[0] * 18,
        get_missing_bonds=False,
        return_recorda=True,
    )
    assert len(models) == len({id(m) for m in models}) == 18
    facts = view.operations[0]["outputs"]["conversion_path"][0]["cif_reader"]
    assert len(facts["projections"]) == 16
    assert facts["omitted_projection_count"] == 2


@pytest.mark.parametrize("suffix", FORMATS)
def test_column_projection_preserves_model_labels_and_alternate_sites(
    tmp_path, suffix, monkeypatch
):
    from molsysmt import _rust
    from tests.form.mmcif_PdbxContainers_DataContainer.test_primary_occupancy import (
        _container,
    )

    source = _container([[0.25, 0.75, 1], [0.8, 0.2, "?"]], alternatives=True)
    sites = source.getObj("atom_site")
    for i in range(6):
        sites.setValue("009" if i < 3 else "2", "pdbx_PDB_model_num", i)
    sites.setValue("?", "B_iso_or_equiv", 4)
    path = _write_cif(source, tmp_path / f"observations{suffix}")
    rows = [1, 0, 1]
    before = msm.convert(path, get_missing_bonds=False, structure_indices=rows)
    assert before.structures.structure_id.tolist() == ["009", "2", "009"]
    calls = []
    if hasattr(_rust, "_cif_model_axis"):
        for name in ("_cif_model_axis", "_cif_site_observations"):
            original = getattr(_rust, name)

            def checked(*args, _fn=original, _name=name):
                calls.append(_name)
                return _fn(*args)

            monkeypatch.setattr(_rust, name, checked)
    result = msm.convert(
        path, get_missing_bonds=False, structure_indices=rows, cif_block_index=0
    )
    _assert_inventory(result.topology, before.topology)
    _assert_structures(result.structures, before.structures)
    assert calls == (
        ["_cif_model_axis", "_cif_site_observations"]
        if hasattr(_rust, "_cif_model_axis")
        else []
    )
    _assert_structures(
        msm.convert(
            path,
            to_form="molsysmt.Structures",
            cif_block_index=0,
            structure_indices=rows,
        ),
        before.structures,
    )


@pytest.mark.parametrize(
    "labels", [["1", "01"], ["?", "2"], ["1.5", "2"], ["9223372036854775808", "2"]]
)
def test_column_projection_rejects_invalid_model_axis(tmp_path, labels):
    path = _write_cif(_block("Invalid", labels, False), tmp_path / "bad.cif")
    with pytest.raises(FormatError, match="model"):
        msm.convert(path, cif_block_index=0)


@pytest.mark.parametrize("value", ["nan", "inf", "broken"])
def test_column_projection_reports_invalid_b_factor_with_atom_id(tmp_path, value):
    source = _block("Invalid", ["1"], False)
    source.getObj("atom_site").setValue(value, "B_iso_or_equiv", 0)
    path = _write_cif(source, tmp_path / "bad.cif")
    with pytest.raises(FormatError, match="B_iso_or_equiv.*atom ID '1'"):
        msm.convert(path, cif_block_index=0)


@pytest.mark.parametrize("suffix", FORMATS)
def test_public_fields_and_iterator_batches_match_the_column_projection(
    tmp_path, suffix
):
    path = _write_cif(
        _block("Example", ["017", "2"], True), tmp_path / f"fields{suffix}"
    )
    rows = [1, 0, 1]
    native = msm.convert(path, cif_block_index=0, get_missing_bonds=False)
    selection = dict(selection=rows, structure_indices=rows)
    fields = dict(occupancy=True, coordinates=True, b_factor=True, structure_id=True)
    expected = msm.get(
        native, element="atom", **selection, **fields, output_type="dictionary"
    )
    observed = msm.get(
        path, element="atom", **selection, **fields, output_type="dictionary"
    )
    batches = list(
        msm.Iterator(path, **selection, **fields, chunk=2, output_type="dictionary")
    )
    assert [len(b["structure_id"]) for b in batches] == [2, 1]
    for key, unit in (
        ("occupancy", None),
        ("coordinates", "nm"),
        ("b_factor", "nm**2"),
        ("structure_id", None),
    ):

        def values(value, unit=unit):
            return msm.pyunitwizard.get_value(value, to_unit=unit) if unit else value

        np.testing.assert_equal(values(observed[key]), values(expected[key]))
        np.testing.assert_equal(
            np.concatenate([values(b[key]) for b in batches]), values(expected[key])
        )
    names = list(
        msm.Iterator(path, element="atom", selection=rows, atom_name=True, chunk=2)
    )
    assert names == [["O1", "C1"], ["O1"]]
