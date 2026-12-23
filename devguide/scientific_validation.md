# Scientific Validation Contract

This normative document defines the evidence required before MolSysMT describes
a stable scientific operation as scientifically validated. The executable suite
lives under `tests/scientific_truth/`.

The machine-readable evidence contract lives under
`tests/scientific_truth/evidence/`. Its domain files must classify every Stable
scientific API exactly once as `validated`, `partial`, or `gap`. An additional explicit
`claimed_api_symbols` list selects public Stable or Experimental operations for
evidence review. Each selected symbol also needs a classification; the union is
stored once, even when an operation belongs to both scopes. `Claimed` describes
the review scope, not approved manuscript wording or a change in API stability.
The initial review covers peptide construction, SASA, RMSF and secondary
structure, following #190. Other experimental symbols in the declared
`experimental_api_scopes` appear separately as unreviewed: they are neither
silently certified nor automatically classified as scientific gaps.

The generated
status view is [`scientific_evidence_matrix.md`](scientific_evidence_matrix.md).
A `gap` records absent governed independent evidence; it does not imply that an
operation lacks ordinary tests or that its implementation is incorrect.

## Structural classification and execution evidence

Scientific validation has two separate gates, and neither substitutes for the
other:

1. `python devtools/scripts/validate_scientific_evidence.py` validates the Stable
   and Claimed API inventories, evidence classes, oracle provenance, tolerances, pytest node
   addresses, and generated matrix. It is intentionally fast and does **not**
   execute pytest. Its success message therefore says *registry structure valid*,
   not that the scientific results passed.
2. `python devtools/scripts/execute_scientific_evidence.py --receptor=llm`
   validates the registry and then executes exactly its unique cited nodes. A
   certificate passes only when every node collects and every collected case
   passes with zero failures, errors, or skips. `--certificate PATH` writes the
   exact commit, Python version, platform, counts and node inventory as JSON,
   with Git source snapshots immediately before and after execution. Release
   workflows add `--require-clean`: both snapshots must name the same known
   commit, have no tracked modifications and have no nonignored untracked source
   inputs. A hook that deletes itself, source restored during the test, or a
   changed commit cannot hide a dirty starting snapshot.

   Untracked paths are treated as source/configuration/reference inputs by
   default, without guessing from their extension. Four exact workflow-output
   paths are reserved and listed separately: root
   `scientific-evidence-certificate.json`, `junit.xml`, `coverage.xml`, and
   `.pytest-receptor/events.jsonl`. They must not be used as scientific inputs;
   a matching basename inside `tests/` or another directory is not exempt.
   Git-ignored build/cache artifacts remain excluded. Put other outputs outside
   the checkout or in its established ignored artifact directory; changing an
   output's name must not conceal scientific input.

   Certificates retain `source_before`, `source_after` and
   `source_correspondence`; legacy `commit` and `tracked_source_dirty` report the
   final snapshot. Ordinary developer execution can pass while source
   correspondence is false, but then `release_eligible` is false. This bounded
   repository-source check is not runtime authentication: ignored native bytes,
   external dependencies, installed artifacts and the controlled environment
   retain their independent release gates.

The `validated` classification means that an independent, assertion-bearing
oracle is registered for the declared claim. It becomes current release evidence
only when the execution certificate passes on the exact candidate and controlled
environment. A full-suite result is useful but cannot replace this certificate,
because an ordinary pytest run may finish successfully while optional tests skip.

Every registered node must contain an explicit outcome-bearing operation, and
empty or assertion-free nodes are rejected structurally. This is only an
anti-emptiness guard: an assertion's scientific adequacy still depends on review
of its independent oracle, convention, units, tolerance, and expected value.
Unconditional skips are forbidden. Environment-dependent oracle availability is
handled by installing the controlled scientific dependencies; the execution gate
then rejects any remaining skip.

## Evidence hierarchy

Scientific validation requires at least one expected result that is independent
of the implementation under test:

1. a closed-form analytic construction;
2. a versioned external reference dataset or published value;
3. an independently implemented external tool with a documented convention.

Parity between MolSysMT forms, engines, CPU/GPU paths, or eager/chunked execution
is valuable regression evidence but is not independent scientific truth.
Metamorphic properties strengthen an oracle but do not replace one.

## Box and PBC convention

Box matrices use shape `(n_structures, 3, 3)`, with each row representing one
cell vector. Lengths are `(a, b, c)`. Angles are `(alpha, beta, gamma)`, where
alpha is between `b` and `c`, beta is between `a` and `c`, and gamma is between
`a` and `b`. Lengths use nanometers, angles use radians internally, and volumes
use cubic nanometers.

