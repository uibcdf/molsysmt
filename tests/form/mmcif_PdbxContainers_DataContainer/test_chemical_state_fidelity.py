"""Testing canonical chemical-state fidelity for mmCIF containers."""

import pandas as pd
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import FormatError
from molsysmt.form.mmcif_PdbxContainers_DataContainer._bond_state import (
    BondAccumulator,
    metadata_from_chem_comp_bond,
)

from .test_declared_covalent_links import source_with_link
from .test_primary_occupancy import _as_file, _container


@pytest.mark.parametrize("form", ["container", "cif", "cif.gz", "bcif", "bcif.gz"])
def test_deposited_formal_charge_follows_reference_and_selected_states(form, tmp_path):
    source = _container([[0, 1], [0.5, 1], [1, 0]])
    sites = source.getObj("atom_site")
    for index, charge in enumerate(("0", ".", "+1", "?", "0", "?")):
        sites.setValue(charge, "pdbx_formal_charge", index)
    item = source if form == "container" else _as_file(source, tmp_path, form)

    assert msm.get(item, element="atom", selection=[1, 0, 1], formal_charge=True) == [
        None,
        0,
        None,
    ]
    observed = msm.get(
        item,
        element="atom",
        selection=[1, 0, 1],
        structure_indices=[2, 0, 2],
        atom_id=True,
        formal_charge=True,
        occupancy=True,
        output_type="dictionary",
    )
    assert observed["atom_id"] == ["2", "1", "2"]
    assert observed["formal_charge"] == [None, 0, None]
    assert observed["occupancy"].tolist() == [[0, 1, 0], [1, 0, 1], [0, 1, 0]]

    orders = [1, 0, 2, 1]
    native = msm.convert(item, structure_indices=orders, get_missing_bonds=False)
    destination = msm.convert(native, to_form=tmp_path / "chemistry.h5msm")
    for system in (native, destination, msm.convert(destination)):
        assert list(msm.get(system, structure_id=True)) == ["2", "1", "3", "2"]
        assert msm.get(system, structure_chemical_state_index=True) == [1, 0, 0, 1]
        assert msm.get(system, n_chemical_states=True) == 2
        assert msm.get(system, element="atom", formal_charge=True) == [0, None]
        assert msm.get(
            system,
            element="atom",
            chemical_state="structure",
            structure_indices=[3, 0],
            formal_charge=True,
        ) == [1, None]
        assert msm.get(
            system,
            element="atom",
            chemical_state="structure",
            structure_indices=[2, 1],
            formal_charge=True,
        ) == [0, None]
        assert msm.get(system, n_bonds=True) == 0


def test_recorda_keeps_the_source_model_state_map_and_declared_connectivity(
    tmp_path, monkeypatch
):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    source = source_with_link(models=2)
    sites = source.getObj("atom_site")
    sites.setValue("0", "pdbx_formal_charge", 0)
    sites.setValue("-1", "pdbx_formal_charge", 2)
    path = _as_file(source, tmp_path, "bcif.gz")
    result, view = msm.convert(
        path,
        get_missing_bonds=False,
        structure_indices=[1, 0, 1],
        return_recorda=True,
    )
    assert msm.get(result, structure_chemical_state_index=True) == [1, 0, 1]
    reopened = recorda.inspect_operation(view.journal_path, view.operation_id)
    (leg,) = reopened.operations[0]["outputs"]["conversion_path"]
    assert leg["adapter_indices"]["structure_indices"] == [1, 0, 1]
    assert leg["cif_model_chemistry"] == {
        "scope": "numeric_model_order_before_output_selection",
        "n_models": 2,
        "n_chemical_states": 2,
        "structure_chemical_state_indices": [0, 1],
    }
    assert leg["cif_connectivity"]["inference_enabled"] is False
    assert leg["cif_connectivity"]["declared_bond_count"] == 2
    assert leg["cif_connectivity"]["inferred_bond_count"] == 0
    for state in (0, 1):
        assert msm.get(
            result, element="bond", chemical_state=state, bond_evidence=True
        ) == ["explicit"]


