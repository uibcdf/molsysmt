from pathlib import Path

import h5py
import numpy as np
import pandas as pd
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw


def test_public_h5msm_selection_keeps_observations_on_their_axes(rich_molsys, tmp_path):
    source = rich_molsys
    source.chemical_states.append_state()
    source.chemical_states.add_bonds([[0, 3]], chemical_state=1)
    msm.set(source, structure_chemical_state_index=[0, 1, 1])
    occupancies = np.array([[1, 0, 0.5, 0], [0, 1, 1, 1], [np.nan, 1, 1, 0]])
    b_factors = np.array([[0, 1, 2, 3], [4, 5, 6, 7], [8, 9, 10, np.nan]])
    source.structures.occupancy = occupancies
    source.structures.b_factor = puw.quantity(b_factors, "angstrom**2")
    source_coordinates = puw.get_value(source.structures.coordinates, to_unit="nm")
    structures = [2, 0, 2]
    path = tmp_path / "whole.h5msm"
    msm.convert(source, to_form=path)
    with h5py.File(path, "r") as stored:
        assert stored.attrs["version"] == "1.0"
    original = path.read_bytes()

    selected_path = tmp_path / "selected.h5msm"
    written = msm.extract(
        path,
        selection=[3, 0],
        structure_indices=structures,
        output_filename=selected_path,
    )
    assert Path(written) == selected_path
    resident_subset = msm.extract(
        source,
        selection=[3, 0],
        structure_indices=structures,
        to_form="molsysmt.MolSys",
    )

    for system, selection, rows, ordered_atoms in (
        (source, [3, 0, 3], structures, [3, 0, 3]),
        (path, [3, 0, 3], structures, [3, 0, 3]),
        (msm.convert(path), [3, 0, 3], structures, [3, 0, 3]),
        (selected_path, "all", "all", [0, 3]),
        (msm.convert(selected_path), "all", "all", [0, 3]),
        (resident_subset, "all", "all", [0, 3]),
    ):
        ids, groups, coordinates, occupancy, b_factor = msm.get(
            system,
            element="atom",
            selection=selection,
            structure_indices=rows,
            atom_id=True,
            group_id=True,
            coordinates=True,
            occupancy=True,
            b_factor=True,
        )
        assert ids == [["100", "101", "102", "103"][i] for i in ordered_atoms]
        assert groups == [["10", "10", "11", "11"][i] for i in ordered_atoms]
        assert coordinates.shape == (3, len(ordered_atoms), 3)
        assert puw.get_unit(coordinates) == puw.unit("nm")
        assert puw.get_unit(b_factor) == puw.unit("nm**2")
        np.testing.assert_array_equal(
            puw.get_value(coordinates, to_unit="nm"),
            source_coordinates[structures][:, ordered_atoms],
        )
        np.testing.assert_array_equal(
            occupancy, occupancies[structures][:, ordered_atoms]
        )
        np.testing.assert_allclose(
            puw.get_value(b_factor, to_unit="nm**2"),
            b_factors[structures][:, ordered_atoms] * 0.01,
            rtol=0,
            atol=1e-15,
        )
        assert msm.get(
            system,
            structure_indices=rows,
            structure_id=True,
            structure_chemical_state_index=True,
            output_type="dictionary",
        ) == dict(
            structure_id=["50", "10", "50"], structure_chemical_state_index=[1, 0, 1]
        )
        assert not msm.has_attribute(system, "velocities")

    for system in (resident_subset, selected_path, msm.convert(selected_path)):
        assert msm.get(system, element="group", group_id=True) == ["10", "11"]
        assert msm.get(system, element="bond", chemical_state=0, n_bonds=True) == 0
        np.testing.assert_array_equal(
            msm.get(system, element="bond", chemical_state=1, bonded_atom_pairs=True),
            [[0, 1]],
        )
    assert path.read_bytes() == original


def test_public_h5msm_extraction_records_the_selected_source_axes(
    rich_molsys, tmp_path, monkeypatch
):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "journals"))
    path = msm.convert(rich_molsys, to_form=tmp_path / "full.h5msm")
    subset, view = msm.extract(
        path,
        selection=[2, 0],
        structure_indices=[2, 0, 2],
        output_filename=tmp_path / "subset.h5msm",
        return_recorda=True,
    )
    assert msm.get(subset, element="atom", atom_id=True) == ["100", "102"]
    reopened = recorda.inspect_operation(view.journal_path, view.operation_id)
    assert reopened == view
    assert reopened.status == "succeeded"
    native_projection = reopened.operations[-1]
    (leg,) = native_projection["outputs"]["conversion_path"]
    assert leg["source_form"] == leg["target_form"] == "molsysmt.MolSys"
    assert sorted(leg["adapter_indices"]["atom_indices"]) == [0, 2]
    assert leg["adapter_indices"]["structure_indices"] == [2, 0, 2]


