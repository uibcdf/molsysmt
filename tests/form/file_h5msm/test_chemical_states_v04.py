"""H5MSM 0.4 chemical-state persistence and 0.3 migration tests."""

from pathlib import Path

import h5py
import numpy as np
import pandas as pd
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import FormatError, StructuralInconsistencyError
from molsysmt.form.molsysmt_MolSys.to_file_h5msm import (
    to_file_h5msm as write_legacy_molsys,
)
from molsysmt.native import MolSys, Structures
from molsysmt.native._chemical_state import _ChemicalStateStorage


def _rich_molsys():
    topology = MolSys(n_atoms=4)
    topology.topology.atoms["atom_id"] = ["7", "7", "9", "10"]
    topology.topology.atoms["atom_name"] = ["C1", "N1", "O1", "H1"]
    topology.topology.atoms["isotope"] = pd.array(
        [13, pd.NA, 18, pd.NA], dtype="UInt16"
    )
    topology.chemical_states._set_component_indices([0, 0, 0, 0])
    topology.chemical_states._resolve_chemical_state().components.loc[0] = [
        "cmp",
        "ligand",
        "small molecule",
    ]
    state = topology.chemical_states._resolve_chemical_state()
    state.state_id = "neutral"
    state.connectivity_completeness = "complete"
    state.component_completeness = "complete"
    state.component_evidence = "explicit"
    state.provenance_index = 3
    msm.set(
        topology,
        element="atom",
        formal_charge=[0, 1, -1, None],
        atom_is_aromatic=[True, True, False, None],
        n_unpaired_electrons=[0, 0, 1, None],
        n_implicit_hydrogens=[0, 0, 0, None],
        allows_implicit_hydrogens=[False, False, True, None],
        atom_stereochemistry=["R", "unspecified", None, None],
    )
    topology.chemical_states._append_chemical_state_bonds(
        [[0, 1], [1, 2]],
        bond_id=["b", None],
        bond_order=[1, None],
        fractional_bond_order=[None, 1.5],
        bond_type=["covalent", "dative"],
        is_aromatic=[True, False],
        is_conjugated=[True, None],
        stereochemistry=["E", None],
        stereo_atom1_index=[2, None],
        stereo_atom2_index=[3, None],
        donor_atom_index=[None, 1],
        acceptor_atom_index=[None, 2],
        joins_components=[True, False],
        evidence=["explicit", "inferred"],
        provenance_index=[3, None],
    )
    return topology


def test_v04_export_rejects_order_evidence_before_creating_destination(tmp_path):
    source = msm.convert(
        msm.systems["caffeine"]["caffeine.sdf"], to_form="molsysmt.MolSys"
    )
    output = tmp_path / "legacy.h5msm"
    with pytest.raises(ValueError, match="Bond order evidence requires modular H5MSM"):
        write_legacy_molsys(source, output_filename=output)
    assert not output.exists()


def test_v04_roundtrip_preserves_full_reference_state(tmp_path):
    topology = _rich_molsys()
    filename = tmp_path / "rich.h5msm"

    write_legacy_molsys(topology, output_filename=filename)
    observed = msm.convert(filename, to_form="molsysmt.MolSys")

    with h5py.File(filename, "r") as file:
        assert file.attrs["version"] == "0.4"
        assert (
            file["topology/components"].id
            == file["topology/chemical_states/0/components"].id
        )
        assert (
            file["topology/bonds/atom1_index"].id
            == file["topology/chemical_states/0/bonds/atom1_index"].id
        )
        assert (
            file["topology/bonds/order"].id
            == file["topology/chemical_states/0/bonds/bond_order"].id
        )
        assert (
            file["topology/atoms/component_index"].id
            == file["topology/chemical_states/0/component_indices"].id
        )

    state = observed.chemical_states._resolve_chemical_state()
    assert state.state_id == "neutral"
    assert state.connectivity_completeness == "complete"
    assert state.component_completeness == "complete"
    assert state.component_evidence == "explicit"
    assert state.provenance_index == 3
    assert state.atom_attributes.equals(
        topology.chemical_states._resolve_chemical_state().atom_attributes
    )
    assert state.component_indices.equals(
        topology.chemical_states._get_component_indices()
    )
    assert state.components.astype("string").equals(
        topology.chemical_states._resolve_chemical_state().components.astype("string")
    )
    assert state.bonds.equals(topology.chemical_states._resolve_chemical_state().bonds)
    assert observed.topology.atoms["atom_id"].tolist() == ["7", "7", "9", "10"]
    assert observed.topology.atoms["isotope"].equals(topology.topology.atoms["isotope"])
    assert msm.get(filename, element="atom", isotope=True)[0] == 13
    assert msm.get(filename, element="atom", formal_charge=True)[:3] == [0, 1, -1]
    assert msm.get(filename, element="atom", atom_is_aromatic=True)[:3] == [
        True,
        True,
        False,
    ]
    assert msm.has_attribute(filename, "atom_stereochemistry")