Minimum-image calculations use fractional coordinates relative to the row-vector
box matrix and return the shortest periodic displacement supported by the cell.

## Tolerance governance

The executable tolerance source for this suite is
`tests/scientific_truth/evidence/tolerances.json`. The fixtures in
`tests/scientific_truth/conftest.py` expose those governed values to pytest.

- Public box lengths, angles, and reconstructed matrices are rounded to six
  decimal places by their current API implementation. Their absolute tolerance
  is therefore `5e-7` in the reported unit, with zero relative tolerance.
- Small, well-conditioned float64 determinant and MIC examples use an absolute
  tolerance of `1e-12`, with zero relative tolerance.
- External geometry comparisons that traverse float32 storage, notably MDTraj
  trajectories and periodic-cell representations, use an absolute tolerance of
  `1e-6` in the reported unit, with zero relative tolerance. The same governed
  tolerance is used for the paired MDAnalysis comparisons so the external
  agreement matrix has one conservative threshold.
- Format precision, approximate algorithms, and single-precision backends must
  define separate named tolerances with an explicit numerical rationale.

A tolerance must not be loosened solely because a test fails. Increasing one
requires documenting whether the cause is floating-point propagation, public
rounding, file-format precision, an external convention, or an intentionally
approximate method.

Signed periodic quantities must be compared through their wrapped difference.
For dihedrals, use `atan2(sin(observed-expected), cos(observed-expected))` so the
equivalent branch-cut values `-pi` and `+pi` agree. Exact analytic invariants
take precedence over external numerical artifacts. For example, the identity
least-RMSD is exactly zero even when a float32 QCP implementation reports a
small positive value for a five-atom self-comparison.

## Scientific evidence index

The complete symbol-level status and pytest-node mapping is generated in
[`scientific_evidence_matrix.md`](scientific_evidence_matrix.md). The tables
below explain the established validation scenarios and conventions; they are
not a second authoritative inventory.

## Initial validation scenarios

| Quantity | Public API | Evidence | Analytic system | Tolerance |
|---|---|---|---|---|
| Box lengths and angles | `molsysmt.pbc.get_lengths_and_angles_from_box` | Analytic | Orthorhombic `2 x 3 x 4 nm`; triclinic `(2, 2, 3) nm`, `(90, 90, 60) deg` | `5e-7` in output units |
| Box construction | `molsysmt.pbc.get_box_from_lengths_and_angles` | Analytic | Canonical 60-degree row-vector cell | `5e-7 nm` |
| Box volume | `molsysmt.pbc.get_volume_from_box`; `get_volume_from_lengths_and_angles` | Analytic | `24 nm^3`; `6 sqrt(3) nm^3` | `1e-12 nm^3` |
| Orthorhombic MIC distance | `molsysmt.structure.get_distances` | Analytic | `x=0.1` and `1.9 nm` in a `2 nm` cell | `1e-12 nm` |
| Triclinic MIC distance | `molsysmt.structure.get_distances` | Analytic | fractional displacement `(-0.1, -0.1, 0)` in the canonical 60-degree cell | `1e-12 nm` |

## Ensemble and transformation validation index

| Quantity | Public API | Evidence | Analytic system | Tolerance |
|---|---|---|---|---|
| Geometric and weighted center | `molsysmt.structure.get_center` | Analytic | Three explicit Cartesian points with unit and `(1, 2, 3)` weights | `1e-12 nm` |
| Radius of gyration | `molsysmt.structure.get_radius_of_gyration` | Analytic and metamorphic | Three collinear points; weighted two-point distribution; common rigid transform | `1e-12 nm` |
| RMSF | `molsysmt.structure.get_rmsf` | Analytic and metamorphic | Two atoms in two explicit frames; common rigid transform | `1e-12 nm` |
| Rigid fitting | `molsysmt.structure.least_rmsd_fit` | Analytic | Asymmetric four-point structure with a known rotation and translation | `1e-12 nm` |
| Principal geometric axes | `molsysmt.structure.get_principal_axes` | Analytic and metamorphic | Anisotropic six-point Cartesian distribution; translated and rotated copy | `1e-12` |
| Principal inertia axes | `molsysmt.structure.get_principal_axes` | Analytic | Diagonal six-point unit-mass distribution with moments `(10, 20, 26)` | `1e-12` |
| Principal-axis alignment | `molsysmt.structure.align_principal_axes` | Analytic and failure-path | Rotated anisotropic distribution; isotropic degenerate distribution | `1e-12` |
| Explicit proper rotation | `molsysmt.structure.rotate` | Analytic and metamorphic | Known per-frame matrices; rotation/inverse round trip | `1e-12 nm` |
| Temporal unwrapping | `molsysmt.pbc.unwrap` | Analytic | Orthorhombic and canonical 60-degree triclinic boundary crossings | `1e-12 nm` |
| Covalent reconstruction and wrapping | `molsysmt.pbc.wrap_to_pbc`; `wrap_to_mic` | Analytic | Boundary-spanning bonded chains in orthorhombic and triclinic cells | `1e-12 nm` |

