"""Retain mmCIF atom-site correspondence when author names are unavailable."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import FormatError
from molsysmt.native import MolSys

from .test_primary_occupancy import _container


def test_label_only_model_archive_preserves_source_sites(tmp_path):
    path = tmp_path / "predicted.cif"
    path.write_text(
        """data_predicted
loop_
_entity.id
_entity.type
_entity.pdbx_description
1 polymer Peptide
2 non-polymer Magnesium
loop_
_entity_poly.entity_id
_entity_poly.type
1 'polypeptide(L)'
loop_
_entity_poly_seq.entity_id
_entity_poly_seq.num
_entity_poly_seq.mon_id
1 1 ALA
loop_
_chem_comp.id
_chem_comp.type
ALA 'L-PEPTIDE LINKING'
MG NON-POLYMER
loop_
_pdbx_nonpoly_scheme.entity_id
_pdbx_nonpoly_scheme.mon_id
2 MG
loop_
_atom_site.id
_atom_site.type_symbol
_atom_site.label_atom_id
_atom_site.label_alt_id
_atom_site.label_comp_id
_atom_site.label_asym_id
_atom_site.label_entity_id
_atom_site.label_seq_id
_atom_site.pdbx_PDB_ins_code
_atom_site.Cartn_x
_atom_site.Cartn_y
_atom_site.Cartn_z
_atom_site.occupancy
_atom_site.B_iso_or_equiv
_atom_site.auth_seq_id
_atom_site.auth_asym_id
_atom_site.pdbx_PDB_model_num
001 N N . ALA A 1 1 ? 1 2 3 1.0 90 0012 X 1
050 C CA . ALA A 1 1 ? 2 3 4 1.0 85 0012 X 1
mg-1 MG MG . MG B 2 . ? -2 0 5 1.0 80 7 Y 1
""",
        encoding="utf-8",
    )
    result = msm.convert(path, to_form="molsysmt.MolSys")
    assert isinstance(result, MolSys)
    observed = msm.get(
        result,
        element="atom",
        atom_id=True,
        atom_name=True,
        group_id=True,
        group_name=True,
        chain_id=True,
        chain_name=True,
        entity_type=True,
        output_type="dictionary",
    )
    expected = {
        "atom_id": ["001", "050", "mg-1"],
        "atom_name": ["N", "CA", "MG"],
        "group_id": ["0012", "0012", "7"],
        "group_name": ["ALA", "ALA", "MG"],
        "chain_id": ["A", "A", "B"],
        "chain_name": ["X", "X", "Y"],
        "entity_type": ["peptide", "peptide", "ion"],
    }
    assert {name: list(values) for name, values in observed.items()} == expected
    coordinates = msm.pyunitwizard.get_value(
        msm.get(result, coordinates=True), to_unit="nm"
    )
    assert coordinates.shape == (1, 3, 3)
    np.testing.assert_allclose(
        coordinates, [[[0.1, 0.2, 0.3], [0.2, 0.3, 0.4], [-0.2, 0, 0.5]]]
    )


@pytest.mark.parametrize("missing", ["?", ".", None, "  "])
def test_each_atom_and_component_prefers_its_usable_author_name(missing):
    source = _container([[1.0, 1.0]])
    sites = source.getObj("atom_site")
    sites.setValue("C_AUTHOR", "auth_atom_id", 0)
    sites.setValue(missing, "auth_comp_id", 0)
    sites.setValue(missing, "auth_atom_id", 1)
    sites.setValue("L_AUTHOR", "auth_comp_id", 1)
    sites.setValue("2", "auth_seq_id", 1)
    sites.setValue("2", "label_seq_id", 1)

    result = msm.convert(source, to_form="molsysmt.MolSys", get_missing_bonds=False)
    assert list(msm.get(result, element="atom", atom_name=True)) == ["C_AUTHOR", "O1"]
    assert list(msm.get(result, element="group", group_name=True)) == [
        "LIG",
        "L_AUTHOR",
    ]


@pytest.mark.parametrize("field", ["atom_id", "comp_id"])
@pytest.mark.parametrize("remove_columns", [False, True])
def test_missing_both_names_identifies_atom_site_and_fields(field, remove_columns):
    source = _container([[1.0, 1.0]])
    sites = source.getObj("atom_site")
    for name, missing in ((f"auth_{field}", "?"), (f"label_{field}", ".")):
        if remove_columns:
            sites.removeAttribute(name)
        else:
            sites.setValue(missing, name, 0)

    with pytest.raises(
        FormatError, match=rf"_atom_site.id '1'.*auth_{field}.*label_{field}"
    ):
        msm.convert(source, to_form="molsysmt.MolSys")
