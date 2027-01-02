"""Guard the data that must agree before comparing CIF timings."""

from types import SimpleNamespace

import numpy as np
import pytest

import molsysmt as msm
from devtools.scripts import benchmark_cif_documents as benchmark
from devtools.scripts.benchmark_cif_documents import _digest, verify_round_trip
from molsysmt.native.bcif_file_handler import BinaryCifFileHandler


def test_projection_comparison_fails_closed_without_both_rust_functions(monkeypatch):
    module = SimpleNamespace(_cif_model_axis=lambda: None, _parse_bcif=lambda: None)
    monkeypatch.setattr(benchmark, "_rust", module)
    with pytest.raises(ValueError, match="lacks the Rust atom-site projection"):
        benchmark._prepare_projection_worker("native")
    module._cif_site_observations = lambda: None
    benchmark._prepare_projection_worker("native")
    assert callable(module._cif_model_axis) and callable(module._cif_site_observations)
    benchmark._prepare_projection_worker("native_python")
    assert set(vars(module)) == {"_parse_bcif"}


def test_matching_primary_coordinates_cannot_hide_alternate_or_assembly_loss():
    value = msm.convert(
        msm.systems["Barnase-Barstar"]["1brs.bcif.gz"],
        to_form="molsysmt.Structures",
    )
    original = _digest(value, "structures")
    site = next(iter(value.alternate_location[0].values()))
    first = site["atom_id"][0]
    site["atom_id"][0] = "0"
    assert _digest(value, "structures") != original
    site["atom_id"][0] = first
    assert _digest(value, "structures") == original
    assembly = next(iter(value.bioassembly.values()))
    assembly["translations"][0] = assembly["translations"][
        0
    ] + msm.pyunitwizard.quantity(np.array([0.001, 0, 0]), "nm")
    assert _digest(value, "structures") != original


def test_matching_coordinates_cannot_hide_loss_of_a_document_category(monkeypatch):
    path = msm.systems["chicken villin HP35"]["1vii.bcif.gz"]
    verify_round_trip(path)
    write = BinaryCifFileHandler.write_document

    def omit_entry(self, document):
        (block,) = document
        name, categories = block
        reduced = [c for c in categories if c[0] != "_entry"]
        assert len(reduced) == len(categories) - 1
        write(self, [(name, reduced)])

    monkeypatch.setattr(BinaryCifFileHandler, "write_document", omit_entry)
    with pytest.raises(ValueError, match="tables changed"):
        verify_round_trip(path)


def test_matching_structures_cannot_hide_inventory_or_bond_assignment_changes():
    path = msm.systems["chicken villin HP35"]["1vii.bcif.gz"]
    value = msm.convert(path, cif_block_index=0, get_missing_bonds=False)
    original = _digest(value, "inventory")
    assert original == _digest(msm.convert(path, get_missing_bonds=False), "inventory")
    atoms = value.topology.atoms
    first = atoms.loc[0, "atom_id"]
    atoms.loc[0, "atom_id"] = "another"
    assert original != _digest(value, "inventory")
    atoms.loc[0, "atom_id"] = first
    assert original == _digest(value, "inventory")
    bonds = value.chemical_states._states[0].bonds
    bonds.loc[0, "bond_order"] = 3
    assert original != _digest(value, "inventory")
