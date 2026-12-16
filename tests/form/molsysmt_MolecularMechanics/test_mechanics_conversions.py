"""Parameter projections must preserve their atom positions and copy policy."""

import numpy as np
import pandas as pd
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import StructuralInconsistencyError
from molsysmt.native import MolecularMechanics, MolSys

NATIVE = "molsysmt.MolecularMechanics"
DICT = NATIVE + "Dict"


@pytest.mark.parametrize("target", [NATIVE, DICT])
@pytest.mark.parametrize("source_kind", ["native", "list", "series", "tuple", "array"])
def test_standalone_mechanics_values_follow_positions(source_kind, target):
    charges = [0.11, -0.11, 0.0]
    vectors = {
        "list": charges,
        "tuple": tuple(charges),
        "series": pd.Series(charges, index=[2, 0, 1]),
        "array": np.array(charges),
    }
    source = dict(
        partial_charge=vectors.get(source_kind, charges),
        atom_ff_type=["CA", "NB", "O"],
        formal_charge=(1, 0, -1),
        forcefield=["amber14-all.xml"],
    )
    if source_kind == "native":
        source = MolecularMechanics(**source)
    indices = [2, 0, 2]
    expected = [0.0, 0.11, 0.0]
    np.testing.assert_equal(
        list(msm.get(source, element="atom", selection=indices, partial_charge=True)),
        expected,
    )
    result = msm.convert(source, to_form=target, selection=indices)
    assert msm.get_form(result) == target
    np.testing.assert_equal(
        list(msm.get(result, element="atom", partial_charge=True)), expected
    )
    np.testing.assert_equal(
        list(msm.get(result, element="atom", atom_ff_type=True)), ["O", "CA", "O"]
    )
    np.testing.assert_equal(
        list(msm.get(result, element="atom", formal_charge=True)), [-1, 1, -1]
    )
    (result.forcefield if target == NATIVE else result["forcefield"]).append("other")
    assert msm.get(source, forcefield=True) == ["amber14-all.xml"]


@pytest.mark.parametrize("target", [NATIVE, DICT])
def test_parent_projection_matches_inventory_and_checks_full_atom_count(target):
    source = MolSys(n_atoms=3)
    source.molecular_mechanics.set_parameters(partial_charge=[0.3, -0.3, 0.0])
    selected = msm.convert(source, selection=[2, 0], to_form=target)
    np.testing.assert_equal(list(msm.get(selected, partial_charge=True)), [0.3, 0.0])
    with pytest.raises(msm.ArgumentError):
        msm.convert(source, selection=[0, 0], to_form=target)
    source.molecular_mechanics = MolecularMechanics(partial_charge=[0.0, 0.1])
    with pytest.raises(StructuralInconsistencyError):
        msm.convert(source, selection=[1], to_form=target)


@pytest.mark.parametrize("target", [NATIVE, DICT])
def test_bad_dictionary_axis_is_never_hidden_by_selection(target):
    source = dict(partial_charge=[0, 1, 2], atom_ff_type=["C", "H"])
    with pytest.raises(StructuralInconsistencyError):
        msm.convert(source, to_form=target, selection=[0])
    with pytest.raises(msm.ArgumentError):
        msm.convert(dict(partial_charge=[1.0]), to_form=target, selection=[1])


def test_missing_vectors_preserve_the_axis_and_units_are_explicit():
    source = dict(partial_charge=[None, None], cutoff_distance="8 angstroms")
    restored = msm.convert(msm.convert(source, to_form=NATIVE), to_form=DICT)
    assert pd.isna(restored["partial_charge"]).tolist() == [True, True]
    assert msm.get(restored, n_atoms=True) == 2
    assert msm.pyunitwizard.get_value(
        restored["cutoff_distance"], to_unit="nm"
    ) == pytest.approx(0.8)
    vector = msm.pyunitwizard.quantity(np.array([0.5, -0.5]), "elementary_charge")
    got = msm.convert(dict(partial_charge=vector), to_form=NATIVE, selection=[1, 0])
    assert got.partial_charge.tolist() == [-0.5, 0.5]


def test_assignment_projection_requires_chemical_context_and_records_omissions(
    tmp_path, monkeypatch
):
    pytest.importorskip("recorda")
    from tests.native.test_prepared_system_checkpoint import _prepared

    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    parent = _prepared("complete")
    source = parent.molecular_mechanics
    with pytest.raises(StructuralInconsistencyError, match="parent MolSys"):
        msm.convert(source, to_form=NATIVE, selection=[1])
    selected = msm.convert(parent, to_form=NATIVE, selection=[1])
    for field in ["partial_charge_assignment", "atom_type_assignment"]:
        report = getattr(selected, field)
        assert report["status"] == "projected"
        np.testing.assert_array_equal(
            report["atom_source_indices"],
            getattr(source, field)["atom_source_indices"][[1]],
        )
    values, operation = msm.convert(selected, to_form=DICT, return_recorda=True)
    assert "partial_charge_assignment" not in values
    _, losses = msm.convert(selected, to_form=DICT, return_report=True)
    assert {i.attribute for i in losses.issues} >= {
        "partial_charge_assignment",
        "atom_type_assignment",
    }
    with pytest.raises(msm.NotCompatibleConversionError):
        msm.convert(selected, to_form=DICT, strict=True)
    leg = operation.operations[0]["outputs"]["conversion_path"][-1]
    assert leg["mechanics_projection"]["omitted_reports"] == [
        "partial_charge_assignment",
        "atom_type_assignment",
    ]
