"""Keep the seven mapped AMBER operations identical across both imports."""

import inspect
from importlib import import_module

import pytest

import molsysmt as msm

# The positional boundary and defaults at a32e26879.
SIGNATURES = {
    "import_amber_model": "(molecular_system, filename, atom_map, *, structure_indices='all', skip_digestion=False, return_recorda=False)",
    "compare_amber_parameter_inheritance": "(reference_model, partner_model, *, skip_digestion=False, return_recorda=False)",
    "derive_amber_partner_models": "(molecular_system, reference_model, selection, selection_2, *, output_directory, syntax='MolSysMT', skip_digestion=False, return_recorda=False)",
    "get_amber_polar_model": "(reference_model, *, skip_digestion=False, return_recorda=False)",
    "export_amber_coordinates": "(molecular_system, prepared_model, output_filename, *, structure_index=0, skip_digestion=False, return_recorda=False)",
    "build_solvated_amber_model": "(molecular_system, prepared_model, *, random_seed, structure_index=0, clearance='1.2 nm', n_anions='neutralize', cutoff_distance='1 nm', skip_digestion=False, return_recorda=False)",
    "verify_solvated_amber_model": "(molecular_system, prepared_model, solvated_model, *, skip_digestion=False, return_recorda=False)",
}


@pytest.mark.parametrize("name", SIGNATURES)
def test_one_implementation_preserves_imports_and_signatures(name):
    bridge = msm.third_party.openmm.amber
    operation = getattr(bridge, name)
    assert inspect.unwrap(operation).__module__ == f"{bridge.__name__}.{name}"
    assert operation is getattr(msm.molecular_mechanics, name)
    module = import_module(f"molsysmt.molecular_mechanics.{name}")
    assert operation is getattr(module, name)
    assert str(inspect.signature(operation)) == SIGNATURES[name]
    with pytest.raises(msm.ArgumentError, match="return_recorda"):
        operation(return_recorda=1)


@pytest.mark.parametrize("path", ["molecular_mechanics", "third_party.openmm.amber"])
def test_rejected_input_keeps_a_single_failed_operation(path, tmp_path, monkeypatch):
    recorda = pytest.importorskip("recorda")
    pytest.importorskip("openmm")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    module = import_module(f"molsysmt.{path}")
    with pytest.raises(
        msm.ArgumentError, match="Supply the result of import_amber_model"
    ):
        module.get_amber_polar_model({}, return_recorda=True)
    (journal,) = tmp_path.glob("*.jsonl")
    (operation,) = recorda.inspect(journal).operations
    assert operation["name"] == "molsysmt.molecular_mechanics.get_amber_polar_model"
    assert operation["status"] == "failed"
