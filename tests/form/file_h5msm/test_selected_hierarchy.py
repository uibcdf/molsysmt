"""Check missing and repeated parent rows on resident and file inventory axes."""

from contextlib import closing

import h5py
import numpy as np
import pandas as pd
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import NotWithThisFormError
from molsysmt.form.molsysmt_MolSys.to_file_h5msm import to_file_h5msm as write_legacy
from molsysmt.native import H5MSMFileHandler, MolSys, Structures
from molsysmt.native.topology import (
    Chains_DataFrame,
    Entities_DataFrame,
    Groups_DataFrame,
    Molecules_DataFrame,
)


def _inventory(*, direct=False):
    source = MolSys(n_atoms=6)
    top = source.topology
    top.atoms["atom_id"] = ["11", "14", "19", "21", "29", "32"]
    top.atoms["atom_name"] = ["O", "H", "O", "C", "C", "N"]
    top.atoms["atom_type"] = ["O", "H", "O", "C", "C", "N"]
    top.chains = Chains_DataFrame(n_chains=3)
    top.chains["chain_id"] = ["A", "Z", "B"]
    top.atoms["chain_index"] = pd.array([2, 0, None, 0, 2, 0], dtype="Int64")
    top.groups = Groups_DataFrame(n_groups=4)
    top.groups["group_id"] = ["17", "18", "42", "71"]
    top.groups["group_type"] = ["ion", "water", "amino acid", "water"]
    top.groups["group_name"] = ["HIS", "V", "GLU", "PHE"]
    top.atoms["group_index"] = pd.array([2, None, 0, 2, 3, None], dtype="Int64")
    top.groups["molecule_index"] = pd.array([1, 0, 2, None], dtype="Int64")
    top.molecules = Molecules_DataFrame(n_molecules=3)
    top.molecules["molecule_type"] = ["small molecule", "peptide", "protein"]
    top.molecules["molecule_id"] = ["31", "33", "41"]
    top.entities = Entities_DataFrame(n_entities=2)
    top.entities["entity_id"] = ["M", "N"]
    top.molecules["entity_index"] = pd.array([1, None, 0], dtype="Int64")
    top._molecules_dirty = top._entities_dirty = False
    if direct:
        top.set_atom_molecules([0, 1], atom_indices=[1, 5])
    source.structures = Structures(
        coordinates=msm.pyunitwizard.quantity(
            np.arange(36, dtype=float).reshape(2, 6, 3) / 10, "nm"
        )
    )
    return source


def _check_owners(item):
    expected = {
        "group_index": [None, 2, 3, 0, None],
        "group_id": [None, "42", "71", "17", None],
        "group_name": [None, "GLU", "PHE", "HIS", None],
        "group_type": [None, "amino acid", "water", "ion", None],
        "molecule_type": [None, "protein", None, "peptide", None],
        "chain_index": [0, 2, 2, None, 0],
        "chain_id": ["A", "B", "B", None, "A"],
        "molecule_index": [None, 2, None, 1, None],
        "molecule_id": [None, "41", None, "33", None],
        "entity_index": [None, 0, None, None, None],
        "entity_id": [None, "M", None, None, None],
    }
    for element, positions in {
        "group": [0, 2],
        "molecule": [1, 2],
        "entity": [0],
        "chain": [0, 2],
    }.items():
        assert msm.select(item, "atom_index in [0,1,2]", element=element) == positions
    assert msm.select(item, "atom_index in [1,5]", element="group") == []
    rows = [1, 0, 4, 2, 1]
    for name, values in expected.items():
        assert msm.get(item, element="atom", selection=rows, **{name: True}) == values
    assert (
        msm.get(
            item,
            element="atom",
            selection=rows,
            output_type="dictionary",
            **dict.fromkeys(expected, True),
        )
        == expected
    )
    assert msm.get(
        item,
        element="atom",
        selection=[],
        output_type="dictionary",
        **dict.fromkeys(expected, True),
    ) == {field: [] for field in expected}
    assert msm.get(
        item,
        element="atom",
        selection=rows,
        n_groups=True,
        n_chains=True,
        n_molecules=True,
        n_entities=True,
    ) == [3, 2, 2, 1]
    assert msm.get(
        item,
        element="group",
        selection=[3, 2, 0, 3],
        molecule_index=True,
        entity_id=True,
    ) == [[None, 2, 1, None], [None, "M", None, None]]
    assert msm.get(item, element="molecule", selection=[1, 0, 1], entity_id=True) == [
        None,
        "N",
        None,
    ]


