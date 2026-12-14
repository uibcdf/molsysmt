"""Keep observations on their measured atoms through native reconstruction."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import (
    ArgumentError,
    StructuralAttributeDropWarning,
    StructuralInconsistencyError,
)

POLICY = {"occupancy": "preserve", "b_factor": "preserve"}


@pytest.fixture
def peptide():
    item = msm.build.build_peptide("AlaGlySer")
    item.molecular_mechanics = None
    msm.set(item, element="bond", bond_type=["covalent"] * 27)
    item = msm.extract(item, structure_indices=[0, 0])
    values = np.arange(2 * item.get_n_atoms(), dtype=float).reshape(2, -1)
    values[1, 3] = np.nan
    item.structures.occupancy = values / 100
    item.structures.b_factor = puw.quantity(values, "angstrom**2")
    return item


def _observations(item):
    return {
        "occupancy": item.structures.occupancy,
        "b_factor": puw.get_value(item.structures.b_factor, to_unit="nm**2"),
    }


@pytest.mark.parametrize(
    "options",
    [{"selection": "group_index == 2"}, {}, {"N_terminal": "ACE", "C_terminal": "NME"}],
)
def test_retained_values_follow_final_atom_map_across_stages(
    peptide, options, tmp_path
):
    before = {key: v.copy() for key, v in _observations(peptide).items()}
    original = puw.get_value(peptide.structures.coordinates).copy()
    result = msm.build.add_missing_terminal_cappings(
        peptide, attribute_policy=POLICY, return_report=True, **options
    )
    out, report = result["molecular_system"], result["report"]
    kept = report["source_to_output_atom_indices"]
    new = report["generated_atom_indices"]
    assert len(new) > 0
    assert not report["dropped_attributes"]
    assert report["parameters"]["attribute_policy"] == POLICY
    if "selection" in options:
        assert out.topology.atoms.atom_name.iloc[new].tolist() == ["OXT"]
    else:
        assert (kept != np.arange(len(kept))).any()
    path = msm.convert(out, to_form=str(tmp_path / "capped.h5msm"))
    for item in (out, msm.convert(path)):
        stored = item.chemical_states.get_preparation_history()[-1]["report"]
        assert stored["structural_attributes"] == report["structural_attributes"]
        np.testing.assert_array_equal(
            puw.get_value(item.structures.coordinates)[:, kept], original
        )
        for name, values in _observations(item).items():
            np.testing.assert_array_equal(values[:, kept], before[name])
            assert np.isnan(values[:, new]).all()
            assert stored["structural_attributes"][name] == dict(
                status="partial", n_missing_entries=1 + 2 * len(new)
            )
        bonds = item.chemical_states.get_bonds()
        assert bonds.bond_type.tolist() == ["covalent"] * len(bonds)
    for name, values in _observations(peptide).items():
        np.testing.assert_array_equal(values, before[name])


def test_policy_does_not_create_missing_fields_or_enable_other_attributes(peptide):
    add = msm.build.add_missing_terminal_cappings
    with pytest.raises(StructuralInconsistencyError):
        add(peptide, attribute_policy="strict")
    with pytest.warns(StructuralAttributeDropWarning):
        default = add(peptide)
    assert default.structures.b_factor is default.structures.occupancy is None
    with pytest.warns(StructuralAttributeDropWarning):
        only = add(peptide, attribute_policy={"occupancy": "preserve"})
    assert only.structures.occupancy is not None and only.structures.b_factor is None
    peptide.structures.b_factor = None
    result = add(peptide, attribute_policy=POLICY, return_report=True)
    assert result["molecular_system"].structures.b_factor is None
    assert result["report"]["structural_attributes"]["b_factor"]["status"] == "absent"
    for policy in ({"coordinates": "preserve"}, {"b_factor": "guess"}):
        with pytest.raises(ArgumentError):
            add(peptide, attribute_policy=policy)


@pytest.mark.parametrize(
    "name, operation",
    [("CB", "add_missing_heavy_atoms"), ("H", "add_missing_hydrogens")],
)
def test_native_repair_remaps_a_site_inside_the_first_group(peptide, name, operation):
    source = msm.remove(peptide, selection=f'group_index==0 and atom_name=="{name}"')
    out = getattr(msm.build, operation)(
        source, engine="MolSysMT", attribute_policy=POLICY
    )
    new = msm.select(out, selection=f'group_index==0 and atom_name=="{name}"')
    assert len(new) == 1 and new[0] < source.get_n_atoms()
    kept = np.delete(np.arange(out.get_n_atoms()), new)
    for field, values in _observations(out).items():
        np.testing.assert_array_equal(values[:, kept], _observations(source)[field])
        assert np.isnan(values[:, new]).all()


def test_recorda_reports_the_effective_measurement_coverage(
    peptide, tmp_path, monkeypatch
):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "journal"))
    result, view = msm.build.add_missing_terminal_cappings(
        peptide, attribute_policy=POLICY, return_report=True, return_recorda=True
    )
    outputs = recorda.inspect_operation(
        view.journal_path, view.operation_id
    ).operations[0]["outputs"]
    assert outputs["terminal_request"]["attribute_policy"] == POLICY
    assert (
        outputs["terminal_completion"]["structural_attributes"]
        == result["report"]["structural_attributes"]
    )


def test_heavy_atom_coverage_matches_the_native_map(peptide, tmp_path, monkeypatch):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "journal"))
    source = msm.remove(peptide, selection='group_index==0 and atom_name=="CB"')
    result, view = msm.build.add_missing_heavy_atoms(
        source, attribute_policy=POLICY, return_report=True, return_recorda=True
    )
    report = result["report"]
    recorded = recorda.inspect_operation(
        view.journal_path, view.operation_id
    ).operations[0]["outputs"]["heavy_atom_completion"]
    assert recorded["n_generated_atoms"] == 1
    assert recorded["n_unassessed"] == 0
    assert recorded["structural_attributes"] == report["structural_attributes"]
    assert recorded["attribute_policy"] == POLICY
