---
summary: Return ProtOr radii, assigned types and provenance from one evaluation
issue: uibcdf/molsysmt#728
status: partial
opened: 2026-11-12
closed:
verification: measured
area: [physchem]
guard: tests/physchem/get_atomic_radius/test_protor_report.py
normative:
blocked_by: []
supersedes: []
---

# Receiving ProtOr radii and typing together

**Reported by** [OpenCASTp #11](https://git.uibcdf.org/MolI/opencastp/issues/11), originally uibcdf/opencastp#13. The current provider
issue is [Forgejo #77](https://git.uibcdf.org/MolI/molsysmt/issues/77).
The November scheduling deferral was lifted for this operation on
14 December 2026. The provider implementation and local comparison are
complete. Independent consumer reception remains open.

## What

A caller previously needed two selections and two passes through typing to
obtain the radii, types and rules. Call
`msm.physchem.get_protor_vdw_radius(system, selection=selected, return_report=True)`
once. The result contains a `radii` quantity and an aligned JSON-compatible
`report`. Ordinary calls still return a quantity. See the
[radius guide](../../docs/content/user/tools/physchem/get_atomic_radius.ipynb)
and [Recorda contract](../recorda_provenance.md#atomic-radii-and-steric-evidence).

## How

The provider checks group, atom name and element. On AceAlaNme, the
methyl carbon named C in NME used to match a backbone carbonyl. Its type
is now C4H3 with radius 0.188 nm. The alanine carbonyl stays C3H0 with
radius 0.161 nm. The caffeine SDF lacks a group-name column. It now
returns explicit element fallbacks instead of raising a length error.
An unrecognized group cannot claim a protein backbone from an atom name.
Check old assignments involving terminal groups and names shared by
proteins and nonproteins before using archived radii as controls.

The [assignment tests](../../tests/physchem/get_atomic_radius/test_protor_report.py)
check the single evaluation, nondefault units, repeated and empty axes,
MDTraj selectors, group aliases, fallback sources and the reopened journal.
The [thirteen-site control](../../tests/scientific_truth/physchem/test_reference_properties.py)
compares the typed values with [Tsai et al., Table 2](https://doi.org/10.1006/jmbi.1999.2829).
The atom type is a template or inference outcome. This operation does
not determine protonation or choose a hydrogen-bond distance model.

## Why

An atom's element alone cannot distinguish the two carbon sites.
[Overlap screens](../../tests/structure/test_get_steric_overlaps.py) now
accept `radius_definition="protor"` on heavy atoms. They keep the full
lookup even when witness output is disabled. Explicit H, D or T requested
for scoring must be removed from these axes. Unrecognized elements and
placeholders remain unassessed. Supported approximations have distinct
source labels. [Rotamer scoring](../../tests/build/test_sample_side_chain_rotamers.py)
shares one assignment across the baseline and all trial copies. Both
operations default to the existing elemental definition.

## Local preparation comparison

On Linux and Python 3.14.10, OpenCASTp `848f37c141e01b41550063fe541a057923e21da2`
prepared the bundled `181l.h5msm` with SHA-256
`20f84618ad0a08532eda48de1dec796984dcb552f1466004ef6b6193e3d3e4aa`.
The two-call implementation and an in-memory copy using the combined
lookup preserved all 1,289 heavy atom indices, IDs, radii, coordinates
and complete preparation provenance for both profiles.

| OpenCASTp profile | SHA-256 of the prepared radii in Å |
| --- | --- |
| `protor` | `7ff1cd60a90e7e485c57ba37b4d31e25d99a60e44588ce3333d38d37bdb18b3e` |
| `castp3_protor` | `fc0bb06ca6e4b28ac54b8562e180ffbf66dbd9e54df943a70ed667653ff5bb8f` |

Three alternating calls per implementation gave 108.135 ms and 98.290 ms
median wall time for the default profile. Separate Python allocation
measurements gave 547,200 and 548,575 bytes retained with the result alive,
and 2,192,335 and 2,177,521 peak bytes, respectively. These measurements
cover one small input. They exclude native allocations outside tracemalloc
and establish no general performance guarantee.

To reproduce, use an isolated copy of `prepare_molecular_system` in the
same OpenCASTp module named `combined_prepare`. Replace only the two
lookup calls before the profile adjustments with the following block.

```python
combined = msm.physchem.get_protor_vdw_radius(system, selection=selected, return_report=True)
radii = _angstrom_values(combined["radii"], "radii").copy()
types = np.asarray(combined["report"]["protor_types"], dtype=object)
typing = np.asarray(combined["report"]["typing_provenance"], dtype=object)
```

In that isolated environment, run the full preparation comparison.

```bash
OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 NUMBA_NUM_THREADS=1 python - <<'PY'
import gc, statistics, time, tracemalloc
from pathlib import Path
import numpy as np
import molsysmt as msm
from opencastp.molecular import prepare_molecular_system as old, combined_prepare as new
path = Path(msm.systems["T4 lysozyme L99A"]["181l.h5msm"])
for profile in ("protor", "castp3_protor"):
    a, b = (f(path, radius_profile=profile) for f in (old, new))
    assert a.atom_ids == b.atom_ids and a.provenance == b.provenance
    np.testing.assert_array_equal(a.atom_indices, b.atom_indices)
    for field in ("coordinates", "radii"):
        x, y = (msm.pyunitwizard.get_value(getattr(v, field), to_unit="angstrom") for v in (a, b))
        np.testing.assert_array_equal(x, y)
    print(profile, len(a.atom_indices), a.provenance["atomic_radii_sha256"])
times = {old: [], new: []}
for f in (old, new, new, old, old, new):
    gc.collect()
    start = time.perf_counter()
    result = f(path)
    times[f].append((time.perf_counter() - start) * 1000)
    del result
for f in (old, new):
    gc.collect()
    tracemalloc.start()
    result = f(path)
    retained, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    print(f.__name__, statistics.median(times[f]), retained, peak)
    del result
PY
```

OpenCASTp owns its empirical profile adjustments, probe expansion and
acceptance decisions. This comparison changed no consumer files.