def _check_group_cursor(item):
    rows = msm.Iterator(
        item,
        element="group",
        selection=[1, 3, 2, 0, 2, 3, 1],
        start=1,
        stop=6,
        step=2,
        chunk=2,
        group_index=True,
        group_id=True,
        output_type="dictionary",
    )
    assert list(rows) == [
        {"group_index": [3, 0], "group_id": ["71", "17"]},
        {"group_index": [3], "group_id": ["71"]},
    ]
    assert list(msm.Iterator(item, element="group", selection=[], group_id=True)) == []


@pytest.mark.parametrize("borrow", [False, True], ids=["path", "handler"])
def test_legacy_inventory_factory_reads_real_rows(tmp_path, borrow):
    from molsysmt.form import _dict_modules

    path = tmp_path / "inventory.h5msm"
    write_legacy(_inventory(), output_filename=path)
    with closing(H5MSMFileHandler(path)) as handler:
        source = handler if borrow else path
        factory = _dict_modules[msm.get_form(source)].TopologyIterator
        cursor = factory(
            source, indices=[4, 1, 4], chunk=2, atom_id=True, group_id=True
        )
        assert list(cursor) == [[["29", "14"], ["71", None]], [["29"], ["71"]]]
        assert handler.file.id.valid


def test_legacy_negative_sentinel_never_indexes_the_last_row(tmp_path):
    source = _inventory()
    path = tmp_path / "inventory.h5msm"
    write_legacy(source, output_filename=path)
    _check_owners(source)
    _check_owners(path)
    _check_group_cursor(path)
    with closing(H5MSMFileHandler(path)) as handler:
        _check_owners(handler)
        _check_group_cursor(handler)
        assert handler.file.id.valid
        assert msm.get(handler, n_groups=True) == 4


@pytest.mark.parametrize("version", ["0.5", "0.6", "1.0"])
def test_selected_owners_have_same_correspondence_as_resident_and_legacy(
    tmp_path, version
):
    path = tmp_path / "inventory.h5msm"
    msm.h5msm.write(_inventory(), path, format_version=version)
    _check_owners(path)
    _check_group_cursor(path)


def test_inventory_and_structure_values_need_separate_cursors(tmp_path):
    path = tmp_path / "inventory.h5msm"
    msm.h5msm.write(_inventory(), path)
    with pytest.raises(NotWithThisFormError, match="separate iterators"):
        msm.Iterator(path, atom_id=True, coordinates=True)
    assert next(msm.Iterator(path, selection=[3, 1], coordinates=True)).shape == (
        1,
        2,
        3,
    )


@pytest.mark.parametrize("version", ["0.5", "0.6", "1.0"])
def test_grouped_and_direct_molecules_share_a_disjoint_axis(tmp_path, version):
    path = tmp_path / "direct.h5msm"
    msm.h5msm.write(_inventory(direct=True), path, format_version=version)
    result = msm.get(
        path,
        element="atom",
        selection=[1, 0, 4, 2, 1],
        structure_indices=[1, 0, 1],
        coordinates=True,
        atom_id=True,
        molecule_index=True,
        entity_id=True,
        group_id=True,
        chain_id=True,
        output_type="dictionary",
    )
    coordinates = result.pop("coordinates")
    expected = np.arange(36, dtype=float).reshape(2, 6, 3) / 10
    np.testing.assert_allclose(
        msm.pyunitwizard.get_value(coordinates, to_unit="nm"),
        expected[[1, 0, 1]][:, [1, 0, 4, 2, 1]],
        rtol=1e-6,
    )
    assert result == dict(
        atom_id=["14", "11", "29", "19", "14"],
        molecule_index=[0, 2, None, 1, 0],
        entity_id=["N", "M", None, None, "N"],
        group_id=[None, "42", "71", "17", None],
        chain_id=["A", "B", "B", None, "A"],
    )
    with h5py.File(path, "r+") as stored:
        stored["topology/atom_molecules"][0] = 1
    with pytest.raises(ValueError, match="atom/molecule membership"):
        msm.get(path, element="atom", selection=[0], molecule_id=True)


