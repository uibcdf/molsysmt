---
summary: Reconstruct ambiguous standard-residue side chains with explicit geometric evidence
issue: uibcdf/molsysmt#327
status: partial
opened: 2026-10-05
closed:
verification: measured
area: [build]
guard:
normative:
blocked_by: []
supersedes: []
---

# Standard-residue side-chain reconstruction

**Reported:** 2026-10-05, when reviewing the original acceptance scope of
uibcdf/molsysmt#298 after its template-transfer and consumer qualification.
**Status:** The bounded native rotamer profile covers complete side-chain gaps,
one-sided distal gaps with retained anchors and selected proline ring closures.
General gaps with several fixed attachments and the comparison with constrained
energy refinement remain under this proposal.

## What

Extend explicitly requested standard-residue heavy-atom reconstruction to
ambiguous side-chain gaps, with independently checked geometric evidence,
preserved observed coordinates and source correspondence. Keep unsupported
cases inspectable. This is a general `build` capability, separate from assigning
chemical templates to existing atoms in `physchem`.

## How

Inspect and extend the public `build.add_missing_heavy_atoms` contract rather
than implementing a placer inside template application or interaction detectors.
Compare local internal-coordinate construction, reference rotamers and optional
constrained energy refinement before choosing a scientific method. Reuse
`chemical_states` connectivity, `structure` geometry and `pbc` reconstruction tools;
energy operations and parameter-coverage checks belong to their owning provider.
Do not create another chemical store or infer a protonation state during repair.

Require the selected chemical state, observed fixed atoms, missing inventory and
explicit reconstruction method. Report generated atom indices, retained source
maps, coordinate evidence, method/parameters/units, reference identity and original
producer versions. Ambiguity, absent reference/parameter coverage, incompatible
chemistry or failed geometry must leave the source unchanged and remain explicit.
Process multiple structures in bounded blocks. Any affected named interaction
analyses follow the existing coordinate/atom-edit invalidation policy.

## Why

The observed 1QKU label-chain A receptor lacks SER301 OG and LYS302/LYS303
CG/CD/CE/NZ. The existing bounded native repair supports the serine case but
leaves both four-atom lysine gaps unassessed. An explicitly declared closed
fragment can support current consumer qualification; complete receptor preparation
needs a trustworthy reconstruction route for these gaps.

Consumers include uibcdf/pharmacophoremt#22 and uibcdf/dockingmt#33. Successful
template assignment to existing atoms does not supply missing coordinates.

## What is measured and what is assumed

**Historical measured evidence:** the
[resolved preflight defect](../archive/resolved_bugs/native_standard_residue_repair_must_reject_ambiguous_side_chain_placement.md)
records that the old rigid placer added nine atoms to the 1,990-atom receptor,
including a modeled LYS303 CB-CG bond of 0.1199 nm. Its reference side-chain C-C
bonds are approximately 0.15 nm. The corrected public route adds only SER301 OG,
preserves observed coordinates/IDs, and reports the two lysine gaps. That record
contains the environment and commands; these measurements were not repeated when
opening this proposal.

The current boundary is executable through:

```bash
python -m pytest --receptor=llm \
    tests/build/add_missing_heavy_atoms/test_standard_residue_preflight.py
```

**Historical source inspection:** the default preflight leaves the lysine
gaps unassessed. The earlier consumer fixture used the closed fragment 304–550.

**Contract-tested on 2026-11-29:** the opt-in
`add_missing_heavy_atoms(side_chain_method="rotamer")` route places all missing
side-chain heavy atoms for the two 1QKU lysines and retains the 1,990 input
coordinates. The Cβ–Cγ, Cγ–Cδ, Cδ–Cε and Cε–Nζ bonds are measured separately
from the placement report. A blocker rejects higher-frequency tryptophan
rotamer centers under Cartesian and periodic geometry. A second structure
with a blocked Cβ leaves the inventory unchanged in both structures. The
H5MSM round trip retains the recorded source map and references under pm/fs.
[Contract tests](../../tests/build/add_missing_heavy_atoms/test_side_chain_rotamers.py).

The one-sided branch extension reconstructs Cε and Nζ in synthetic AlaLysAla.
The retained Cβ–Cγ–Cδ frame preserves both observed χ angles and all input
coordinates. The two new bonds fall between 0.135 and 0.165 nm. The observed
torsions exclude the most frequent lysine rotamer. A separate AlaProAla control
recovers Cγ alone or Cγ and Cδ together. It tests both Top8000 ring conformations
and refuses an input whose retained ring anchors cannot be bridged. The native
VAL-to-PRO control verifies closure and the preceding peptide plane in a capped
peptide. [Side-chain checks](../../tests/build/add_missing_heavy_atoms/test_side_chain_rotamers.py) ·
[Mutation checks](../../tests/build/mutate/test_mutate_engine_MolSysMT.py).

