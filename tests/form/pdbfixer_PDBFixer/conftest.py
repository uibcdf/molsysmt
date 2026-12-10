"""Real PDBFixer input for the form conversion tests."""

from io import StringIO

import pytest


@pytest.fixture
def fixer(builder_pdb_text):
    pdbfixer = pytest.importorskip("pdbfixer")
    source = pdbfixer.PDBFixer(pdbfile=StringIO(builder_pdb_text))
    assert {tuple(sorted((a.index, b.index))) for a, b in source.topology.bonds()} == {
        (0, 1),
        (1, 2),
    }
    return source
