---
summary: Preserve PDB models when CRYST1 has six blank cell fields.
issue: MolI/molsysmt#818
status: resolved
opened: 2026-12-29
closed: 2026-12-29
severity: medium
verification: reproduced
area: [form, convert, native]
guard: tests/form/file_pdb/test_blank_cryst1.py::test_missing_cell_preserves_models_and_deposited_fields
normative: devguide/forms_and_conversions.md
blocked_by: []
supersedes: []
---

# Reading an ensemble with a missing unit cell

## What

[ProteinMT #1](https://git.uibcdf.org/MolI/proteinmt/issues/1) encountered
a conversion failure on the unmodified [1I6C file](https://files.rcsb.org/download/1I6C.pdb.gz).
The PDB declaration gives Z as 1 but leaves the six cell fields blank.
An identity SCALE also appears in the header.

## How

Download the compressed file into a disposable directory. In the
environment with OpenMM and Recorda run the following check there.

```python
import gzip
from hashlib import sha256
from pathlib import Path

import numpy as np
import recorda
import molsysmt as msm

gz = Path("1I6C.pdb.gz")
assert sha256(gz.read_bytes()).hexdigest() == "648c131d2ae3a4bae8e01e504f9b0e9730da72cf435946bca1b8ffc3a081f106"
pdb = gz.with_suffix("")
pdb.write_bytes(gzip.decompress(gz.read_bytes()))
xyz = np.array([
    [float(line[i:i + 8]) for i in (30, 38, 46)]
    for line in pdb.read_text().splitlines() if line.startswith(("ATOM  ", "HETATM"))
]).reshape(10, 612, 3)
for source in (pdb, gz):
    molsys, view = msm.convert(str(source), get_missing_bonds=True, return_recorda=True)
    assert msm.get(molsys, structure_id=True) == [str(i) for i in range(1, 11)]
    assert msm.get(molsys, n_bonds=True) == 622
    assert molsys.structures.box is None
    observed = msm.pyunitwizard.get_value(molsys.structures.coordinates, to_unit="angstrom")
    np.testing.assert_allclose(observed, xyz, rtol=0, atol=1e-12)
    saved = recorda.inspect_operation(view.journal_path, view.operation_id)
    assert saved.operations[0]["outputs"]["conversion_path"][0]["pdb_cell"]["status"] == "blank"
```

## Why

The legacy entry parser called `float` on an empty field. The normalized
parser also classified an absent tuple as malformed. Fixing just the
two parsers left the optional OpenMM reader failing on the same record
during connectivity inference. An apparent conversion success could
then retain only the explicitly declared bonds.

## Resolution on 29 December 2026

[0c5964d6f](https://git.uibcdf.org/MolI/molsysmt/commit/0c5964d6f6fdb2bba0cdcca8e0ea957306198462)
shares the [field rules](../../forms_and_conversions.md#pdb-cell-fields)
and filters only the blank record from OpenMM's private input. The
numeric cell, damaged cell and identity SCALE cases have independent
[offline controls](../../../tests/form/file_pdb/test_blank_cryst1.py).

Both paths on Linux with Python 3.14.10 preserved the 6,120 atom
positions with maximum absolute difference 7.11 × 10⁻¹⁵ Å. Atom names
and the 622 bonded pairs matched the reference with just the blank
CRYST1 line omitted. This bond count includes inference. Direct OpenMM
PDBFile and PDBFixer imports also left periodic vectors unset. The
focused reader run passed 1,140 checks with eight pandas warnings.