def test_v04_roundtrip_preserves_multiple_states_without_reference(tmp_path):
    topology = _rich_molsys()
    second_index = topology.chemical_states._append_state(
        _ChemicalStateStorage(n_atoms=topology.topology.n_atoms, state_id="radical")
    )
    topology.chemical_states._set_chemical_state_atom_attribute(
        "formal_charge", [1, 0, -1, 0], state_index=second_index
    )
    topology.chemical_states._set_component_indices(
        [0, 0, 1, 1], state_index=second_index
    )
    second = topology.chemical_states._resolve_chemical_state(second_index)
    second.components = (
        topology.chemical_states._resolve_chemical_state().components.copy()
    )
    second.components.loc[1] = ["solvent", "water", "water"]
    topology.chemical_states._append_chemical_state_bonds(
        [[0, 2]],
        bond_order=[2],
        bond_type=["covalent"],
        joins_components=[True],
        state_index=second_index,
    )
    topology.chemical_states._set_reference_index(None)
    filename = tmp_path / "multi.h5msm"

    write_legacy_molsys(topology, output_filename=filename)
    observed = msm.convert(filename, to_form="molsysmt.MolSys")

    assert msm.get(filename, element="system", n_chemical_states=True) == 2
    assert msm.get(filename, element="system", chemical_state_id=True) == [
        "neutral",
        "radical",
    ]
    assert len(observed.chemical_states._states) == 2
    assert observed.chemical_states.reference_chemical_state_index is None
    assert observed.chemical_states._states[0].state_id == "neutral"
    assert observed.chemical_states._states[1].state_id == "radical"
    assert observed.chemical_states._states[1].component_indices.tolist() == [
        0,
        0,
        1,
        1,
    ]
    assert observed.chemical_states._states[1].bonds["bond_order"].tolist() == [2]
    metadata = msm.get(
        observed,
        element="system",
        output_type="dictionary",
        chemical_state_index=True,
        chemical_state_id=True,
        n_chemical_states=True,
        reference_chemical_state_index=True,
    )
    assert metadata == {
        "chemical_state_index": [0, 1],
        "chemical_state_id": ["neutral", "radical"],
        "n_chemical_states": 2,
        "reference_chemical_state_index": None,
    }
    # Completeness/evidence belong to the selected state, not collection inventory.
    for attribute, expected in {
        "connectivity_completeness": ["complete", "partial"],
        "component_completeness": ["complete", "unavailable"],
        "component_evidence": ["explicit", "unknown"],
    }.items():
        assert [
            msm.get(observed, chemical_state=i, **{attribute: True}) for i in (0, 1)
        ] == expected
    with pytest.raises(StructuralInconsistencyError, match="ambiguous"):
        msm.get(observed, element="atom", formal_charge=True)


def test_v04_selected_write_remaps_every_state(tmp_path):
    topology = _rich_molsys()
    second_index = topology.chemical_states._append_state(
        _ChemicalStateStorage(n_atoms=topology.topology.n_atoms, state_id="second")
    )
    topology.chemical_states._set_component_indices(
        [0, 0, 0, 0], state_index=second_index
    )
    topology.chemical_states._resolve_chemical_state(
        second_index
    ).components = topology.chemical_states._resolve_chemical_state().components.copy()
    topology.chemical_states._append_chemical_state_bonds(
        [[1, 2], [2, 3]], bond_order=[1, 1], state_index=second_index
    )
    filename = tmp_path / "selected.h5msm"

    write_legacy_molsys(topology, atom_indices=[1, 2, 3], output_filename=filename)
    observed = msm.convert(filename, to_form="molsysmt.MolSys")

    assert observed.topology.n_atoms == 3
    assert observed.chemical_states._states[0].bonds["atom1_index"].tolist() == [0]
    assert observed.chemical_states._states[0].bonds["atom2_index"].tolist() == [1]
    assert observed.chemical_states._states[1].bonds[
        ["atom1_index", "atom2_index"]
    ].values.tolist() == [[0, 1], [1, 2]]


def test_v03_bundled_file_migrates_to_one_reference_state():
    filename = Path(__file__).parent / "data" / "alanine_dipeptide_v03.h5msm"

    observed = msm.convert(filename, to_form="molsysmt.MolSys")

    assert msm.get(filename, element="system", n_chemical_states=True) == 1
    assert msm.get(filename, element="system", component_evidence=True) == ["unknown"]
    assert len(observed.chemical_states._states) == 1
    assert observed.chemical_states.reference_chemical_state_index == 0
    assert (
        observed.chemical_states._resolve_chemical_state().connectivity_completeness
        == "complete"
    )
    assert (
        observed.chemical_states._resolve_chemical_state().component_evidence
        == "unknown"
    )


