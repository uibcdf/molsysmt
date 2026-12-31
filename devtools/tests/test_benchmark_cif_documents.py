"""Guard the data that must agree before comparing CIF timings."""

import numpy as np

import molsysmt as msm
from devtools.scripts.benchmark_cif_documents import _digest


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
