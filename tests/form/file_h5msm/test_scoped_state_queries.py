"""Receive state-specific inventory and bound H5MSM I/O through public calls."""

import os
import warnings
from contextlib import closing
from pathlib import Path

import h5py
import numpy as np
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import LegacyH5MSMWarning, StructuralInconsistencyError
from molsysmt.form.molsysmt_MolSys.to_file_h5msm import to_file_h5msm as write_legacy
from molsysmt.native import H5MSMFileHandler, MolSys, Structures
from tests.native import test_chemical_domain_separation as records

states = records.states
system = records.system


@pytest.fixture(params=["0.4", "1.0"])
def two_states(tmp_path, request):
    source = MolSys(n_atoms=4)
    source.topology.atoms["atom_type"] = ["C"] * 4
    source.topology.atoms["atom_id"] = ["12", "15", "27", "99"]
    source.topology.atoms["atom_name"] = ["A", "B", "C", "D"]
    source.topology.atoms["isotope"] = [12, 13, 14, 13]
    source.chemical_states.append_state()
    for state, edges in enumerate(([[0, 1], [1, 2]], [[0, 2], [1, 3]])):
        msm.set(
            source,
            element="atom",
            chemical_state=state,
            formal_charge=[state, -state, 1 - state, 0],
        )
        source.chemical_states.add_bonds(edges, chemical_state=state)
    source.structures = Structures(
        coordinates=msm.pyunitwizard.quantity(
            np.arange(24, dtype=float).reshape(2, 4, 3) / 10, "nm"
        )
    )
    source._set_structure_chemical_state_indices([0, 1])
    path = tmp_path / "states.h5msm"
    if request.param == "0.4":
        write_legacy(source, output_filename=path)
    else:
        msm.h5msm.write(source, path)
    return path, request.param


def _watch(path, monkeypatch):
    handles = []
    rows = []
    original = h5py.File.__init__
    read = h5py.Dataset.__getitem__

    def opened(file, name, *args, **kwargs):
        original(file, name, *args, **kwargs)
        # HDF5 objects can acquire wrappers around an existing ID without
        # opening the path. Count actual path opens and keep handles alive.
        if (
            isinstance(name, (str, bytes, os.PathLike))
            and Path(os.fsdecode(name)).resolve() == path
        ):
            handles.append(file)

    def selected(dataset, key, *args, **kwargs):
        rows.append(dataset.name)
        return read(dataset, key, *args, **kwargs)

    monkeypatch.setattr(h5py.File, "__init__", opened)
    monkeypatch.setattr(h5py.Dataset, "__getitem__", selected)
    return handles, rows


def _query(path, state, structures=(1, 1)):
    return msm.get(
        path,
        element="atom",
        selection=[2, 0, 2],
        structure_indices=list(structures),
        chemical_state=state,
        atom_id=True,
        isotope=True,
        formal_charge=True,
        inner_bonded_atoms=True,
        output_type="dictionary",
    )


def test_state_queries_do_not_change_reference_or_read_coordinates(
    two_states, monkeypatch
):
    path, version = two_states
    handles, rows = _watch(path, monkeypatch)
    expected = dict(
        atom_id=["27", "12", "27"],
        isotope=[14, 12, 14],
        formal_charge=[0, 1, 0],
        inner_bonded_atoms=[[0], [2], [0]],
    )
    for state in (1, "structure"):
        handles.clear()
        assert _query(path, state) == expected
        assert 0 < len(handles) <= (3 if version == "0.4" else 2)
        assert all(not file.id.valid for file in handles)
    assert not any(name.startswith("/structures/coordinates") for name in rows)
    with pytest.raises(StructuralInconsistencyError, match="multiple chemical states"):
        _query(path, "structure", structures=[0, 1])
    assert all(not file.id.valid for file in handles)
    assert _query(path, "reference") == dict(
        expected, formal_charge=[1, 0, 1], inner_bonded_atoms=[[], [], []]
    )