def test_v03_numeric_ids_are_normalized_to_strings(tmp_path):
    source = Path(__file__).parent / "data" / "alanine_dipeptide_v03.h5msm"
    filename = tmp_path / "numeric-ids.h5msm"
    filename.write_bytes(source.read_bytes())
    with h5py.File(filename, "r+") as file:
        del file["topology/atoms/atom_id"]
        file["topology/atoms"].create_dataset("atom_id", data=np.arange(22))

    observed = msm.convert(filename, to_form="molsysmt.MolSys")

    assert observed.topology.atoms["atom_id"].tolist() == [
        str(index) for index in range(22)
    ]


def test_unknown_h5msm_version_is_rejected(tmp_path):
    filename = tmp_path / "future.h5msm"
    with h5py.File(filename, "w") as file:
        file.attrs["type"] = "h5msm"
        file.attrs["version"] = "99.0"

    with pytest.raises(FormatError, match="Unsupported H5MSM version"):
        msm.convert(filename, to_form="molsysmt.MolSys")


def test_v04_preserves_materialized_all_null_column(tmp_path):
    topology = MolSys(n_atoms=2)
    topology.chemical_states._resolve_chemical_state().atom_attributes[
        "formal_charge"
    ] = pd.Series(pd.array([pd.NA, pd.NA], dtype="Int16"))
    filename = tmp_path / "nullable.h5msm"

    write_legacy_molsys(topology, output_filename=filename)
    observed = msm.convert(filename, to_form="molsysmt.MolSys")

    assert (
        "formal_charge"
        in observed.chemical_states._resolve_chemical_state().atom_attributes
    )
    assert (
        observed.chemical_states._resolve_chemical_state()
        .atom_attributes["formal_charge"]
        .isna()
        .all()
    )


def test_v04_roundtrip_preserves_zero_state_as_unavailable(tmp_path):
    topology = MolSys(n_atoms=2)
    topology.chemical_states._replace_states([])
    filename = tmp_path / "zero-state.h5msm"

    write_legacy_molsys(topology, output_filename=filename)
    observed = msm.convert(filename, to_form="molsysmt.MolSys")

    assert msm.get(filename, element="system", n_chemical_states=True) == 0
    assert observed.chemical_states._states == []
    assert observed.chemical_states.reference_chemical_state_index is None
    with pytest.raises(StructuralInconsistencyError, match="no chemical state"):
        msm.get(observed, element="atom", formal_charge=True)


def test_v04_molsys_persists_implicit_single_state_association(tmp_path):
    molsys = _rich_molsys()
    molsys.structures = Structures(
        coordinates=msm.pyunitwizard.quantity(np.zeros((2, 4, 3)), "nm")
    )
    filename = tmp_path / "molsys.h5msm"

    write_legacy_molsys(molsys, output_filename=filename)
    observed = msm.convert(filename, to_form="molsysmt.MolSys")

    with h5py.File(filename, "r") as file:
        assert file["structures/chemical_state_index"][:].tolist() == [0, 0]
    assert msm.get(observed, structure_chemical_state_index=True) == [0, 0]
    assert not hasattr(observed.structures, "_chemical_state_indices")


def test_v04_molsys_roundtrip_preserves_nullable_structure_state_mapping(tmp_path):
    molsys = _rich_molsys()
    molsys.chemical_states._append_state(
        _ChemicalStateStorage(n_atoms=4, state_id="product")
    )
    molsys.chemical_states._set_reference_index(None)
    molsys.structures = Structures(
        coordinates=msm.pyunitwizard.quantity(np.zeros((3, 4, 3)), "nm")
    )
    molsys._set_structure_chemical_state_indices([0, 1, pd.NA])
    filename = tmp_path / "mapped-multistate.h5msm"

    write_legacy_molsys(molsys, output_filename=filename)
    observed = msm.convert(filename, to_form="molsysmt.MolSys")
    observed_subset = msm.convert(
        filename,
        to_form="molsysmt.MolSys",
        structure_indices=[1, 2],
    )

    with h5py.File(filename, "r") as file:
        assert file["structures/chemical_state_index"][:].tolist() == [0, 1, -1]
    assert msm.get(filename, structure_chemical_state_index=True) == [0, 1, None]
    assert msm.get(observed, structure_chemical_state_index=True) == [0, 1, pd.NA]
    assert msm.get(observed_subset, structure_chemical_state_index=True) == [1, pd.NA]
    assert not hasattr(observed.structures, "_chemical_state_indices")
