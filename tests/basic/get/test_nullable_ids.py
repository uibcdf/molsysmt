"""Keep missing ID metadata distinct from source strings spelling sentinels."""

import numpy as np
import pandas as pd
import pytest

import molsysmt as msm
from molsysmt.native import MolSys


@pytest.mark.parametrize("native", [False, True])
@pytest.mark.parametrize(
    "element,field", [("atom", "atom_id"), ("group", "group_id"), ("chain", "chain_id")]
)
def test_nullable_ids_remain_missing_in_public_and_native_queries(
    native, element, field
):
    source = MolSys(n_atoms=7, n_groups=7, n_chains=7)
    table = getattr(source.topology, element + "s")
    table[field] = pd.array(
        [None, pd.NA, "<NA>", "None", "nan", "", "37"], dtype="string"
    )
    query = source.get if native else lambda **kwargs: msm.get(source, **kwargs)
    values = query(element=element, **{field: True})
    assert values == [None, None, "<NA>", "None", "nan", "", "37"]
    selected = query(element=element, selection=[3, 0, 6, 0], **{field: True})
    assert selected == ["None", None, "37", None]
    assert table[field].isna().tolist() == [
        True,
        True,
        False,
        False,
        False,
        False,
        False,
    ]


@pytest.mark.parametrize("missing", [None, pd.NA, np.nan])
def test_shared_normalizer_handles_scalar_and_nested_missing_ids(missing):
    from molsysmt.basic.get import _coerce_ids_to_string

    assert _coerce_ids_to_string(missing) is None
    assert _coerce_ids_to_string([[missing, "<NA>"], [7, missing]]) == [
        [None, "<NA>"],
        ["7", None],
    ]
    assert _coerce_ids_to_string(np.array([5.0, np.nan])) == ["5.0", None]


@pytest.mark.parametrize("native", [False, True])
def test_atom_identity_columns_follow_parent_keys_and_selection(native):
    source = MolSys(n_atoms=5, n_groups=2, n_chains=2)
    atoms = source.topology.atoms
    atoms["atom_id"] = pd.array(["000", None, "01", "α", "01"], dtype="string")
    atoms["group_index"] = pd.array([0, 1, None, 0, 2], dtype="Int64")
    atoms["chain_index"] = pd.array([1, 0, 0, None, 1], dtype="Int64")
    groups = source.topology.groups
    groups.index = [1, 0]
    groups["group_id"] = pd.array([None, "007"], dtype="string")
    groups["group_name"] = pd.array(["nan", None], dtype="string")
    source.topology.chains["chain_id"] = pd.array(["", "A"], dtype="string")
    query = source.get if native else lambda **kwargs: msm.get(source, **kwargs)
    columns = query(
        element="atom",
        selection=[3, 1, 2, 0, 4, 1],
        chain_id=True,
        group_id=True,
        group_name=True,
        atom_id=True,
    )
    assert list(columns) == [
        [None, "", "", "A", "A", ""],
        ["007", None, None, "007", None, None],
        [None, "nan", None, None, None, "nan"],
        ["α", None, "01", "000", "01", None],
    ]
    assert all(v is None or type(v) is str for col in columns for v in col)


def test_no_group_inventory_keeps_absent_parent_columns():
    source = MolSys(n_atoms=2)
    assert msm.get(source, element="atom", group_id=True) is None
    assert msm.get(source, element="atom", group_name=True) is None


def test_id_normalizer_keeps_independent_lists_and_scalar_conversion():
    from molsysmt.basic.get import _coerce_ids_to_string

    labels = ["000", None, "None", "", "α"]
    result = _coerce_ids_to_string(labels)
    assert result == labels
    assert result is not labels
    assert _coerce_ids_to_string(["01", None, 7, np.nan]) == ["01", None, "7", None]
    assert _coerce_ids_to_string(["id\0"]) == ["id"]
    assert type(_coerce_ids_to_string([np.str_("01")])[0]) is str