def _roundtrip_h5msm(molsys, filename, float_precision):
    from molsysmt.form.molsysmt_MolSys.to_file_h5msm import to_file_h5msm

    to_file_h5msm(
        molsys,
        output_filename=str(filename),
        float_precision=float_precision,
        int_precision=float_precision,
    )
    return msm.convert(str(filename), to_form="molsysmt.MolSys")


def test_h5msm_preserves_missing_bond_metadata_as_missing(rich_molsys, tmp_path):
    filename = tmp_path / "missing.h5msm"
    output = _roundtrip_h5msm(rich_molsys, filename, "single")

    assert (
        output.chemical_states._resolve_chemical_state().bonds["bond_order"].tolist()[0]
        == 1
    )
    assert pd.isna(
        output.chemical_states._resolve_chemical_state().bonds["bond_order"].tolist()[1]
    )
    assert pd.isna(
        output.chemical_states._resolve_chemical_state().bonds["bond_type"].tolist()[0]
    )
    assert (
        output.chemical_states._resolve_chemical_state().bonds["bond_type"].tolist()[2]
        == "covalent"
    )
    assert msm.get(str(filename), element="system", n_polysaccharides=True) == 0


def test_h5msm_04_preserves_normalized_bond_fields(rich_molsys, tmp_path):
    molsys = rich_molsys.copy()
    bonds = molsys.chemical_states._get_chemical_state_bonds().copy()
    bonds["is_conjugated"] = pd.array([True, pd.NA, pd.NA], dtype="boolean")
    molsys.chemical_states._set_chemical_state_bonds(bonds)

    filename = tmp_path / "rich-bond.h5msm"
    msm.convert(molsys, to_form="file:h5msm", output_filename=str(filename))
    restored = msm.convert(filename, to_form="molsysmt.MolSys")

    assert restored.chemical_states.get_bonds()["is_conjugated"].tolist() == [
        True,
        pd.NA,
        pd.NA,
    ]


def test_legacy_h5msm_single_and_double_precision_have_explicit_numeric_contracts(
    rich_molsys, tmp_path
):
    single = _roundtrip_h5msm(rich_molsys, tmp_path / "single.h5msm", "single")
    double = _roundtrip_h5msm(rich_molsys, tmp_path / "double.h5msm", "double")
    expected_coordinates = puw.get_value(
        rich_molsys.structures.coordinates, to_unit="nm"
    )
    expected_box = puw.get_value(rich_molsys.structures.box, to_unit="nm")

    np.testing.assert_allclose(
        puw.get_value(single.structures.coordinates, to_unit="nm"),
        expected_coordinates,
        rtol=1e-6,
        atol=1e-7,
    )
    np.testing.assert_allclose(
        puw.get_value(single.structures.box, to_unit="nm"),
        expected_box,
        rtol=1e-6,
        atol=1e-7,
    )
    np.testing.assert_allclose(
        puw.get_value(double.structures.coordinates, to_unit="nm"),
        expected_coordinates,
        rtol=0.0,
        atol=1e-14,
    )
    np.testing.assert_allclose(
        puw.get_value(double.structures.box, to_unit="nm"),
        expected_box,
        rtol=0.0,
        atol=1e-14,
    )


def test_legacy_h5msm_writer_reads_component_membership_through_native_seam(
    rich_molsys, tmp_path, monkeypatch
):
    from molsysmt.native._chemical_state import Components_DataFrame

    topology = rich_molsys.copy()
    expected = pd.Series([0, 1, 0, 1], dtype="Int64")
    topology.chemical_states._states[0].components = Components_DataFrame(
        n_components=2
    )
    topology.chemical_states._set_component_indices(expected)
    filename = tmp_path / "component-seam-write.h5msm"

    from molsysmt.form.molsysmt_MolSys.to_file_h5msm import to_file_h5msm

    to_file_h5msm(topology, output_filename=str(filename))

    with h5py.File(filename, "r") as file:
        np.testing.assert_array_equal(
            file["topology"]["atoms"]["component_index"][:],
            expected.to_numpy(dtype=np.int64),
        )


def test_h5msm_reader_restores_component_membership(rich_molsys, tmp_path):
    filename = tmp_path / "component-seam-read.h5msm"
    msm.convert(
        rich_molsys,
        to_form="file:h5msm",
        output_filename=str(filename),
    )
    restored = msm.convert(str(filename), to_form="molsysmt.MolSys")

    np.testing.assert_array_equal(
        restored.chemical_states._get_component_indices().to_numpy(dtype=np.int64),
        rich_molsys.chemical_states._get_component_indices().to_numpy(dtype=np.int64),
    )
    assert (
        restored.chemical_states.get_bonds()
        is restored.chemical_states._resolve_chemical_state().bonds
    )
    assert (
        restored.chemical_states._resolve_chemical_state().components
        is restored.chemical_states._resolve_chemical_state().components
    )