@pytest.mark.parametrize("value", [0.5, "bad", "32768"])
def test_invalid_deposited_formal_charge_names_the_source_atom(value):
    source = _container([[1, 1]])
    source.getObj("atom_site").setValue(value, "pdbx_formal_charge", 1)
    with pytest.raises(FormatError, match=r"pdbx_formal_charge.*_atom_site.id '2'"):
        msm.convert(source, get_missing_bonds=False)


def test_chem_comp_bond_order_and_aromaticity_are_independent():
    attributes = {
        "comp_id": 0,
        "atom_id_1": 1,
        "atom_id_2": 2,
        "value_order": 3,
        "pdbx_aromatic_flag": 4,
    }

    double = metadata_from_chem_comp_bond(["LIG", "C1", "O1", "DOUB", "N"], attributes)
    aromatic = metadata_from_chem_comp_bond(
        ["LIG", "C1", "C2", "AROM", "Y"], attributes
    )

    assert double == {"bond_type": "covalent", "evidence": "explicit", "bond_order": 2}
    assert aromatic["is_aromatic"] is True
    assert "bond_order" not in aromatic


def test_explicit_metadata_upgrades_inference_and_conflicts_fail_closed():
    bonds = BondAccumulator()
    bonds.add((2, 0), bond_type="covalent", evidence="inferred")
    bonds.add((0, 2), bond_order=1, bond_type="covalent", evidence="explicit")
    bonds.add((0, 2), bond_order=2, bond_type="covalent", evidence="explicit")

    table = bonds.to_dataframe()
    assert table.loc[0, "evidence"] == "explicit"
    assert pd.isna(table.loc[0, "bond_order"])
    assert bonds.has_inference is True
    assert bonds.has_conflict is True


def test_deposited_template_reuse_keeps_pair_metadata_independent():
    template = {"bond_order": 1, "evidence": "explicit"}
    bonds = BondAccumulator()
    bonds.add((3, 1), **template)
    bonds.add((5, 4), **template)
    bonds.add((1, 3), bond_order=2, evidence="explicit")
    bonds.add((2, 0), is_aromatic=True)
    table = bonds.to_dataframe()
    assert table[["atom1_index", "atom2_index"]].values.tolist() == [
        [0, 2],
        [1, 3],
        [4, 5],
    ]
    assert table.evidence.tolist() == ["inferred", "explicit", "explicit"]
    assert table.bond_type.tolist() == ["covalent"] * 3
    assert table.bond_order.isna().tolist() == [True, True, False]
    assert table.bond_order.iloc[2] == 1
    assert table.is_aromatic.isna().tolist() == [False, True, True]
    assert template == {"bond_order": 1, "evidence": "explicit"}
    assert bonds.has_conflict and bonds.has_inference


def test_altloc_remap_preserves_whole_bond_records():
    bonds = BondAccumulator()
    bonds.add((1, 3), bond_order=2, is_aromatic=True, evidence="explicit")

    remapped = bonds.remap([0, 1, 2], replacements={3: 2}).to_dataframe()

    assert remapped[["atom1_index", "atom2_index"]].values.tolist() == [[1, 2]]
    assert remapped.loc[0, "bond_order"] == 2
    assert bool(remapped.loc[0, "is_aromatic"]) is True
    assert remapped.loc[0, "evidence"] == "explicit"


def test_real_container_preserves_orders_aromaticity_and_evidence(hp35_bcif_gz_file):
    container = msm.convert(
        str(hp35_bcif_gz_file),
        to_form="mmcif.PdbxContainers.DataContainer",
    )
    topology = msm.convert(container, to_form="molsysmt.MolSys")

    assert set(
        topology.chemical_states._resolve_chemical_state()
        .bonds["bond_order"]
        .dropna()
        .astype(int)
    ) == {1, 2}
    assert (
        topology.chemical_states._resolve_chemical_state()
        .bonds["is_aromatic"]
        .fillna(False)
        .any()
    )
    assert set(
        topology.chemical_states._resolve_chemical_state().bonds["evidence"].dropna()
    ) == {"explicit", "inferred"}
    assert (
        topology.chemical_states._resolve_chemical_state().connectivity_completeness
        == "partial"
    )