## What was refuted

- A completed inventory or equality with PDBFixer's atom count does not validate
  modeled coordinates. Do not re-enable the rejected rigid placement to satisfy
  a count or consumer recognition test.
- A rigid fit of observed atoms does not determine missing side-chain torsions.
- Neither a favorable interaction count nor default force-field availability
  establishes chemical or geometric correctness.

## Scope and exclusions

Standard-residue missing heavy side chains under explicit fixed chemistry. No
automatic repair in conversion, matching, recognition or template assignment;
no pH selection, arbitrary ligand generation, biological certification or
global-minimum claim. Modified-residue energy-based placement remains
uibcdf/molsysmt#249. Hydrogen environmental refinement remains
uibcdf/molsysmt#323; a native general ligand H engine remains uibcdf/molsysmt#308.
Those independent themes need not be implemented to close this one.

## Acceptance criteria

- A documented, form-agnostic public boundary with argument digestion, units,
  explicit optional dependencies and independently usable provider tools.
- Preserve observed atom identity, membership, physical coordinates and selected
  chemical assignments across structures and nondefault units; retain generated
  versus observed evidence and source maps through supported native persistence.
- Validate generated bonds, local stereochemistry, clashes and method-specific
  constraints against independent references. Do not validate an output solely
  against itself. Qualify the real lysine gaps and analytical positive/negative
  controls, including unsupported cases with transactional failure.
- Retain the current conservative guard for cases outside new validated coverage.
  Optional energy refinement must check parameter coverage and fixed-atom
  constraints before execution; it must not silently move observed atoms.
- Update public docstrings, User Guide and relevant course lessons. Record actual
  consumer outcomes separately from geometric validation and performance.

## Dependencies and risks

Related provider issues: uibcdf/molsysmt#298, uibcdf/molsysmt#322,
uibcdf/molsysmt#249 and uibcdf/molsysmt#323. The bounded profile uses the bundled
peptide geometry, the shared Rust contact search and the licensed Top8000
rotamer centers. Several conformations can satisfy the local constraints.
Treat the chosen geometry as a model and retain its frequency and contact evidence.

## Provenance

Source inspection on 2026-10-05 at MolSysMT
`93f8f28b6b0cf23673d845ccd5a679013d4fbcd4`. Historical measurements belong to
the linked #322 record, dated 2026-10-04. The opening assessment recorded no new
execution, benchmark, consumer adoption or scientific validation.

## Bounded 2PK4 handoff on 2026-11-25

The TopoMT `pocketeer:0` control now has a mapped protein derivative on source
structure 1, reference chemical state 0. PDBFixer 1.12.0 with OpenMM 8.6.1 modeled
eight missing heavy atoms in groups 19 (THR) and 33 (ARG) with observed atoms
fixed. Native supplied-coordinate attachment retained 630 observed protein
atoms, including all 84 fixed members. The H5MSM, maps and geometry checks are
in the [verified handoff archive](https://git.uibcdf.org/attachments/ae045880-a376-4e89-969d-2ae78ac4889a).

The archive includes a separately prepared receptor with declared chemistry for
the writer check. Both `nm/ps` and `pm/fs` readbacks preserved observed positions
exactly in H5MSM and all 84 direct correspondences and containment through the
actual PDBQT. BindingMT's initial staged admission refused the multi-stage
lineage that starts on the 745-atom original axis.
[MolSysMT #48 result](https://git.uibcdf.org/MolI/molsysmt/issues/48#issuecomment-11500)
· [BindingMT #43 handoff](https://git.uibcdf.org/MolI/bindingmt/issues/43#issuecomment-11497).

BindingMT subsequently accepted the finite T1 case at source `658e47b`. Its
public `DockingProblem` intake admits the prepared receptor and original
correspondence as separate inputs. Pre-engine validation of the exact PDBQT
retained all 84 direct member correspondences in both `nm/ps` and `pm/fs`
and rejected a map with two members swapped under both policies. The receipt
records four package checks and 36 focused regressions. It reaches the engine
boundary with a test double. The generic reconstruction proposal and the K/N
export cases retain their own scope.
[BindingMT T1 acceptance](https://git.uibcdf.org/MolI/bindingmt/issues/43#issuecomment-11555).
