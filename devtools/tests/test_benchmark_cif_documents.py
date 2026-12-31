"""Guard the data that must agree before comparing CIF timings."""

import numpy as np
import pytest

import molsysmt as msm
from devtools.scripts.benchmark_cif_documents import _digest, verify_round_trip
from molsysmt.native.bcif_file_handler import BinaryCifFileHandler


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