Weighted centers and radii reject empty selections, non-finite or negative
weights, length mismatches, and zero total weight. A one-atom radius of
gyration and a one-frame RMSF are exactly zero. Temporal unwrapping and
single-frame covalent reconstruction are separate contracts: `unwrap`
restores each atom's trajectory continuity, while the wrapping functions use
bond connectivity only when `keep_covalent_bonds=True`.

Principal axes are rows ordered by ascending eigenvalue and are canonicalized
to a right-handed basis. Their individual signs remain arbitrary. Equal
eigenvalues define a degenerate subspace, so principal-axis alignment rejects
those structures. Explicit rotation matrices must be finite, orthonormal, and
have determinant +1. Least-RMSD fitting rejects selections with fewer than
three non-collinear points because they cannot determine a unique 3D rotation.

Chunked Rg and RMSF are required to agree with eager execution to `1e-12 nm`
on the bundled pentaalanine trajectory. This is execution-parity evidence and
does not replace the analytic oracles above.

## Physicochemical validation index

| Quantity | Public API | Evidence | Reference system | Tolerance |
|---|---|---|---|---|
| Standard atomic mass | `molsysmt.physchem.get_mass` | Versioned reference and analytic aggregation | H, C, N, O, and Cl atoms divided between two groups | `1e-12 Da` |
| OpenMM particle mass | `molsysmt.physchem.get_mass` | External | Three particles with arbitrary explicit masses | `1e-12 Da` |
| Elemental van der Waals radius | `molsysmt.physchem.get_atomic_radius` | Versioned reference | H, C, N, O, and Cl atoms | `1e-12 nm` |
| ProtOr radius | `molsysmt.physchem.get_atomic_radius` | Versioned reference | Typed alanine heavy atoms | `1e-12 nm` |
| Amino-acid group reference charge | `molsysmt.physchem.get_charge` | Versioned reference and analytic aggregation | Arg, Asp, and Ala under `physical_pH7` only; Collantes ECI is excluded | `1e-12 e` |
| OpenMM partial charge | `molsysmt.physchem.get_charge` | External | Three particles with arbitrary explicit `NonbondedForce` charges | `1e-12 e` |

Reference values are transcribed directly in the Scientific Truth tests rather
than imported from MolSysMT's implementation tables. OpenMM evidence constructs
the particles and force parameters independently before invoking MolSysMT.

The PCA contract is checked against eight Cartesian sign combinations with
exact population covariance `diag(1, 4, 9)`. It returns dimensionless
eigenvectors and squared-coordinate eigenvalues in descending order, so PC1 is
the first row and captures the largest mean squared dispersion. Per-frame
projection is not part of this function.

## External geometry validation index

The initial external fixtures are declared as NumPy arrays in
`tests/scientific_truth/conftest.py`. The external tools and MolSysMT each consume
those arrays directly; no MolSysMT conversion path constructs the oracle input.
The first implementation was verified with MDTraj 1.11.1 and MDAnalysis 2.10.0.

| Quantity | MolSysMT API | MDTraj oracle | MDAnalysis oracle | System | Tolerance |
|---|---|---|---|---|---|
| Pair distances | `get_distances` | `compute_distances` | `calc_bonds` | Four Cartesian points, two rigidly related frames | `1e-6 nm` |
| Angles | `get_angles` | `compute_angles` | `calc_angles` | Two explicit triplets, two rigidly related frames | `1e-6 rad` |
| Signed dihedrals | `get_dihedral_angles` | `compute_dihedrals` | `calc_dihedrals` | One explicit quartet, two rigidly related frames | `1e-6 rad` |
| Raw RMSD | `get_rmsd` | — | `rmsd` without centering or superposition | Reference plus rigid transform | `1e-6 nm` |
| Least RMSD | `get_least_rmsd` | `rmsd` | `rmsd` with centering and superposition | Reference plus rigid transform | `1e-6 nm` |
| Triclinic MIC distance | `get_distances` | `compute_distances` with periodic cell | `calc_bonds` with triclinic dimensions | Canonical 60-degree cell | `1e-6 nm` |

The oracle versions above are provenance for the initial verification, not an
instruction to pin soft dependencies globally. The dedicated scientific CI
environment must record its resolved versions and run all indexed external tests
without skips.

