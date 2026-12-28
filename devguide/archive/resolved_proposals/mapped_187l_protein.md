---
summary: Map the bundled 187L trajectory to a chemically explicit protein for donor queries.
issue: MolI/molsysmt#799
status: resolved
opened: 2026-12-27
closed: 2026-12-27
verification: measured
area: [interactions, form]
guard: devtools/tests/test_replay_187l_donor_trajectory.py::test_mapped_protein_from_bindingmt
normative:
blocked_by: []
supersedes: []
---

# Mapping 187L to the prepared protein

## What

[PharmacophoreMT #194](https://git.uibcdf.org/MolI/pharmacophoremt/issues/194)
needs the same receptor across three structures. At `f08bb8808`, the bundled
TPR and TRR gave neighbors 1561, 1564 and 1565 for Ala99 N. SMARTS correctly
rejected the partial TPR graph. The [BindingMT preparation](https://git.uibcdf.org/MolI/bindingmt/src/commit/9d2a37c6bd6e5738270fff9d0bbb89feedfdb847/devguide/validation/data/free_energy_tail_2026-12-14/README.md)
has indexed hydrogens and complete connectivity. Its carrier alone still
lacks the formal charges and bond assignments required by this method.

## How

On Ixtlilton use the [shared data](../../shared_development_data.md) directly.
Verify the manifest against the [pinned digest](../../../devtools/data/shared_development_data.sha256)
before opening either file.

```bash
base=/fast_data_2/MolI/molsysmt/local_data
entry=qualification/187l-799-20261227
grep -F "  $entry/SHA256SUMS" devtools/data/shared_development_data.sha256 | (cd "$base" && sha256sum -c -)
(cd "$base/$entry" && sha256sum -c SHA256SUMS)
```

```python
import json
from pathlib import Path
import molsysmt as msm

root = Path("/fast_data_2/MolI/molsysmt/local_data/qualification/187l-799-20261227")
protein = msm.h5msm.read(root / "protein.h5msm")
mapping = json.loads((root / "mapping.json").read_text())
axis = mapping["protein_to_trajectory_atom_indices"]
for row in range(3):
    sites = msm.interactions.hbonds.get_hbond_sites(
        protein, selection=[1563, 1564], structure_indices=[row],
        chemical_state="reference", method="smarts_donor_acceptor",
    )
    assert sites["donor_hydrogen_pairs"].tolist() == [[1563, 1564]]
    assert [axis[i] for i in (1563, 1564)] == [1563, 1564]
```

To rebuild, run the [recipe](../../../devtools/scripts/replay_187l_donor_trajectory.py)
from a checkout with RDKit and a copy of BindingMT's
`mmgbsa-terminal-controls-20261214` under the specified root. Choose a new
output directory. The recipe checks the original manifest pinned by the
[demo producer](../../../molsysmt/data/_make/gromacs_187l.py). It needs no
trajectory simulation or server.

```bash
export BINDINGMT_LOCAL_DATA=/fast_data_2/MolI/bindingmt/local_data
python -m devtools.scripts.replay_187l_donor_trajectory \
    --bindingmt-data "$BINDINGMT_LOCAL_DATA" --output ./187l-replay
python -m pytest --receptor=llm -q \
    devtools/tests/test_replay_187l_donor_trajectory.py tests/test_demo_catalog.py \
    tests/form/molsysmt_Structures/test_selected_structure_ids.py \
    tests/interactions/hbonds/test_get_hbond_sites.py \
    tests/physchem/test_get_peptide_chemical_template.py
```

The [tests](../../../devtools/tests/test_replay_187l_donor_trajectory.py)
ran with the original input on Linux and Python 3.14.10. All 127 selected
tests passed. After H5MSM readback, coordinates, time and cell agreed
exactly with the mapped TRR at steps 0, 10 and 20 (0, 0.01 and 0.02 ps).
State 0 gave the indicated donor and no acceptor in the two-atom selection
at each step. The TPR guard still failed closed. The bundled TRR omits
velocities. A warning about reference-only velocities is expected when
reading the raw pair together.

## Why

1. Compose the receptor output to carrier and carrier to complex maps.
   Solvation keeps the complex first in AMBER order. Check the identity
   export against the manifest digest for all 38,280 positions, then
   compare group indices, IDs, names, atom names and elements. Reject
   missing, duplicated, ambiguous or reordered inputs. This correspondence
   is specific to the pinned files.
2. Retain all 2,657 protein bonds. Declare the same charged termini and
   doubly protonated His31 as the 164-group control. The peptide template
   supplies the 1,306 heavy atoms' assignments by sequence position, atom
   name and element. Require the exact heavy graph and per-parent H counts.
   Keep 1,331 indexed neutral H with single bonds, with no extra implicit
   or stored H. The resulting formal charge is +9 elementary charges.
3. Attach the mapped TRR structures to the independent protein. The
   reference state and the trajectory have distinct sources.
   `mapping.json` records both axes, template provenance, input and output
   digests, state, method and the observed donor pairs. Keep it alongside
   the H5MSM. The donor call has no separate Recorda boundary. An active
   Recorda session can capture participating conversion and assignment
   calls during a replay.

This control qualifies one protonation model and a site assignment.
The ligand, solvent and ions are outside the protein projection. Pending
reception concerns using this same protein in PharmacophoreMT.

## Resolution

Accepted for the pinned 187L inputs in
[cf41abf8e](https://git.uibcdf.org/MolI/molsysmt/commit/cf41abf8ebc88d30859e352e81f9dbe2341a4d41).
The test replays the original maps and checks the reopened atom inventory,
coordinates, box, times and assignments against the sources. Supply
`BINDINGMT_LOCAL_DATA` as above to exercise the shared-data check.

[PharmacophoreMT confirmed](https://git.uibcdf.org/MolI/molsysmt/issues/799#issuecomment-19201)
both maps, all 2,637 positions and five backbone N–H assignments at each
of the three steps. The raw TPR remains insufficient for this chemical
query. Accessibility and motion require separate observations.