def test_group_free_atoms_keep_molecule_labels_and_absent_group_table(tmp_path):
    source = _inventory()
    source.topology.atoms["group_index"] = pd.array([None] * 6, dtype="Int64")
    source.topology.groups = Groups_DataFrame(n_groups=0)
    source.topology.set_atom_molecules([2, None, 1, None, 0, 0])
    path = tmp_path / "molecules.h5msm"
    msm.h5msm.write(source, path)
    assert msm.get(
        path, element="atom", selection=[0, 1, 2], group_id=True, molecule_id=True
    ) == [None, ["41", None, "33"]]
    for item in (source, path, msm.h5msm.read(path)):
        assert msm.select(item, "molecule_index==0") == [4, 5]
        assert msm.select(item, 'molecule_id=="41"') == [0]


def test_reject_out_of_range_parent_before_label_lookup(tmp_path):
    path = tmp_path / "malformed.h5msm"
    msm.h5msm.write(_inventory(), path)
    with h5py.File(path, "r+") as file:
        file["topology/groups/molecule_index/values"][2] = 3
    with pytest.raises(ValueError, match="molecule_index"):
        msm.get(path, element="atom", selection=[0], entity_id=True)


def test_type_counts_skip_missing_parents_and_count_each_owner_once(tmp_path):
    source = _inventory()
    path = tmp_path / "counts.h5msm"
    write_legacy(source, output_filename=path)
    for item in (source, path):
        for rows, counts in (
            ([1, 5], [0, 0, 0]),
            ([0, 3, 1], [1, 0, 1]),
            ([4, 1], [0, 1, 0]),
        ):
            assert (
                msm.get(
                    item,
                    element="atom",
                    selection=rows,
                    n_amino_acids=True,
                    n_waters=True,
                    n_proteins=True,
                )
                == counts
            )
        assert msm.get(item, element="group", selection=[3, 2, 2], n_proteins=True) == 1
        assert msm.get(item, element="group", selection=[3], n_proteins=True) == 0


def test_v03_negative_group_index_is_absent(tmp_path):
    import shutil
    from pathlib import Path

    path = tmp_path / "old.h5msm"
    shutil.copyfile(
        Path(__file__).parent / "data" / "alanine_dipeptide_v03.h5msm", path
    )
    with h5py.File(path, "r+") as file:
        file["topology/atoms/group_index"][1] = -1
    assert msm.get(
        path, element="atom", selection=[1, 0, 1], group_index=True, molecule_index=True
    ) == [[None, 0, None], [None, 0, None]]


@pytest.mark.parametrize(
    "system,filename,group_id",
    [("Barnase-Barstar", "1brs.h5msm", "3"), ("Hexokinase 2", "2nzt.h5msm", "17")],
)
def test_read_only_referenced_parent_rows_once(system, filename, group_id, monkeypatch):
    path = msm.systems[system][filename]
    calls = []
    original = h5py.Dataset.__getitem__

    def observe(dataset, key, *args, **kwargs):
        if dataset.name.startswith(("/topology/", "/chemical_states/", "/structures/")):
            indices = np.arange(len(dataset))[key]
            calls.append((dataset.name, tuple(indices)))
        return original(dataset, key, *args, **kwargs)

    def forbidden(dataset, *args, **kwargs):
        pytest.fail(f"Unexpected full-array read {dataset.name}")

    monkeypatch.setattr(h5py.Dataset, "__getitem__", observe)
    monkeypatch.setattr(h5py.Dataset, "read_direct", forbidden)
    monkeypatch.setattr(h5py.Dataset, "__array__", forbidden)
    assert msm.get(
        path,
        element="atom",
        selection=[2, 0, 2],
        group_id=True,
        chain_id=True,
        molecule_id=True,
        entity_id=True,
    ) == [[x] * 3 for x in [group_id, "A", "0", "1"]]
    expected = {
        "atoms": ["group_index", "chain_index"],
        "groups": ["group_id", "molecule_index"],
        "chains": ["chain_id"],
        "molecules": ["molecule_id", "entity_index"],
        "entities": ["entity_id"],
    }
    assert sorted(calls) == sorted(
        (f"/topology/{table}/{name}/{part}", (0, 2) if table == "atoms" else (0,))
        for table, columns in expected.items()
        for name in columns
        for part in ("values", "null_mask")
    )
