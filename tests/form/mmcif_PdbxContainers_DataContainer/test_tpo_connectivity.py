"""Import phosphothreonine connectivity with exact heavy-atom candidates."""

import warnings

import numpy as np
import pytest
from mmcif.api.DataCategory import DataCategory
from mmcif.api.PdbxContainers import DataContainer

import molsysmt as msm
from molsysmt._private.smonitor import CIFTemplateConnectivityWarning

from .test_primary_occupancy import _as_file


def _tpo_source(*, og1_x=1.441, phosphorus_type="P", explicit=False):
    source = DataContainer("phosphothreonine")
    categories = (
        ("entity", ["id", "type", "pdbx_description"], [["1", "polymer", "Peptide"]]),
        ("entity_poly", ["entity_id", "type"], [["1", "polypeptide(L)"]]),
        ("entity_poly_seq", ["entity_id", "num", "mon_id"], [["1", "1", "TPO"]]),
        ("chem_comp", ["id", "type"], [["TPO", "L-PEPTIDE LINKING"]]),
    )
    for name, fields, rows in categories:
        source.append(DataCategory(name, attributeNameList=fields, rowList=rows))
    atoms = [
        ("CB", "C", 0.0, 0.0),
        ("OG1", "O", og1_x, 0.0),
        ("P", phosphorus_type, og1_x + 1.6, 0.0),
        ("O1P", "O", og1_x + 1.6, 1.52),
        ("O2P", "O", og1_x + 3.12, 0.0),
        ("O3P", "O", og1_x + 1.6, -1.52),
    ]
    source.append(
        DataCategory(
            "atom_site",
            attributeNameList=[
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
                "auth_seq_id",
                "auth_asym_id",
                "pdbx_PDB_model_num",
            ],
            rowList=[
                [
                    str(i),
                    element,
                    name,
                    ".",
                    "TPO",
                    "A",
                    "1",
                    "1",
                    "?",
                    str(x),
                    str(y),
                    "0",
                    "1.0",
                    "90",
                    "160",
                    "A",
                    "1",
                ]
                for i, (name, element, x, y) in enumerate(atoms, start=1308)
            ],
        )
    )
    if explicit:
        source.append(
            DataCategory(
                "chem_comp_bond",
                attributeNameList=["comp_id", "atom_id_1", "atom_id_2", "value_order"],
                rowList=[["TPO", "CB", "OG1", "SING"], ["TPO", "P", "O1P", "DOUB"]],
            )
        )
    return source


EXPECTED_PAIRS = [[0, 1], [1, 2], [2, 3], [2, 4], [2, 5]]


@pytest.mark.parametrize("form", ["cif", "bcif"])
def test_tpo_bonds_use_prepared_template_beyond_the_generic_carbon_oxygen_cutoff(
    form, tmp_path, capsys
):
    path = _as_file(_tpo_source(), tmp_path, form)
    with warnings.catch_warnings():
        warnings.simplefilter("error", CIFTemplateConnectivityWarning)
        molsys = msm.convert(path, to_form="molsysmt.MolSys")
    bonds = molsys.chemical_states.get_bonds()
    assert bonds[["atom1_index", "atom2_index"]].values.tolist() == EXPECTED_PAIRS
    assert bonds.evidence.tolist() == ["inferred"] * 5
    assert "No max bond length defined" not in capsys.readouterr().out
    declared = msm.convert(path, to_form="molsysmt.MolSys", get_missing_bonds=False)
    assert msm.get(declared, n_bonds=True) == 0
    assert msm.get(molsys, connectivity_completeness=True) == "partial"
    np.testing.assert_array_equal(
        msm.pyunitwizard.get_value(molsys.structures.coordinates, to_unit="nm"),
        msm.pyunitwizard.get_value(declared.structures.coordinates, to_unit="nm"),
    )


def test_tpo_template_retains_declared_orders_and_requires_matching_elements():
    compatible = msm.convert(_tpo_source(explicit=True))
    bonds = compatible.chemical_states.get_bonds()
    assert bonds[["atom1_index", "atom2_index"]].values.tolist() == EXPECTED_PAIRS
    assert bonds.evidence.tolist() == [
        "explicit",
        "inferred",
        "explicit",
        "inferred",
        "inferred",
    ]
    assert bonds.loc[[0, 2], "bond_order"].tolist() == [1, 2]
    assert bonds.loc[[1, 3, 4], "bond_order"].isna().all()

    source = _tpo_source(phosphorus_type="S", explicit=True)
    with pytest.warns(CIFTemplateConnectivityWarning, match="heavy_element_conflict"):
        declined = msm.convert(source)
    declared = msm.convert(source, get_missing_bonds=False)
    assert declined.chemical_states.get_bonds().equals(
        declared.chemical_states.get_bonds()
    )
    assert msm.get(declined, connectivity_completeness=True) == "partial"


def test_recorda_keeps_tpo_template_decisions_and_opt_out(tmp_path, monkeypatch):
    recorda = pytest.importorskip("recorda")
    if not hasattr(recorda, "call"):
        pytest.skip("The Recorda development API is required.")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "journal"))
    normal = _tpo_source(explicit=True)
    distorted = _tpo_source(og1_x=2.30)
    system, view = msm.convert(normal, return_recorda=True)
    with pytest.warns(CIFTemplateConnectivityWarning, match="CB–OG1"):
        distorted_system, distorted_view = msm.convert(distorted, return_recorda=True)
    assert msm.get(system, n_bonds=True) == msm.get(distorted_system, n_bonds=True) == 5
    assert recorda.inspect_operation(view.journal_path, view.operation_id) == view
    (operation,) = view.operations
    (normal_leg,) = operation["outputs"]["conversion_path"]
    (distorted_leg,) = distorted_view.operations[0]["outputs"]["conversion_path"]
    report = normal_leg["cif_connectivity"]
    assert report["declared_bond_count"] == 2
    assert report["inferred_bond_count"] == 3
    assert report["tpo_template"]["added_atom_site_id_pairs"] == [
        ["1309", "1310"],
        ["1310", "1312"],
        ["1310", "1313"],
    ]
    reference = report["tpo_template"]["reference"]
    assert reference["source"]["url"].endswith("/TPO.cif")
    assert len(reference["sha256"]) == 64
    assert report["tpo_template"]["discrepancy_count"] == 0
    assert distorted_leg["cif_connectivity"]["tpo_template"]["discrepancy_count"] == 1
    assert (
        "CB–OG1"
        in distorted_leg["cif_connectivity"]["tpo_template"]["discrepancies"][0]
    )

    _, disabled = msm.convert(normal, get_missing_bonds=False, return_recorda=True)
    report = disabled.operations[0]["outputs"]["conversion_path"][0]["cif_connectivity"]
    assert report["inference_enabled"] is False
    assert report["declared_bond_count"] == 2
    assert report["inferred_bond_count"] == 0
    assert report["tpo_template"] is None

    with recorda.session("cif-import", path=tmp_path / "session.jsonl") as session:
        assert msm.get(msm.convert(normal), n_bonds=True) == 5
    (operation,) = session.record.operations
    assert (
        operation["outputs"]["conversion_path"][0]["cif_connectivity"][
            "inference_enabled"
        ]
        is True
    )
