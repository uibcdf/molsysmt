---
summary: Review reusable capabilities in the OpenMM and OpenMMTools source trees
issue: uibcdf/molsysmt#12
status: partial
opened: 2026-11-17
closed:
verification: measured
area: [api]
guard:
normative:
blocked_by: []
supersedes: []
---

# OpenMM and OpenMMTools capability review

The requested OpenMM/OpenMMTools study is complete. Issue #12 also covers other
libraries, so the broader inventory remains open. The main finding is a
reproduced error in an existing MolSysMT API
([#773](../archive/resolved_bugs/potential_energy_decomposition_drops_terms_and_ignores_live_openmm_context_state.md),
corrected after the study).
The clearest new reusable operation is an explicit periodic-cell basis conversion
([#774](../archive/resolved_proposals/support_explicit_periodic_cell_basis_conversion_for_openmm_export.md),
delivered for aligned cells under Forgejo #81).

## Sources and limits

Both reference checkouts were clean when inspected on 2026-11-17. The MolSysMT
comparison used `a57f4c51b4feafc54cad2677c862cae85c4e2534`. OpenMM source
observations refer to `ba0aa236ac4d07241382869604c4d2ea58c4f3f5`. OpenMMTools
source observations refer to `a42cbdc862a0a4fe996a579dd1b04611ce9916a4`. The two
local checks used the installed OpenMM 8.6.1, and the cell check loaded the
pinned source function explicitly. Each check was a small static witness.
The reviewed OpenMM Python files carry permissive notices, and OpenMMTools
uses the [MIT license](https://github.com/choderalab/openmmtools/blob/a42cbdc862a0a4fe996a579dd1b04611ce9916a4/LICENSE).
This study uses source concepts. Any later code reuse must retain applicable
notices and identify its source. Scientific attribution must distinguish
original methods, adaptations and software actually executed.

## OpenMM comparison

| Operation and inspected source | MolSysMT fit and users | Contract and evidence needed |
| --- | --- | --- |
| Convert cell lengths and angles to vectors and back. [`internal/unitcell.py`](https://github.com/openmm/openmm/blob/ba0aa236ac4d07241382869604c4d2ea58c4f3f5/wrappers/python/openmm/app/internal/unitcell.py) | Reuse `pbc.get_box_from_lengths_and_angles`, `get_lengths_and_angles_from_box` and `get_volume_from_box` for general analysis and visualization. Native construction preserves the requested cell geometry and accepts per-structure quantities. | Existing analytical tests cover lengths, angles and volumes in `tests/scientific_truth/pbc/test_box_geometry.py`. Engine-specific reduction changes the basis-derived lengths and angles. A comparison must account for that distinction. |
| Reduce a triangular cell basis. [`reducePeriodicBoxVectors`](https://github.com/openmm/openmm/blob/ba0aa236ac4d07241382869604c4d2ea58c4f3f5/wrappers/python/openmm/app/internal/unitcell.py#L81) | `pbc.reduce_triclinic_box` owns the reusable basis change. Native OpenMM adapters expose the opt-in export under Forgejo #81. | The tested 30-degree cell is rejected by direct export and accepted after subtracting `a` from `b`. The delivered report gives the basis and inverse maps with active length units. Exact tests cover coordinates, images and volume. Rotated cells require coordinated alignment before this route. [OpenMM periodic box requirements](https://docs.openmm.org/latest/userguide/theory/05_other_features.html#periodic-boundary-conditions). |
| Element lookup by symbol, atomic number or nearest mass. [`element.py`](https://github.com/openmm/openmm/blob/ba0aa236ac4d07241382869604c4d2ea58c4f3f5/wrappers/python/openmm/app/element.py) | Reuse `element.atom.normalize_atom_types` and `physchem.get_mass`. An exact atomic-number lookup could consolidate format-local tables if a consumer needs it. Avoid mass-based identification by default because force-field masses and isotopes may differ from reference weights. | Keep element symbols, isotope mass numbers, standard weights and stored particle masses distinct. Test the selected versioned table, invalid or missing values and vector ordering. This is a small lookup task independent of OpenMM installation. [CIAAW atomic weights](https://www.ciaaw.org/atomic-weights.htm). |
| List internal and external bonds, add standard and disulfide bonds. [`topology.py`](https://github.com/openmm/openmm/blob/ba0aa236ac4d07241382869604c4d2ea58c4f3f5/wrappers/python/openmm/app/topology.py) | Reuse `ChemicalStates.get_bonds`, `chemical_states.get_bondgraph`, `build.get_covalent_bond_candidates` and the disulfide detector/build paths. A new bond filter would need a repeatable consumer workload. Preserve the distinction between a candidate and a stored declaration. | Evidence should check source atom or group indices, chemical-state scope and exact endpoint membership. OpenMM's proximity-based CYS rule is a heuristic, with a fixed cutoff and ordering. Avoid importing it as chemical authority. Small declared graphs are sufficient. |
| Place hydrogens and build solvent or membrane environments. [`modeller.py`](https://github.com/openmm/openmm/blob/ba0aa236ac4d07241382869604c4d2ea58c4f3f5/wrappers/python/openmm/app/modeller.py) | Reuse `build.add_missing_hydrogens`, protonation assessment, native water/ion tools and `build.solvate`. Review the existing hydrogen refinement route under #323 and uibcdf/praxis#3. Take membrane assembly, solvation and equilibration to a concrete protocol review with Praxis when needed. | Keep chosen states, coordinate/atom maps and engine/force-field assumptions explicit. Model-specific placement needs independent geometry and conservation checks. Membrane equilibration requires separate scientific/resource review beyond the static fixtures in this study. [OpenMM model building guide](https://docs.openmm.org/latest/userguide/application/03_model_building_editing.html). |
| Add missing dependent water sites. [`Modeller.addExtraParticles`](https://github.com/openmm/openmm/blob/ba0aa236ac4d07241382869604c4d2ea58c4f3f5/wrappers/python/openmm/app/modeller.py#L1113) | Experimental `build.add_missing_virtual_sites` applies the AMBER14/TIP4P-EW and CHARMM36/TIP5P templates to isolated water groups in one structure. Retained atom coordinates and labels survive with explicit maps. `ChemicalStates` retains original chemistry and preparation history. | An independent affine combination and a local coordinate construction check geometry. H5MSM 1.0 saves the extra inventory, positions and evidence. Reapplying the named template creates live OpenMM site rules. Portable mechanical rules and particles with independent motion, such as Drude particles, remain separate work. [Forgejo #681](https://git.uibcdf.org/MolI/molsysmt/issues/681). |

## OpenMMTools comparison

| Operation and inspected source | MolSysMT fit and users | Contract and evidence needed |
| --- | --- | --- |
| Inspect forces and select compatible energy groups. [`forces.py`](https://github.com/choderalab/openmmtools/blob/a42cbdc862a0a4fe996a579dd1b04611ce9916a4/openmmtools/forces.py#L54) and [`ThermodynamicState.reduced_potential_at_states`](https://github.com/choderalab/openmmtools/blob/a42cbdc862a0a4fe996a579dd1b04611ce9916a4/openmmtools/states.py#L912) | `molecular_mechanics.get_model_recipe` already exposes effective model controls, and `get_potential_energy` has per-term output. Prioritize #773. Force identity and the live Hamiltonian matter for any future decomposition or reuse. | Three two-particle checks demonstrate duplicate-label loss, the use of default box and parameters, and source mutation. Validate each force term analytically, total agreement, original ownership, active box/parameters and qualified refusal of unsupported context state. Use the existing OpenMM route. |
| Radial harmonic and flat-bottom restraints on atoms or centers. [`RadiallySymmetricRestraintForce`](https://github.com/choderalab/openmmtools/blob/a42cbdc862a0a4fe996a579dd1b04611ce9916a4/openmmtools/forces.py#L234) | MolSysMT already has OpenMM point and plane restraints, pinning and harmonic bond helpers. An engine-neutral two-group restraint could fill a gap once a workflow needs it. Keep standard-state corrections in the BindingMT scientific owner with protocol choices registered in Praxis. | Specify center weights, participant membership, dimensions of force constants and the periodic image used for both centers. Use two analytical groups and finite-difference force checks. A correction also requires explicit ensemble, standard concentration and integration assumptions. |
| Switched reaction-field variants. [`UnshiftedReactionFieldForce` and `SwitchedReactionFieldForce`](https://github.com/choderalab/openmmtools/blob/a42cbdc862a0a4fe996a579dd1b04611ce9916a4/openmmtools/forces.py#L1110) | `get_model_recipe` inspects the OpenMM reaction-field settings and `get_non_bonded_potential_energy` has a bounded parity scope. A separate variant changes the physical model. Defer until requested by a protocol or user. | Validate energies and gradients across the switching region, exclusions, cutoff and PBC, and identify which published formulation is used. Standard cutoff electrostatics and these variants require separately reported assumptions. [OpenMM cutoff electrostatics](https://docs.openmm.org/latest/userguide/theory/02_standard_forces.html#coulomb-interaction-with-cutoff). |
| Snapshot a configuration and evaluate reduced potentials across states. [`states.py`](https://github.com/choderalab/openmmtools/blob/a42cbdc862a0a4fe996a579dd1b04611ce9916a4/openmmtools/states.py) | `Structures`, `MolecularMechanics` and the OpenMM adapters supply geometry and model pieces. The OpenMMTools thermodynamic state has ensemble parameters with separate semantics from MolSysMT chemical states. BindingMT owns binding free-energy methods, Praxis owns protocol registration, and Nextia owns project/run orchestration. | A concrete consumer could request a reusable reduced-energy primitive. It would require dimensionless output, temperature, the configuration's volume for pressure coupling and separate configuration/model/state axes. Compare analytical `U/(RT)` and `(U+pV)/(RT)` with consistent molar units. Review the original statistical target before adding ensembles. [Shirts and Chodera, 2008](https://doi.org/10.1063/1.2978177), cited in the reviewed source. |
| Reuse contexts with compatible systems and integrators. [`cache.ContextCache`](https://github.com/choderalab/openmmtools/blob/a42cbdc862a0a4fe996a579dd1b04611ce9916a4/openmmtools/cache.py#L214) | Retain this as a design reference for an owned evaluator if repeated context construction measures as costly. Global caches would complicate model edits, cancellation, platform/device ownership and resource control. Take orchestration reuse to the caller with the actual workload. | Require reset and compatibility tests for box, positions, parameters, platform properties and integrator state. Measure context creation, reuse and peak CPU/device memory. Apply capacity and lifetime bounds. [OpenMMTools ContextCache contract](https://openmmtools.readthedocs.io/en/stable/api/generated/openmmtools.cache.ContextCache.html). |

## Priority

1. Fix and verify #773 on supported public routes before 1.0. It can silently
   return an incorrect analysis and modify a caller-owned engine system.
   The linked resolution records the completed correction and its receiving scope.
2. The aligned-cell reduction from #774 is available through
   `pbc.reduce_triclinic_box` and the explicit OpenMM export option.
   Coordinated rotation remains a distinct operation on system geometry.
3. Reuse the existing cell, mass, graph, solvent, ion and preparation tools.
   Revisit exact atomic-number lookup, virtual-site interchange, group restraints
   or local evaluator reuse only with a concrete consumer and an independent
   validation fixture.
4. Route ensemble protocols, standard-state corrections, free-energy workflows
   and execution policy to their scientific and orchestration owners. The
   existing OpenMMTools dependency disposition remains in
   [#524's record](runtime_dependency_api_floors.md).

The two local witnesses distinguish a correctness issue from an interoperability
proposal. Claims in other rows are source comparisons. Performance, cross-engine
scientific equivalence and installed release compatibility require separate evidence.

## Follow-up on OpenMMTools reuse — 2026-11-26

The capability review was revisited on MolSysMT
`bfe3bdde0e3e7eaa7433cb1a7c15f67df73b8481` after the configurable OpenMM
Context and mapped RMSD builder landed. The upstream source revisions above
still apply. Runtime probes used Python 3.14 and OpenMM 8.6.1 in
`MolI_dev@3.14`. The OpenMMTools and PyMBAR observations are source-level
findings.

### Mechanical and kinetic degrees of freedom

[Forgejo #678](https://git.uibcdf.org/MolI/molsysmt/issues/678) records a
reproduced defect in
[`molecular_mechanics.get_degrees_of_freedom`](../../molsysmt/molecular_mechanics/get_degrees_of_freedom.py).
The inspected helper counted every OpenMM particle before subtracting constraints.
Zero-mass fixed particles and dependent virtual sites add no independent
mobile coordinates. For kinetic temperature, also declare whether the
convention accounts for removal of center-of-mass momentum.
[OpenMM StateDataReporter source](https://github.com/openmm/openmm/blob/ba0aa236ac4d07241382869604c4d2ea58c4f3f5/wrappers/python/openmm/app/statedatareporter.py#L297-L309).

| OpenMM model | MolSysMT count | OpenMM temperature-reporting count |
| --- | ---: | ---: |
| Two mobile particles | 6 | 6 |
| Two mobile particles with one distance constraint | 5 | 5 |
| One mobile particle and one fixed particle | 6 | 3 |
| Two mobile particles and one virtual site | 9 | 6 |
| Three mobile particles with center-of-mass momentum removal | 9 | 6 |

The last row compares distinct conventions. Removing linear momentum
affects the kinetic-temperature denominator, while positions retain their
global translation freedom. A future contract should identify the requested
quantity before choosing the convention. The virtual-site failure needs
only a local analytical witness:

```python
import molsysmt as msm
import openmm

system = openmm.System()
for mass in (12.0, 12.0, 0.0):
    system.addParticle(mass)
system.setVirtualSite(2, openmm.TwoParticleAverageSite(0, 1, 0.5, 0.5))
assert msm.molecular_mechanics.get_degrees_of_freedom(system) == 6
```

At the inspected revision the call returned 9 and failed the assertion. The
temperature-reporting comparison initializes OpenMM's reporter on the
constructed System without allocating a simulation context.

### Delivered OpenMM operations

- [Forgejo #678](https://git.uibcdf.org/MolI/molsysmt/issues/678) corrects the
  default mechanical count and adds the keyword-only definition
  `kinetic_temperature`. Fixed and virtual particles contribute no independent
  coordinates. A distance constraint is counted when it constrains mobile
  motion, under the assumption of independent declarations. The kinetic
  convention deducts three dimensions once when a `CMMotionRemover` acts on
  mobile particles. A live Context or Simulation supplies its own System. The
  [regression suite](../../tests/molecular_mechanics/get_degrees_of_freedom/test_get_degrees_of_freedom.py)
  checks both counts, the native conversion and the live OpenMM routes. The
  executed user-guide notebook also uses a bundled parameterizable alanine
  dipeptide for its native example.
- [Forgejo #679](https://git.uibcdf.org/MolI/molsysmt/issues/679) adds
  `third_party.openmm.forces.build_distance_restraint` on OpenMM's
  `CustomCentroidBondForce`. The harmonic profile penalizes departures in
  either direction and the flat-bottom profile penalizes separations above its
  radius. Centers use equal weights by default and also accept source masses
  or explicit weights. The two ordered particle maps must agree on shared
  atoms. Under PBC the minimum-image convention applies to separation between
  centers of selections that are kept whole. The optional report retains
  parameters with units, the full index correspondence, effective weights
  and method attribution. OpenMMTools is credited as a reference for the
  flat-bottom profile. [Analytical tests](../../tests/third_party/openmm/forces/test_build_distance_restraint.py)
  check energies, forces, unit policies, mapping and periodic images on OpenMM
  8.6.1 Reference. [User guide](../../docs/content/user/tools/third_party/openmm/forces/index.md).

The local source regression set passed 270 tests with Pytest Receptor on
Python 3.14 and OpenMM 8.6.1. It includes both feature guards, the existing
RMSD and pinning regressions, weighted centers, the mechanical addon routes
and the native MolSysViewer preflight. Both docstring examples passed and
the degrees-of-freedom tutorial notebook was executed in `MolI_dev@3.14`.

### Practical candidates

- OpenMMTools integrators are OpenMM `CustomIntegrator` subclasses. The existing
  configured-integrator Context route can receive that kind of object.
  An optional named factory would need a consumer, installed-provider tests
  and a qualified acquisition route. Geodesic BAOAB and external-perturbation
  protocol work are more distinct uses than another named Langevin default.
- A dimensionless reduced-potential evaluator could reuse the existing
  OpenMM energy and box operations. Keep configuration and thermodynamic
  state axes distinct. Begin with explicit NVT and isotropic NPT cases,
  then consider a bounded evaluator for compatible Hamiltonians. The sampler
  and its analysis retain the protocol or method owner.
- OpenMMTools delegates statistical inefficiency to PyMBAR. A general
  time-series result could carry the estimated initial transient, statistical
  inefficiency, effective sample count and the selected structure indices.
  Treat the estimate as evidence about the chosen observable and sampling
  intervals.
- The OpenMMTools FIRE implementation divides the Euclidean force norm by
  the number of degrees of freedom in its convergence check. A conventional
  component RMS uses the square root of that count. Qualify stopping,
  constraints and context ownership before using that implementation as a
  route for the MolSysMT minimization contract.

The scientific owners define restrained paths, replica exchange, alchemical
sampling and binding standard-state corrections. General force construction
and energy evaluation belong in MolSysMT.

### Minimizer review and measured controls, 14 December 2026

The public MolSysMT [minimization method](../../molsysmt/molecular_mechanics/potential_energy_minimization.py)
accepts L-BFGS. The OpenMM 8.6.1 [Simulation wrapper](https://github.com/openmm/openmm/blob/b399af4725573963b46d6c1083fdcf7a37615857/wrappers/python/openmm/app/simulation.py#L125-L142)
calls [LocalEnergyMinimizer](https://docs.openmm.org/latest/api-python/generated/openmm.openmm.LocalEnergyMinimizer.html).
The [Reference implementation](https://github.com/openmm/openmm/blob/b399af4725573963b46d6c1083fdcf7a37615857/platforms/reference/src/SimTKReference/ReferenceMinimize.cpp#L151-L199)
and the [common kernel](https://github.com/openmm/openmm/blob/b399af4725573963b46d6c1083fdcf7a37615857/platforms/common/src/CommonMinimizeKernel.cpp#L383)
both implement L-BFGS. Drude SCF relaxes auxiliary Drude particles and
constant-potential conjugate gradients solve for electrode charges. Neither
provides a second general coordinate minimizer. The OpenMMTools
[MCMC](https://github.com/choderalab/openmmtools/blob/f6fe77ad09a1122ffe87e29e5b76a4c2761b5be2/openmmtools/mcmc.py#L305-L338)
and [multistate](https://github.com/choderalab/openmmtools/blob/f6fe77ad09a1122ffe87e29e5b76a4c2761b5be2/openmmtools/multistate/multistatesampler.py#L1350-L1370)
minimization wrappers use the same OpenMM entry point.

Two independent OpenMMTools methods run as OpenMM custom integrators.

- [Adaptive gradient descent](https://github.com/choderalab/openmmtools/blob/f6fe77ad09a1122ffe87e29e5b76a4c2761b5be2/openmmtools/integrators.py#L388-L448)
  tries a displacement along the normalized force. It accepts non-increasing
  energies, doubling the step on acceptance and halving it on rejection.
  The caller supplies a stopping test.
- [FIRE](https://github.com/choderalab/openmmtools/blob/f6fe77ad09a1122ffe87e29e5b76a4c2761b5be2/openmmtools/integrators.py#L2290-L2462)
  ([Bitzek et al., 2006](https://doi.org/10.1103/PhysRevLett.97.170201))
  mixes velocities with the force direction and adapts the time step.
  Start from zero velocities. Its convergence check uses the force norm
  divided by the number of components. Component RMS divides by the square
  root of that count. With four free particles and 12 components of
  20 kJ/mol/nm, the provider compared 5.77 to 10 and set its flag to 12.
  The measured RMS was still 20. This reproduces the November concern on
  `f6fe77ad`. Recheck the provider before changing that conclusion.

The [comparison](../../benchmarks/loop_refinement_panel.py) uses the native
fixed-particle builder, an independent working system per integrator and
the original parameterized model to rescore the returned coordinates.
The provider FIRE tolerance stays at zero. Measure Cartesian RMS over
the mobile components at step zero and every ten requested steps. A
provider halt above tolerance is inconclusive. The [controls](../../devtools/tests/test_loop_refinement_panel.py)
also check a nonmonotone particle map and fixed positions on a harmonic
system. Those checks apply to unconstrained models on Reference only.

The four-group 1VII proposal at seed 711 exposed a second failure mode.
An independent replay reproduced FIRE coordinate digest
`b2eb8269853898ea65f8fc7366360742421950a618761c75bd2c66436cccd786`.
The only pair below 0.001 nm was CG2–HG1 in group 13. Prepared atoms
182 and 595 mapped to particles 203 and 213, separated by
3.47 × 10⁻¹⁸ nm. Exception 1142 has a negative charge product
(−0.08333897 e²) and zero Lennard-Jones epsilon. The attractive Coulomb
term can therefore diverge at coincidence. The full potential reached
−3.34 × 10¹⁸ kJ/mol with a mobile force RMS of 1.03 × 10³⁵ kJ/mol/nm.
The internal flag remained zero. This is a collapsed structure even
though the energy decreased. The starting geometry had eleven close
heavy-atom contacts. No general instability rate follows from this case.

Reproduce the witness in the [panel environment](../development_plan_0_24_0.md#paired-loop-refinements-14-december-2026).
The model's exception inventory is queried on the prepared native axis.

```python
import numpy as np
import molsysmt as msm
from benchmarks import loop_refinement_panel as panel
from benchmarks import tmol_refinement as pilot

native, groups, _, _ = pilot._loop("1vii", 4, 711)
model = msm.third_party.openmm.build_parameterized_system(native, {}, constraints=None)
particles = model["report"]["atom_map"]["output_to_source_atom_indices"]
mobile = np.flatnonzero(native.topology.atoms.group_index.isin(groups))
method, probe, report = next(panel._controls(native, model, particles, mobile))
assert method == "fire"
pairs = msm.structure.get_contacts(
    probe, threshold="0.001 nm", pbc=False, output_type="sorted pairs"
)[0]
pair_report, operation = msm.molecular_mechanics.get_non_bonded_pair_parameters(
    model, pairs, return_recorda=True
)
print(report, pair_report["pairs"])
```

Keep L-BFGS as the supported physical method. For any future integrator
route require an independent finite-force test, a geometry screen, explicit
ownership of velocities, force groups and contexts, and separate constrained
model tests. Capture the actual integrator parameters, provider flag, number
of requested steps and external stopping reason. The public minimizer
and the runtime dependency list remain unchanged.

## Experimental MolSysMT FIRE profile, 2026-12-14

The subsequent implementation adds an opt-in to the public minimizer.
L-BFGS remains the default. The [user guide](../../docs/content/user/tools/molecular_mechanics/local_energy_minimization.md)
documents the limits. This is MolSysMT velocity Verlet with FIRE velocity
mixing, a displacement limit and an energy acceptance check. It uses
OpenMM for forces and energies. The OpenMMTools integrator remains a
separate benchmark and supplies neither steps nor stopping decisions here.

For the two 1VII controls above, use lengths 2 and 4, seed 711 and the
same model and mobile atoms. Run the following check for each length.

```python
result = msm.molecular_mechanics.potential_energy_minimization(
    native, method="FIRE", prepared_model=model, mobile_selection=mobile,
    platform="Reference", max_iterations=1000, return_report=True,
)
print(result["report"]["stop_reason"], result["report"]["force_rms"])
print(pilot._geometry(result["molecular_system"], groups, mobile, ref))
```

Keep the reference returned as the third item of `pilot._loop` in `ref`.
On Linux, Python 3.14 and OpenMM 8.6.1 Reference a second context with
the original masses reproduced both endpoint energies and mobile force
RMS values. All fixed coordinates matched exactly.

| Groups | Attempts | Energy (kJ/mol) | Mobile RMS (kJ/mol/nm) | Geometry |
|---|---:|---:|---:|---|
| 2 | 691 | 2589.248882 | 9.800131 | Pass, zero heavy overlaps |
| 4 | 1000 | 19468.329555 | 40.286441 | Fail, 27 heavy overlaps and one D-like center |

The longer case exhausted its budget and had no pair closer than 0.001 nm.
The finite endpoint still fails geometry. These two checks establish
neither general recovery nor superiority over L-BFGS. The application
retains responsibility for geometry and admission.
