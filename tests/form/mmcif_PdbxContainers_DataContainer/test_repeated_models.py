"""Compare the shared-inventory path to independent per-model extraction."""

import numpy as np
import pytest

import molsysmt as msm
from devtools.scripts.benchmark_cif_documents import _digest
from molsysmt.form.mmcif_PdbxContainers_DataContainer import _repeated_models
from molsysmt.native import MolSys

from .test_primary_occupancy import _as_file, _container


def test_regular_ensemble_uses_a_single_inventory_projection(monkeypatch):
    path = msm.systems["Trp-Cage"]["1l2y.bcif.gz"]
    calls = []
    old = MolSys.extract

    def observed(item, *args, **kwargs):
        if len(item.topology.atoms) == 38 * 304:
            calls.append(kwargs["atom_indices"])
        return old(item, *args, **kwargs)

    monkeypatch.setattr(MolSys, "extract", observed)
    result = msm.convert(path, get_missing_bonds=False, cif_block_index=0)
    assert calls == [list(range(304))]
    assert result.structures.coordinates.shape == (38, 304, 3)
    assert list(result.structures.structure_id) == [str(i) for i in range(1, 39)]
    assert len(result.chemical_states.get_bonds()) == 289
    monkeypatch.setattr(_repeated_models, "repeated_models", lambda *_: None)
    reference = msm.convert(path, get_missing_bonds=False)
    assert len(calls) == 39
    assert _digest(result, "inventory") == _digest(reference, "inventory")


@pytest.mark.parametrize("suffix", ["cif", "cif.gz", "bcif", "bcif.gz"])
def test_observations_and_chemistry_precede_output_selection(
    suffix, tmp_path, monkeypatch
):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    source = _container([[0, 1], [1, 0], [0.5, 0.7]])
    sites = source.getObj("atom_site")
    for i, value in enumerate(["0", "?", "2", "3", "4", "5"]):
        sites.setValue(value, "B_iso_or_equiv", i)
        sites.setValue("0" if i % 2 else "?", "pdbx_formal_charge", i)
        sites.setValue(f"{i // 2 + 1:03d}", "pdbx_PDB_model_num", i)
    path = _as_file(source, tmp_path, suffix)
    result, view = msm.convert(
        path,
        get_missing_bonds=False,
        cif_block_index=0,
        structure_indices=[2, 0, 2],
        return_recorda=True,
    )
    reopened = recorda.inspect_operation(view.journal_path, view.operation_id)
    (leg,) = reopened.operations[0]["outputs"]["conversion_path"]
    assert leg["cif_reader"]["cif_model_chemistry"][
        "structure_chemical_state_indices"
    ] == [0, 0, 0]
    assert list(result.structures.structure_id) == ["003", "001", "003"]
    np.testing.assert_allclose(
        result.structures.occupancy, [[0.5, 0.7], [0, 1], [0.5, 0.7]]
    )
    np.testing.assert_allclose(
        msm.pyunitwizard.get_value(result.structures.b_factor, to_unit="angstrom**2"),
        [[4, 5], [0, np.nan], [4, 5]],
    )
    monkeypatch.setattr(_repeated_models, "repeated_models", lambda *_: None)
    reference = msm.convert(path, get_missing_bonds=False, structure_indices=[2, 0, 2])
    assert _digest(result, "inventory") == _digest(reference, "inventory")


@pytest.mark.parametrize(
    "change", ["bond_order", "cross_model", "atom_type", "isotope", "charge"]
)
def test_assignment_and_graph_differences_cannot_reuse_the_first_inventory(change):
    from .test_declared_covalent_links import source_with_link

    item = msm.convert(source_with_link(models=1), get_missing_bonds=False)
    system = msm.merge([item, item], keep_ids=False)
    top = system.topology
    top.atoms["chain_index"] = 0
    top.groups["molecule_index"] = 0
    top.groups["group_id"] = "1"
    state = system.chemical_states._resolve_chemical_state()
    assert _repeated_models._repeated_inventory(system, 2)
    if change == "bond_order":
        state.bonds.loc[1, "bond_order"] = 3
    elif change == "cross_model":
        state.bonds.loc[1, "atom1_index"] = 0
    elif change == "charge":
        state.atom_attributes["formal_charge"] = [None, 0, 0, 0]
    else:
        top.atoms.loc[2, change] = "Br" if change == "atom_type" else 13
    assert not _repeated_models._repeated_inventory(system, 2)