def test_catalog_reads_once_and_reports_only_available_fields(two_states, monkeypatch):
    path, version = two_states
    handles, rows = _watch(path, monkeypatch)
    with warnings.catch_warnings(record=True) as records:
        warnings.simplefilter("always", LegacyH5MSMWarning)
        catalog = set(msm.get_attributes(path))
    assert sum(issubclass(w.category, LegacyH5MSMWarning) for w in records) == int(
        version == "0.4"
    )
    assert 0 < len(handles) <= (3 if version == "0.4" else 2)
    assert all(not file.id.valid for file in handles)
    assert not any(name.startswith("/structures/coordinates") for name in rows)
    assert {
        "formal_charge",
        "inner_bonded_atoms",
        "inner_bond_index",
        "isotope",
        "coordinates",
    } <= catalog
    assert (
        not {
            "box",
            "box_shape",
            "group_name",
            "time",
            "structure_id",
            "occupancy",
            "alternate_location",
            "bioassembly",
        }
        & catalog
    )
    assert msm.has_attribute(path, "box", include_none=True)
    assert not msm.has_attribute(path, "box")
    assert all(not file.id.valid for file in handles)


@pytest.mark.parametrize("version", ["0.4", "0.5", "0.6", "1.0"])
def test_system_inner_indices_belong_to_the_requested_state(
    system, version, tmp_path, monkeypatch
):
    from molsysmt.form import file_h5msm

    path = tmp_path / "edges.h5msm"
    if version == "0.4":
        write_legacy(system, output_filename=path)
        with closing(H5MSMFileHandler(path)) as handler:
            assert msm.get(handler, inner_bond_index=True) == [0, 1]
            assert handler.file.id.valid
    else:
        msm.h5msm.write(system, path, format_version=version)
    handles, reads = _watch(path, monkeypatch)
    assert file_h5msm.get_inner_bond_index_from_system(str(path)) == [0, 1]
    assert msm.get(path, chemical_state=1, inner_bond_index=True) == [0]
    # A selection on the default system query projects onto the atom axis.
    for state, expected in [(0, [[1], [1], [1]]), (1, [[], [], []])]:
        query = dict(selection=[2, 1, 2], chemical_state=state, inner_bond_index=True)
        assert msm.get(system, **query) == expected
        assert msm.get(path, **query) == expected
    for state, expected in [(1, [0]), ("structure", [0]), ("reference", [0, 1])]:
        result = msm.get(
            path,
            element="system",
            chemical_state=state,
            structure_indices=[1],
            inner_bond_index=True,
            bond_index=True,
            output_type="dictionary",
        )
        assert result == {"inner_bond_index": expected, "bond_index": expected}
    assert handles and all(not handle.id.valid for handle in handles)
    assert not any(name.startswith("/structures/coordinates") for name in reads)


def test_bonds_and_structure_assignment_share_the_selected_state(two_states):
    path, _ = two_states
    for state, expected in [
        (1, [[0, 2], [1, 3]]),
        ("structure", [[0, 2], [1, 3]]),
        ("reference", [[0, 1], [1, 2]]),
    ]:
        pairs = msm.get(
            path,
            element="bond",
            chemical_state=state,
            structure_indices=[1],
            bonded_atom_pairs=True,
        )
        np.testing.assert_array_equal(pairs, expected)
    assert msm.get(path, structure_chemical_state_index=True) == [0, 1]


def test_state_predicate_and_coordinate_rows_stay_on_original_axes(two_states):
    path, _ = two_states
    for state, selected in [(1, [0]), ("structure", [0]), ("reference", [2])]:
        np.testing.assert_equal(
            msm.select(
                path,
                selection="formal_charge==1",
                chemical_state=state,
                structure_indices=[1],
            ),
            selected,
        )
    observed = msm.get(
        path,
        element="atom",
        selection=[2, 0, 2],
        chemical_state=1,
        structure_indices=[1, 0, 1],
        formal_charge=True,
        atom_id=True,
        coordinates=True,
        output_type="dictionary",
    )
    assert observed["formal_charge"] == [0, 1, 0]
    assert observed["atom_id"] == ["27", "12", "27"]
    expected = np.arange(24, dtype=float).reshape(2, 4, 3) / 10
    np.testing.assert_allclose(
        msm.pyunitwizard.get_value(observed["coordinates"], to_unit="nm"),
        expected[[1, 0, 1]][:, [2, 0, 2]],
        rtol=1e-6,
    )