@pytest.mark.parametrize("form", ["container", "cif", "cif.gz", "bcif", "bcif.gz"])
def test_unknown_order_code_is_reported_and_strictly_rejected(form, tmp_path):
    pytest.importorskip("mmcif")
    from mmcif.api.DataCategory import DataCategory
    from mmcif.api.PdbxContainers import DataContainer

    container = DataContainer("synthetic")
    container.append(
        DataCategory(
            "chem_comp_bond",
            attributeNameList=["comp_id", "atom_id_1", "atom_id_2", "value_order"],
            rowList=[["LIG", "C1", "C2", "UNKNOWN"]],
        )
    )

    item = container if form == "container" else _as_file(container, tmp_path, form)
    report = msm.get_conversion_report(item, to_form="molsysmt.MolSys")

    assert report.outcome == "lossy"
    assert [issue.attribute for issue in report.issues] == ["bond_order"]
    with pytest.raises(msm.NotCompatibleConversionError, match="Strict conversion"):
        msm.convert(item, to_form="molsysmt.Topology", strict=True)


def test_undeclared_contextual_group_does_not_gain_edges_or_complete_status():
    from mmcif.api.DataCategory import DataCategory
    from mmcif.api.PdbxContainers import DataContainer

    source = DataContainer("unresolved")
    source.append(
        DataCategory(
            "chem_comp",
            attributeNameList=["id", "type"],
            rowList=[["GLH", "NON-POLYMER"]],
        )
    )
    source.append(
        DataCategory(
            "pdbx_entity_nonpoly",
            attributeNameList=["entity_id", "name", "comp_id"],
            rowList=[["1", "Unresolved group", "GLH"]],
        )
    )
    source.append(
        DataCategory(
            "entity",
            attributeNameList=["id", "type", "pdbx_description"],
            rowList=[["1", "non-polymer", "Unresolved group"]],
        )
    )
    source.append(
        DataCategory(
            "struct_asym", attributeNameList=["id", "entity_id"], rowList=[["A", "1"]]
        )
    )
    names = ["N", "CA", "C", "O", "CB", "CG", "CD", "OE1", "OE2"]
    attributes = [
        "group_PDB",
        "id",
        "type_symbol",
        "label_atom_id",
        "label_alt_id",
        "label_comp_id",
        "label_asym_id",
        "label_entity_id",
        "label_seq_id",
        "pdbx_PDB_ins_code",
        "Cartn_x",
        "Cartn_y",
        "Cartn_z",
        "occupancy",
        "B_iso_or_equiv",
        "pdbx_formal_charge",
        "auth_seq_id",
        "auth_comp_id",
        "auth_asym_id",
        "auth_atom_id",
        "pdbx_PDB_model_num",
    ]
    rows = []
    for i, name in enumerate(names):
        element = "N" if name == "N" else "O" if name.startswith("O") else "C"
        rows.append(
            [
                "HETATM",
                str(i + 1),
                element,
                name,
                ".",
                "GLH",
                "A",
                "1",
                "1",
                "?",
                str(float(i)),
                "0",
                "0",
                "1",
                "0",
                "?",
                "1",
                "GLH",
                "A",
                name,
                "1",
            ]
        )
    source.append(DataCategory("atom_site", attributeNameList=attributes, rowList=rows))
    output = msm.convert(source, to_form="molsysmt.MolSys")
    state = output.chemical_states._resolve_chemical_state()
    assert output.topology.groups["group_name"].tolist() == ["GLH"]
    assert output.topology.group_naming_schemes == (None,)
    assert len(state.bonds) == 0
    assert state.connectivity_completeness == "partial"