## Curated molecular validation index

Artifact hashes and source notes are maintained in
`tests/scientific_truth/curated/PROVENANCE.md`.

| System | Scientific quantities | Independent readers or oracle | Frames |
|---|---|---|---|
| Met-enkephalin | Backbone distances, angles, and signed dihedrals | MDTraj and MDAnalysis | One PDB model |
| Pentaalanine | Coordinates, box, time, MIC distances, phi/psi dihedrals, and CA least-RMSD | MDTraj HDF5 plus paired H5MSM artifact | Distributed subset of a 5000-frame trajectory |
| Solvated chicken villin HP35 | Covalent reconstruction after deliberate periodic image shifts in distinct solvent molecules | MDTraj periodic bond distances | Frames 0, 10, and 19 |
| Trp-cage 1L2Y | Reader identity, CA coordinates and distances, phi dihedrals, and CA least-RMSD | MDTraj and MDAnalysis | All 38 NMR models or a documented representative subset |
| Rhodopsin (1U19) `md_1u19` | Boundary-spanning MIC distances and XTC box delivery | MDTraj and MDAnalysis | Frames 0, 25, and 50 |

The curated layer tests scientific behavior on realistic molecular data. The
paired HDF5/H5MSM pentaalanine check is artifact parity evidence; the geometry
calculations become external scientific evidence when their expected values are
computed independently by MDTraj.

## Adding validated operations

Each new entry must state the mathematical quantity, convention, input and
output shapes, units, periodic behavior, dtype, tolerance, degenerate behavior,
and oracle provenance. Curated molecular reference systems must be bundled,
versioned, deterministic, and documented before they become validation evidence.

## Experimental review boundaries

The initial Claimed inventory is intentionally finite. Build-peptide evidence
compares named atom inventories and bond graphs against directly scripted Amber
LEaP with ff14SB and direct ParMed parsing. It does not certify geometry, energies
or arbitrary chemical preparation. The existing 40-sequence comparison through
MolSysMT's LEaP wrapper remains additional regression evidence, not a substitute
for independent oracle construction.

SASA evidence uses explicit carbon/probe radii, isolated-sphere and spherical-cap
areas, and an independently constructed MDTraj topology/trajectory. The sampled
one-cap tolerance corresponds to eight surface patches at 960 points on a
0.31-nm inflated sphere; it is a fixture-specific discretization allowance,
not a universal error bound. Other elements, general proteins and cell-list
accuracy require separate evidence. No tolerance was increased to pass a failure.

RMSF has an analytic population-variance construction without structural fitting.
Secondary-structure assignment has an explicit independent-evidence gap; backend
agreement alone would not independently establish DSSP accuracy.

The zero-skip certificate executes every cited node across both scopes, including
references attached to Partial entries. A passing certificate proves those cases
ran; it does not fill a Gap, extend a fixture's declared claim or certify every
experimental profile. Required oracles already belong to the full test environment
(AmberTools, ParMed and MDTraj). A minimal environment may skip optional external
tests, but cannot receive a passing zero-skip certificate for the expanded registry.

## Definition-specific scope

A function exposing multiple scientific definitions must not inherit a broad
validated claim from evidence for only some of them. For `get_charge`, governed
reference checks cover selected physical_pH7 groups and independently declared
OpenMM parameters. Collantes ECI's original values, dimension and additive
interpretation remain under uibcdf/molsysmt#475; the API is therefore partial.
Its legacy wrapper regression is retained outside the scientific-truth inventory.
Passing that regression preserves compatibility; it does not establish the
original descriptor's physical meaning or original-table accuracy.

The pre-1.0 experimental convention for both Collantes tables is bounded:

- ISA retains the maintainer-adopted provisional angstrom-squared interpretation
  and PyUnitWizard standardization. It is a group-reference lookup, not geometric
  SASA or an interface measurement; no higher-level aggregation is offered.
- ECI retains its historical numeric values, electric-charge wrapper and arithmetic
  sums for compatibility. Published descriptions define a sum of atomic-charge
  magnitudes as a side-chain polarity descriptor. The historical sum across
  groups aggregates those scores. A net charge requires signed atomic values
  and a suitable charge assignment. Public introductions, return documentation
  and tutorials carry this distinction.
- #473 and #475 remain open for original-table/formula/unit verification. Third-party
  parity and passing compatibility controls do not close either scientific question.
  A later dimensional or aggregation correction requires an explicit compatibility
  decision rather than an unannounced numerical replacement.
- Source acceptance of this bounded convention does not promote the scientific
  evidence classifications or accept an installed client, candidate or release.
