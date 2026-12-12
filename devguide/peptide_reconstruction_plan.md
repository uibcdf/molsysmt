# Terminal peptide reconstruction and local minimization

Implementation plan reviewed on 2026-12-10 against MolSysMT
`4bc75013d3d5cdf1825f8d4e0b8bc90964a3c9d6`. Start with geometric Cα chirality
(#724), then use it to evaluate terminal candidates (#723). Local minimization
(#725) can proceed in parallel and can later refine a candidate from any source.
MolSysMT supplies coordinates, maps and measurements. Praxis chooses whether
to build, refine or accept a candidate and records that decision in Recorda.
[Terminal segments #723](https://git.uibcdf.org/MolI/molsysmt/issues/723) ·
[Cα geometry #724](https://git.uibcdf.org/MolI/molsysmt/issues/724) ·
[Local minimization #725](https://git.uibcdf.org/MolI/molsysmt/issues/725)

## 1. Measure Cα chirality on the source axes

The loop screen already evaluates a scalar triple product, reads structure
zero, skips glycine and raises on an incomplete quartet. Praxis implements
the same determinant under a field named `signed_volume_nm3`. The determinant
is **six times** the signed tetrahedral volume. The existing CIP operation
assigns absolute stereochemistry using chemical information. A geometric
measurement can work on topology and coordinates immediately after insertion.
[Loop measurement](../molsysmt/build/_peptide_junctions.py) ·
[Shared geometry primitive](../molsysmt/structure/_tetrahedral_geometry.py) ·
[Praxis calculation](https://git.uibcdf.org/MolI/praxis/src/commit/34f6c23ef485d294a06fc2aaba0aa5e8609cad85/src/praxis/_protein_terminus.py#L242) ·
[CIP assignment](../molsysmt/physchem/get_cip_stereochemistry.py)

- Add `structure.get_alpha_carbon_chirality` (proposed name). Resolve the selected groups once, then look up CA, N, C and CB within each full group. Return the original group and atom indices, requested structure indices in order, status, sign and unit-bearing scalar triple product. Use `cross(N−CA, C−CA) · (CB−CA)` in nm³. A positive sign is L-like for the supported standard amino acids.
- Give glycine, coplanar geometry, missing or ambiguous atoms, nonfinite coordinates and unsupported groups distinct outcomes. Preserve the roundoff bound of 32 times the machine epsilon of the coordinate type times the product of the three vector lengths. A caller may apply a stricter scientific threshold. Measure whole coordinates initially and state the image convention explicitly for periodic inputs.
- Make the loop screen consume this measurement and preserve its rejection of non-L or unassessable stereogenic centers. Use the same quartets for the optional OpenMM chirality restraint, evaluating its reference magnitude on the actual prepared particles. Keep general geometry independent of `build`.
- Three orthogonal 0.1 nm displacements gave triple products of +0.001 nm³ initially and after rigid rotation and translation, and −0.001 nm³ after reflection. Exercise this oracle through the public route. Cover glycine, planar and incomplete centers, duplicate atom names, unit conversion, reordered structures and a template-transferred group with partial chemistry. Retain the loop rejection test and check the normalized volume-restraint energy at and away from its reference.

## 2. Generate a terminal segment from one flank

The reported `build_peptide("MetAlaSerLysPro")` example reproduced a 0.133 nm
C–N bond with adjacent angles of 119.75° and 171.35° and ω near 0°. The initial
native conformation fails the requested trans geometry. The existing optional
`engine="LEaP"` route can be evaluated as another donor with the same controls
when AmberTools is available. It was absent from this environment's executable path.
Biopython can build an idealized donor in memory with `read_PIC_seq` and
`internal_to_atom_coordinates`. The existing transfer tool accepts that object,
fits it to the receiver and returns the atom-name mappings and length quantities
that `add_missing_residues` consumes.
[Existing peptide constructor](../molsysmt/build/build_peptide.py) ·
[Biopython internal coordinates](https://biopython.org/docs/latest/api/Bio.PDB.PICIO.html) ·
[Native conversion](../molsysmt/form/biopython_PDBStructure/to_molsysmt_MolSys.py) ·
[Template transfer](../molsysmt/build/get_missing_residue_coordinates_from_template.py) ·
[Residue insertion](../molsysmt/build/add_missing_residues.py)

Review controls used Linux/Python 3.14.10 and Biopython 1.88. One N–CA–C
flank was fitted in each case. Contacts count nonbonded heavy-atom pairs
involving the generated segment at or below 0.18 nm. The retained coordinates
were compared for exact equality through the insertion maps.

| Receiver and segment | Retained atoms | Introduced ω (degrees) | Close pairs |
|---|---:|---|---:|
| Met before Ala–Ser–Lys–Pro | 57/57 | 179.05 | 0 |
| Met–Ala before Ser–Lys–Pro | 47/47 | 179.00, 179.16 | 0 |
| Met–Ala after Ala–Ser | 21/21 | 179.00, 179.00 | 2 |
| Bundled 1TCD protein dimer, Met–Ala before Ser3 in both chains | 3,818/3,818 | 179.00, 178.22 in each chain | 0 in each chain |

For the dimer pilot, transfer Ser3 from B to A with two flanking groups, generate
the donor from `MASKP`, and fit it separately to Ser3 in each chain. Insert both
segments and compose the two insertion maps. Both chains reached 251 groups.
This control used the protein environment and no 1SUX coordinates. The default
insertion policy warned of lost B factors and occupancies. The synthetic cases
also exposed loss of `atoms_ff`. Coordinate recovery alone does not establish
retention of those attributes or force-field readiness.
[Bundled Ser3 transfer control](../tests/build/test_residue_template_transfer.py) ·
[Atom-map composition](../molsysmt/element/atom/compose_atom_maps.py)

- Add `build.model_terminal_segment` (proposed name) for one standard, known N- or C-terminal segment. Stage it on one structure and one explicitly resolved chemical state, as required by insertion. Use the existing `{(chain_index, insertion_position): residue_names}` convention, optional detection report and explicit anchor provenance. Address the local peptide connection by its atoms and insertion site. A user-defined chain or a numeric residue label alone does not establish that connection.
- Start with a deterministic Biopython candidate. Build the requested segment plus its anchor, reuse the native converter and fit, and bind the known donor/receiver anchor pairs explicitly when repeated sequences would tie. Reject missing or collinear anchors. Evaluate a copy. Return candidate coordinates, ordered correspondence, engine/version, anchor atoms and their source, fit RMSD, any attribute losses and reasons for rejection. Identify the coordinates as modeled and their positional uncertainty as uncalibrated. Add bounded torsion alternatives only if coverage requires them.
- Measure every introduced peptide bond, both adjacent angles, ω, Cα chirality, contacts within the segment and contacts with the fixed environment. Record cis/trans relative to the requested peptide profile. The current loop screen accepts either planar isomer. Preserve the general constructor and the two-flank loop contract. Exercise terminal hydrogens, OXT, explicit removals and the actual chemical-state connectivity. Acceptable geometry and complete parameterization have separate evidence.
- Qualify both ends with positive and rejected candidates, using the same call on a peptide and a protein. In TcTIM verify **both** requested routes. First place Ala2 from 1SUX chain B and generate Met1 in each chain. Then generate Met1–Ala2 with no 1SUX, anchored on reconstructed Ser3 in A and observed Ser3 in B. Check P52270 positions 1–251 in both chains, all 3,818 experimental protein coordinates by map, and Recorda provenance in Praxis. Transferred experimental coordinates are modeled in the receiver. Candidate evaluation must leave the source and its preparation history intact.
- For evidence of positional accuracy, mask experimentally resolved terminal segments at both ends. Record the fraction with a geometrically admissible candidate and backbone RMSD against the withheld atoms in the anchor coordinate system. A single-flank fit leaves the orientation of the missing segment uncertain even when the junction is plausible.

## 3. Minimize over explicit mobile atoms

| Existing OpenMM tool | What it supplies |
|---|---|
| `pin_atoms`, `set_pinned_atom_centers`, point and plane harmonic restraints | A finite restoring force. Pin centers can be updated on a live context. |
| `add_harmonic_bond_force`, `build_distance_restraint`, plane and z regions | Pair or group-distance energies and spatial walls. The distance builder's flat bottom penalizes separations **above** its radius. |
| `build_rmsd_force` | An aligned RMSD collective variable for a caller-defined bias. |
| PATCHR's private obstacle, ω and Cα forces | Repulsion **inside** the obstacle radius, a chosen planar torsion, and a restraint on signed volume. These encode the refinement profile. |
| `build_parameterized_system`, OpenMM System copy, atom maps | A physical system with coordinates and preparation correspondence, and the means to make an independent working model. |

PATCHR and Praxis both set the masses of fixed particles to zero before creating
a context. Their physical recipes differ. PATCHR uses AMBER14/TIP3P with
`NoCutoff` and may represent excluded heavy atoms as obstacles. Praxis uses
`CutoffNonPeriodic` at 1 nm and disables center-of-mass removal. Both explicitly
disable distance constraints and rigid water. Carry the effective recipe into
the report and preserve existing forces, groups and physical bonds.
[Public force tools](../molsysmt/third_party/openmm/forces/__init__.py) ·
[PATCHR preparation and forces](../molsysmt/build/_loop_refinement.py) ·
[Praxis relaxation](https://git.uibcdf.org/MolI/praxis/src/commit/34f6c23ef485d294a06fc2aaba0aa5e8609cad85/src/praxis/_protein_relaxation.py#L34) ·
[Parameterized system and maps](../molsysmt/third_party/openmm/build_parameterized_system.py)

Three controls on OpenMM 8.6.1 Reference distinguish the behaviors that need qualification.

1. Two equal harmonic wells centered at 0 and 0.2 nm moved a pinned particle to 0.1 nm. On an independent System with zero mass it stayed exactly at 0, while the mobile particle reached 0.2 nm. OpenMM also rejected a distance constraint between a mobile and a zero-mass particle.
2. For two equal masses at 0 and 0.4 nm, a centroid potential of `500*x_center²` gave 20 kJ/mol. Setting the first mass to zero changed the energy at the **same coordinates** to 80 kJ/mol. Keeping the original centroid weights explicitly restored 20 kJ/mol. An independently copied System can still change its physical potential when masses change. [OpenMM centroid weights](https://docs.openmm.org/latest/api-python/generated/openmm.openmm.CustomCentroidBondForce.html)
3. For `x⁴ + 2y² + z²`, masses `[1, 0, 0, 0]`, mobile start `(2, 1, 0.2)` nm, one callback and tolerance 2 kJ/(mol·nm), the public report gave 1.55942 and `converged=True`. Direct OpenMM forces gave **3.11884** on the mobile Cartesian components. The existing report averages the zeroed fixed rows into its denominator. [Current minimization report](../molsysmt/molecular_mechanics/_openmm_minimization.py)

**First delivery.** Add one reusable OpenMM helper, provisionally
`third_party.openmm.build_system_with_fixed_particles(system, fixed_particle_indices)`.
Validate the particle axes and create a detached System copy before changing
masses. Preserve pre-existing zero masses, verify virtual-site parentage and
retain forces and parameters. Start with the unconstrained force profiles used
by both consumers. For implicit centroid weights, preserve the original weights
on the copy or reject the model explicitly. Apply the same check inside supported
collective variables. Reject unsupported force types, constraints or virtual-site
dependencies before use. Qualify mobile-only constraints against the existing
projection and budget controls before admitting that profile. Treat fixed–fixed
constraints separately and check their initial distances. Verify equal energies
and mobile forces at several identical poses of the original and copied models.
The helper belongs alongside the system builder
because it prepares a model before the context exists.
[System copy](../molsysmt/form/openmm_System/copy.py) ·
[OpenMM System](https://docs.openmm.org/latest/api-python/generated/openmm.openmm.System.html)

**Second delivery.** Extend `molecular_mechanics.potential_energy_minimization`
with an optional keyword-only `mobile_selection`. Qualify one native structure
with an explicit physical recipe or a parameterized System plus coordinates and
a verified atom-to-particle map. Preserve whole-system behavior when omitted.
The current parameterizer defaults to hydrogen-bond constraints and does not
expose the Praxis cutoff distance, rigid-water switch or center-of-mass removal
as public builder keywords. Extend its owning recipe adapter where necessary
and retain the supplied-model route. Keep live Context/Simulation
support on its existing path until local-mode ownership and runtime settings
can be reproduced independently.
[Public minimizer](../molsysmt/molecular_mechanics/potential_energy_minimization.py) ·
[Parameterization options](../molsysmt/form/openmm_Topology/to_openmm_System.py) ·
[OpenMM minimizer and force groups](https://docs.openmm.org/latest/api-python/generated/openmm.openmm.LocalEnergyMinimizer.html)

- Validate nonempty mobile selection and compose full input/preparation/particle maps, including added hydrogens, omitted atoms and permutations. Refuse stale or duplicate maps, explicitly selected massless particles, unrepresented mobile atoms and domain cuts through covalent bonds. Report which components participate in the physical model, which act as obstacles, and which are omitted.
- Compare engine coordinates of fixed particles before and after. Transfer only mapped mobile coordinates after validation. Check exact equality on the original native coordinate representation, including the source in copy mode. Atomic writeback protects in-place calls on failure.
- For the first unconstrained profile, compute final force RMS over the `3 × N_mobile` components from active force groups. Validate the effective engine tolerance against that criterion. Report both energies, actual recipe/platform, axes, mobile RMS, tolerance, callback count, budget and stop reason. Keep parameterization failures distinct from optimizer outcomes. Preserve the existing report and bounded constraint-penalty history for whole-system calls.
- Reuse the public route from PATCHR and then Praxis, keeping each caller's physical recipe and optional restraints. Verify a mapped transferred segment, a displaced mobile group that relaxes toward a known geometry, and the three analytical controls above. Compare raw and relaxed chirality, junctions, clashes and fixed coordinates. Include a budget stop, model rejection without mutation, reordered particles, an independent copy and a PATCHR regression with its actual force groups.

For each delivery, update the public stability registry as applicable, docstrings
and doctests, User Guide and Cookbook, and the corresponding Four Paths material.
Record focused regression evidence on MolSysMT and obtain the Praxis receipt for
its consuming calls and Recorda records before marking the integrations complete.

The baseline on the reviewed revision passed 31 focused tests with
`pytest-receptor` on Linux/Python 3.14.10. Four warnings reported discarded
B factors and occupancies during staged loop insertions. The tests cover live
pin centers, distance and RMSD forces, two minimization budget cases, loop
chirality rejection and the deposited 1TCD Ser3 transfer.
[Force tests](../tests/third_party/openmm/forces/) ·
[Minimization budget tests](../tests/molecular_mechanics/potential_energy_minimization/test_potential_energy_minimization.py) ·
[Loop rejection test](../tests/build/test_model_missing_loop.py)

## Implementation checkpoint on 2026-12-10

The directed Linux/Python 3.14.10 suite passed 127 cases. The final
targeted rerun passed 56 cases, including the public doctests and the
OpenMM worker control. The API, course and dependency validators passed.

The public Cα measurement now drives both the loop geometry screen and the
reference quartets for its chirality force. The terminal proposal uses a
single, explicitly paired Biopython flank and reports the geometry of
every new junction. Both 1TCD reconstruction routes preserved the 3,818
input protein coordinates and recovered the exact UniProt P52270 sequence
in each chain. An isolated Praxis trial at `34f6c23ef4`, with its private
deposited-sequence import migrated to the public API and the terminal call
adapted locally, passed both routes and checked modeled or observed anchor
provenance in Recorda for the route without 1SUX.
[Chirality tests](../tests/structure/test_get_alpha_carbon_chirality.py) ·
[Terminal tests](../tests/build/test_model_terminal_segment.py) ·
[Canonical sequence](https://www.uniprot.org/uniprotkb/P52270/entry)

In a separate withheld-coordinate control on 1TCD chain A, the one- and
two-residue N-terminal candidates passed the geometry screen and had
backbone RMSD of 0.1416 and 0.1084 nm in the receiver coordinate system.
The corresponding C-terminal candidates had RMSD of 0.1467 and 0.1450 nm
and reported short contacts with the surroundings. These four placements
describe the behavior of the deterministic proposal for this structure.

Local minimization supports the unconstrained OpenMM profile with an
explicit native recipe or a mapped parameterized model. The PATCHR
refinement worker uses this route. Controls reproduce the 20 kJ/mol
centroid energy and mobile forces with the original weights, reject
stale correspondence before writeback and measure convergence on the
mobile components. The first profile requires unconstrained models
without virtual sites. A second isolated Praxis trial at `34f6c23ef4`
used the CPU AMBER14/TIP3P recipe with a 1 nm nonperiodic cutoff. The
1TCD hydrogen-rebuild control converged and its fixed coordinates
matched exactly. These trials verify the proposed calls. Praxis
maintains the consuming changes in its own repository.
[Fixed-particle tests](../tests/third_party/openmm/test_build_system_with_fixed_particles.py) ·
[Local minimization tests](../tests/molecular_mechanics/potential_energy_minimization/test_local_minimization.py) ·
[PATCHR worker test](../tests/build/test_model_missing_loop.py)

### Corrections after implementation review

- Treat atoms with missing elements as possible obstacles and identify them
  when they participate in short contacts. The terminal-screen regression
  places a fixed lysine NZ at the proposed methionine CB and verifies that
  removing only the element annotation preserves the contact and review outcome.
  [Terminal contact regression](../tests/build/test_model_terminal_segment.py)
- Read Cα geometry on the selected structure and atom axes. The H5MSM test
  observes reads for two distinct structures and eight atoms while the report
  preserves repetitions on both axes.
  [Projected chirality regression](../tests/structure/test_get_alpha_carbon_chirality.py)
- Apply supported stored controls during recipe-based minimization and reject
  unsupported controls. Reject masked selection entries before writeback.
  Verify both the precursor and prepared axes of a hydrogenation report and
  check exact fixed coordinates on each.
  [Local minimization regressions](../tests/molecular_mechanics/potential_energy_minimization/test_local_minimization.py)
- Keep the mobile force RMS, tolerance, units and convergence flag in the
  PATCHR refinement report alongside the stop reason and geometry assessment.
  [PATCHR worker and public report regressions](../tests/build/test_model_missing_loop.py)

### Preserve occupancy and B factors during insertion

`add_missing_residues` and native `add` accept
`attribute_policy={"occupancy": "preserve", "b_factor": "preserve"}`.
Either attribute can be requested independently. The shared projection copies
retained values to their output positions and records unmeasured sites as NaN
on the same atom and structure axes. H5MSM preserves the arrays and missing
entries. The Ser3 regression checks every mapped 1TCD value, preserves an input
zero and a missing value, and verifies direct and resident queries after writing.
[Forgejo issue #633](https://git.uibcdf.org/MolI/molsysmt/issues/633#issuecomment-14180) ·
[Insertion regression](../tests/build/test_add_missing_residues.py)

`add_terminal_atoms` accepts the same policy when attaching independently
generated hydrogens. Its report and preparation history use the same
`structural_attributes` coverage as residue insertion. An isolated Praxis
rebuild of 1TCD with manual restoration disabled retained the measurements
of all 3,818 experimental atoms after reopening H5MSM. Each field recorded
3,900 missing entries across the six modeled Ser3 atoms and 3,894 attached
hydrogens. B-factor units were retained.
[Attachment regression](../tests/build/add_terminal_atoms/test_add_terminal_atoms.py)

### Regional correspondence for homologous donors

The global scoring profile is shared by `topology.get_sequence_alignment`
and `topology.assess_sequence_alignment_region`. The regional assessment
bounds the scoring grid and the number of optimal alignments inspected.
Agreement requires the complete set of optima. A pair of different regional
maps is sufficient evidence of conflict. A truncated agreeing search retains
its first witness and leaves the certified map absent. Gaps and substitutions
remain explicit on an agreed map. Template transfer opts into this assessment
with `max_alignments`, covering the added sequence and the flanks used for
fitting. Global uniqueness remains the default.

For [Forgejo #727](https://git.uibcdf.org/MolI/molsysmt/issues/727), the bundled
1TCD A receiver and archived [1TRD](https://www.rcsb.org/structure/1TRD) A donor
(`1TRD.cif.gz`, SHA-256 `212edb9b2d7731b785c0df5f0670dd264ce91aad20390f58748f01650d6296b9`)
were aligned after removing receptor groups 110–111. A budget of 16 left the
regional map unevaluated. A budget of 1,024 examined all 729 optimal global
alignments and certified donor group indices 107–108 with receiver/donor
flank pairs `(104, 105), (105, 106), (106, 109), (107, 110)`. Fitting N, CA,
C and O gave 0.02453338 nm RMSD. The junction assessment independently returned
`requires_adjustment`.
[Regional guards](../tests/topology/get_sequence_alignment/test_assess_sequence_alignment_region.py) ·
[Template transfer guards](../tests/build/test_residue_template_transfer.py)

### Individual source pairs across all optimal alignments

[Forgejo #736](https://git.uibcdf.org/MolI/molsysmt/issues/736) adds
`topology.get_invariant_sequence_pairs` for consumers that can use partial
correspondence. The whole-region test in #727 and the strict placement
contract in #733 remain unchanged. A consumer that accepts partial mappings
can project the ordered identical group pairs onto unique atom names and
call `structure.least_rmsd_fit` with explicit atom pairs. It must separately
assess inventory, coverage and geometry.

Method `global_affine_optimal_path_support@1` uses the same complete axes
as `aligner.align(reference, query)`. Each grid cell stores a predecessor
mask for each of three final steps (pair, reference only, query only).
By default opening an internal gap costs 5 integer units and extending it costs 1.
Matches score 10, substitutions and terminal gaps score 0. Opposite gap
transitions are allowed. The scoring unit is 0.1. The implementation checks
the effective Biopython profile, requires a tolerance that covers floating
roundoff while distinguishing adjacent score levels, and checks the final
score against the provider.

Every prefix of an optimal path maximizes its score at its ending state.
Conversely, any maximizing predecessor of a state on an optimal path can
use the same suffix. Starting from **all** optimal terminal states and
following all tied predecessors therefore marks exactly the states on
optimal paths. Each path consumes each query letter once. A single
reachable paired state for that letter, with no reachable query-only
step, proves its partner. A gap alone is obligatory. All other combinations
are ambiguous. A provider count overflow leaves the proof intact.

Time and storage scale with `(n_query + 1) * (n_reference + 1)`. The cell
limit is checked before allocating the provider grid. After releasing it,
the proof uses three trace bytes and one reachability byte per cell, plus
rolling score rows and linear output. An exhausted budget leaves all
positions unresolved. [Contract tests](../tests/topology/get_sequence_alignment/test_get_invariant_sequence_pairs.py)
compare the graph against exhaustive tracebacks for all 900 ordered pairs
of nonempty binary sequences up to length four.

#### Protein scoring and sensitivity

[Forgejo #741](https://git.uibcdf.org/MolI/molsysmt/issues/741) adds the same
keyword-only `scoring_profile` and `end_gap_policy` to alignment, identity,
regional correspondence and invariant pairs. The default retains the
original free ends. BLOSUM62 uses the Biopython substitution table with
gap scores −10 and −0.5, including terminal gaps. Explicit `free` and
`penalized` policies apply to both axes. The first row and column charge
leading gaps. Steps along the last row and column charge trailing gaps.
The graph scales every term by ten and compares integer scores exactly.
The provider's matrix, alphabet, gap terms and tolerance are checked
before certifying a pair. Matrix entries and half-unit gaps are exactly
representable in binary. The report and Recorda identify the table by
SHA-256 of compact JSON containing the ordered alphabet and integer rows.

[Protein controls](../tests/topology/get_sequence_alignment/test_protein_scoring.py)
compare all 900 ordered pairs over A and W at lengths one through four
under each end policy with independent exhaustive tracebacks. They also
check substitutions with positive scores, disjoint source positions,
overflow without traceback, bounded regional witnesses and a modified
provider matrix.

On 11 December 2026 the offline TIMs replay used the canonical queries
in `preparacion_panel_2026-12-11.tar.gz` and both observed protein chains
of 1YPI assembly 1 from `orientacion_2026-12-11.tar.gz`. Follow
`identities` in the TIMs evidence script `verificar_orientacion_2026_12_11.py`.
Each reference had 247 letters with SHA-256
`c79163f1d8be1936b97a4fa08ca64cd918c6819516a2c24eecbfc0f78d63a0bb`.
With Biopython 1.88 all partner sets, potential gaps and certified pairs
agreed with enumeration on both original chain axes. Counts are per chain.

| Query | Default identities / ambiguous | BLOSUM62 score | Optima | Identities | Substitutions | Gaps | Ambiguous |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| L8GKW8 | 72 / 89 | 45.5 | 24 | 52 | 139 | 30 | 23 |
| L8GE90 | 99 / 52 | 353.5 | 2 | 94 | 91 | 24 | 2 |

Each model certifies its own map. Consumers decide whether the coverage
and independent structural evidence support a transfer.

#### Offline reception controls

Run [the replay](../devtools/scripts/check_invariant_sequence_pairs.py) with
one original model v6 CIF and the prepared TIMs panel archive. Both inputs
and the extracted H5MSM members are pinned by SHA-256. The additional
E0SA87 and A0A1I7VC25 CIFs are also available in the TIMs pilot retrieval
archive. The replay converts to native MolSys, drops hydrogens, selects A
and B independently on each whole template and checks reciprocal pairs.
For P52270 against 1TPD it also enumerates all 729 provider alignments per
chain and compares every position. Counts below apply to each chain.

```bash
python devtools/scripts/check_invariant_sequence_pairs.py AF-P52270-F1-model_v6.cif modelos_TIMs_2026-12-11.tar.gz
```

| Query | Template | Optima | Identical | Substituted | Obligatory gap | Ambiguous |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| P52270 | 1TPD | 729 | 182 | 49 | 1 | 19 |
| P52270 | 2JK2 | 21,415,919,616 | 134 | 45 | 1 | 71 |
| E0SA87 | 1TPD | 7,219,445,760 | 97 | 69 | 11 | 65 |
| E0SA87 | 1TCD | 82,915,522,560 | 93 | 62 | 4 | 83 |
| E0SA87 | 2JK2 | 16,957,440 | 109 | 63 | 12 | 58 |
| A0A1I7VC25 | 1TPD | 233,280 | 130 | 76 | 29 | 36 |
| A0A1I7VC25 | 1TCD | 1,714,176 | 124 | 68 | 27 | 52 |
| A0A1I7VC25 | 2JK2 | 13,608 | 155 | 65 | 24 | 27 |

### Fixed-backbone terminal alternatives

For [Forgejo #730](https://git.uibcdf.org/MolI/molsysmt/issues/730),
`model_terminal_segment` accepts a positive `max_attempts` budget. One
preserves the initial fit alone. Higher budgets include that fit and reuse
the native Top8000 side-chain library for modeled atoms in short contacts.
The staged hierarchy stays fixed. Each proposal starts from the original
fit and receives its own peptide geometry, chirality and contact screens.
The caller owns acceptance. Recorda captures the flank and search evidence
under [the preparation policy](recorda_provenance.md).

The 2026-12-11 Linux/Python 3.14 control used Biopython 1.88 and the two
observed protein chains from [2JK2](https://www.rcsb.org/structure/2JK2).
With `path` pointing to the archived `2JK2.bcif.gz`, use the first insertion
site of chain A for each step. Ser4 refers to the P60174 position supplied
by the caller. This control uses the observed group order directly.

```python
from hashlib import sha256
import molsysmt as msm

assert sha256(path.read_bytes()).hexdigest() == (
    "700d8b42e0ce855ffa02cdb9aa318eae0e5d6bf2bee0d7148865648a736bfa87"
)
source = msm.convert(path, selection='group_type == "amino acid"')
ser = {(0, 0): ["SER"]}
fit = msm.build.model_terminal_segment(source, ser)
assert fit["report"]["status"] == "passes_geometry_screen"
policy = {"occupancy": "preserve", "b_factor": "preserve"}
first = msm.build.add_missing_residues(
    source, ser, fit["residue_coordinates"], attribute_policy=policy, return_report=True,
)
receiver = first["molecular_system"]
gap = {(0, 0): ["MET", "ALA", "PRO"]}
result = msm.build.model_terminal_segment(
    receiver, gap, max_attempts=6,
    anchor_source={"status": "reconstructed", "group_id": "4", "structure_ref": "pdb:2JK2"},
)
assert result["report"]["fixed_environment_contact_atom_pairs"].tolist() == [[3, 278]]
assert result["report"]["search"]["passing_candidate_indices"] == [5]
final = msm.build.add_missing_residues(
    receiver, gap, result["candidates"][5]["residue_coordinates"],
    attribute_policy=policy, return_report=True,
)
```

The original Met CG to OD2 distance was 0.15973431 nm against a 0.18 nm
cutoff. Attempts 1–4 retained short contacts. Attempt 5 (Met `ttp`) had
none. All three Cα sites were L-like, all three junctions trans and the
C–N distances remained 0.13308555, 0.13309122 and 0.13321875 nm. The
insertion maps preserved the 3,706 observed atoms and six reconstructed
Ser4 atoms exactly. The full Praxis preparation decision remains independent.
[Terminal regression tests](../tests/build/test_model_terminal_segment.py)
