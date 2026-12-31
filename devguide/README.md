# MolSysMT Developer Guide

[Issue tracking](ISSUE_TRACKING.md) records the internal tracker,
GitHub issue mappings and recovery status.

`devguide/` contains the maintained engineering and scientific-development
contract for MolSysMT. It is not a session log and it is not a claim that every
described capability is implemented.

## How to interpret this directory

Documents have one of four roles:

1. **Normative** documents define current invariants, interfaces, or policies.
2. **Operational** documents describe maintained development and validation
   workflows.
3. **Pending** documents record unresolved bugs or proposals. They are not part
   of the implemented contract.
4. **Archived** documents preserve dated assessments and release planning. They
   provide historical context only.

When documents disagree, use this order of authority:

1. repository-wide and local `AGENTS.md` instructions;
2. current code plus executable tests;
3. normative documents listed below;
4. operational documents;
5. pending and archived material.

An implementation-status statement is trustworthy only when it points to code,
tests, or reproducible validation evidence. Dated benchmark numbers are
observations from a particular environment, not timeless performance guarantees.

See [DOCUMENT_POLICY.md](DOCUMENT_POLICY.md) for maintenance and status rules.

## Start here

Start with the [engineering handoff](release_1_0_status.md#resume-from-here)
and the [active milestones](pending_proposals/release_1_0_execution_plan.md#engineering-milestones-on-31-december-2026).
Editorial work is paused at **Tools → Basic → Convert → Multiple items into one**.
The final MolSysMT and MolSysViewer pair is also paused.
Use the [pre-1.0 consolidation phase](pending_proposals/release_1_0_execution_plan.md#architectural-simplification-and-consolidation)
to decide which implementations to share and which direct paths to keep.
The [20 December checkpoint](development_plan_0_24_0.md#resume-on-20-december-2026)
retains the earlier regression results and solvated comparison.

For implementation details see [native partition energies](development_plan_0_24_0.md#counting-particle-pairs-in-native-partitions),
[nonbonded selections and virtual sites](development_plan_0_24_0.md#assigning-virtual-sites-to-nonbonded-selections),
[native potential measurements](development_plan_0_24_0.md#evaluating-explicit-native-potentials),
[SMIRNOFF solutes and water](development_plan_0_24_0.md#combining-smirnoff-solutes-and-water),
[SMIRNOFF water sites](development_plan_0_24_0.md#transferring-smirnoff-water-sites),
[SMIRNOFF distance constraints](development_plan_0_24_0.md#transferring-smirnoff-distance-constraints),
[mapped Interchange transfer](development_plan_0_24_0.md#mapping-an-interchange-potential)
and the [19 December handoff](development_plan_0_24_0.md#resume-on-19-december-2026).
For earlier work see [PSF assignments and metadata](development_plan_0_24_0.md#checking-psf-assignments-and-metadata),
[reopening ParmEd files](development_plan_0_24_0.md#reopening-parmed-files),
[ParmEd structural projections](development_plan_0_24_0.md#checking-parmed-structural-projections),
[intermediate conversion losses](development_plan_0_24_0.md#checking-intermediate-conversion-losses),
[the OpenFF route comparison](development_plan_0_24_0.md#comparing-openff-export-routes),
[OpenFF atom assignments](development_plan_0_24_0.md#reading-openff-atom-assignments),
[the ParmEd Structure export](development_plan_0_24_0.md#exporting-a-native-potential-to-parmed),
[the periodic AMBER source checks](development_plan_0_24_0.md#keeping-the-same-prmtop-during-solvation),
[the native to ParmEd checks](development_plan_0_24_0.md#testing-native-transfer-to-parmed),
[the AMBER pair checks](development_plan_0_24_0.md#checking-amber-pair-precision),
[explicit AMBER import through ParmEd](development_plan_0_24_0.md#importing-amber-particles-with-parmed),
[mapping AMBER particles to a chemical state](development_plan_0_24_0.md#mapping-amber-particles-to-a-chemical-state),
[peptide planes in construction and repair](development_plan_0_24_0.md#building-and-repairing-peptide-planes),
[the direct AMBER reader](development_plan_0_24_0.md#reading-amberparm-parameters-directly),
[the ParmEd comparison](development_plan_0_24_0.md#comparing-ff14sb-with-parmed),
[peptide construction](development_plan_0_24_0.md#placing-the-amide-nitrogen),
[the original water atoms](development_plan_0_24_0.md#keeping-the-original-water-atoms),
[virtual site transfer](development_plan_0_24_0.md#transferring-mapped-virtual-sites),
[distance constraint transfer](development_plan_0_24_0.md#transferring-distance-constraints),
the [AceAlaNme potential transfer](development_plan_0_24_0.md#transferring-the-acealanme-potential),
[OpenMM trajectory output](development_plan_0_24_0.md#writing-openmm-trajectories),
[complementary mechanical inputs](development_plan_0_24_0.md#complementary-mechanical-inputs),
[parameterization on demand](development_plan_0_24_0.md#parameterizing-on-demand),
the [mechanics integrity review](development_plan_0_24_0.md#mechanics-integrity-and-next-checks)
and the [17 December handoff](development_plan_0_24_0.md#resume-on-17-december-2026).
Use the isolated replay for the historical baseline and the
[development regression](development_plan_0_24_0.md#repeating-the-mechanics-regression)
to check the revised code. For the current engine boundary and consumer
checks, see [mapped AMBER operations in OpenMM](development_plan_0_24_0.md#mapped-amber-operations-in-openmm).
The [MolSysMT 0.26.0 source tag](https://git.uibcdf.org/MolI/molsysmt/src/tag/0.26.0)
fixes the code and examples for the documentation review.
Check the [shared inventory](shared_development_data.md#checking-the-complete-inventory)
before repeating a data-dependent campaign.

For the deferred 1.0 coordination, the
[execution ledger](release_1_0_status.md#resume-from-here) retains its
decision history and handoff.

- Find the reviewed source SHAs, provisional builds and proposed dispatch
  refs in the [candidate-input packet](pre_1_0_contract_closeout.md#molsysviewer-confirmation).
- Find and verify large inputs kept outside Git in the
  [shared development data guide](shared_development_data.md).
- Plan and retire disposable environments, builds and caches with the
  [resource lifecycle guide](local_resource_lifecycle.md).
- Check whether a new finding belongs in 1.0 against the
  [frozen scope](release_1_0_scope.md).
- Verify the required checks and the conditions for Diego's review in the
  [exact-commit release gate](release_gate.md) and
  [technical handoff plan](technical_handoff_for_1_0_documentation_review.md).

The [Python 3.14 paired-support checkpoint](python_3_14_checkpoint.md)
preserves the earlier published pair and development baseline. For
MolSysViewer-owned Qt and user-workflow gates, see `uibcdf/molsysviewer#109`,
`uibcdf/molsysviewer#112` and `uibcdf/molsysviewer#315`.

For the correction sequence following the 6 November review, use the
[pre-1.0 robustness audit and action plan](pre_1_0_robustness_audit_20261106.md).
It retains the dated findings and tracks bounded work under #334; candidate
selection and release qualification remain in the execution ledger.

Read these documents in order when first working on MolSysMT:

1. [Core specification](CORE_SPECIFICATION.md) — native model, hierarchy, and
   package boundaries.
2. [Public API surface](api_surface.md) — stability classification and public
   contract.
3. [Interfaces](INTERFACES.md) — form-agnostic behavior and I/O boundaries.
4. [Forms and conversions](forms_and_conversions.md) — adapter and conversion
   semantics.
5. [Testing strategy](testing_strategy.md) — evidence required for a supported
   claim.
6. [Scientific validation](scientific_validation.md) — independent evidence,
   conventions, and tolerance governance.
7. [Diagnostics](DIAGNOSTICS.md) and [error policy](error_policy.md) — failure
   and observability behavior.
8. [Performance and JIT](performance_and_jit.md) and
   [scalability](SCALABILITY.md) — trusted kernels and heavy trajectories.

## Maintained normative documents

### Architecture and data model

- [CORE_SPECIFICATION.md](CORE_SPECIFICATION.md)
- [ALGORITHMS.md](ALGORITHMS.md)
- [INTERFACES.md](INTERFACES.md)
- [api_surface.md](api_surface.md)
- [BUILDER_API.md](BUILDER_API.md)
- [BUILD_ECOSYSTEM.md](BUILD_ECOSYSTEM.md)
- [declarative_serialization_forms.md](declarative_serialization_forms.md)
- [h5msm_format.md](h5msm_format.md)
- [forms_and_conversions.md](forms_and_conversions.md)
- [native_binding_site_membership_contract.md](native_binding_site_membership_contract.md)
  — checked molecular membership/maps offered to BindingMT and caller preconditions.
- [form_adapter_implementation.md](form_adapter_implementation.md)

### Scientific construction and analysis

- [physchem_query_contract.md](physchem_query_contract.md) — tabulated property axes, selection syntax and output contracts.
- [scientific_validation.md](scientific_validation.md)
- [scientific_evidence_matrix.md](scientific_evidence_matrix.md) — generated
  status view backed by the executable Scientific Truth evidence registry.
- [structure_preparation_pipeline.md](structure_preparation_pipeline.md)
- [chemical_group_database_generation.md](chemical_group_database_generation.md)
  — explicit CCD/RTP/JSON inputs, reader schemas and regeneration provenance.
- [performance_and_jit.md](performance_and_jit.md)
- [rust_kernel_optimization_guide.md](rust_kernel_optimization_guide.md) — the
  measured method for optimising the Rust kernels, including what was tried and
  did not work, and why the wheel stays a portable baseline build.
- [SCALABILITY.md](SCALABILITY.md)
- [gpu_acceleration.md](gpu_acceleration.md) — design and capability map; each
  backend claim must still be confirmed by its tests.

### Reliability and governance

- [testing_strategy.md](testing_strategy.md)
- [testing_form_adapters.md](testing_form_adapters.md)
- [parallel_test_warning_counts.md](parallel_test_warning_counts.md)
- [devtools_and_ci.md](devtools_and_ci.md)
- [DIAGNOSTICS.md](DIAGNOSTICS.md)
- [error_policy.md](error_policy.md)
- [Recorda execution provenance](recorda_provenance.md) — capture boundaries,
  scientific evidence, optional operation records and validation.
- [deprecation_policy.md](deprecation_policy.md)
- [digestion_and_dependencies.md](digestion_and_dependencies.md)
- [dependency_contract_audit.md](dependency_contract_audit.md) — authoritative
  runtime floors, secondary-route audit, and the dependency-change procedure.
- [support_tier_protocol.md](support_tier_protocol.md)
- [support_tiers.ipynb](support_tiers.ipynb) — executable report, not a second
  tier registry.

### Documentation, education, and visualization

- [documentation_sync.md](documentation_sync.md)
- [notebook_compilation_and_visualization.md](notebook_compilation_and_visualization.md) — normative specification for notebook pre-execution, timestamp tracking, and MolSysViewer integration.
- [course_structure.md](course_structure.md)
- [viewers_and_visualization.md](viewers_and_visualization.md)
- [Native MolSysViewer integration](molsysviewer_addon.md)
- [Receiving the independent chemical domains](chemical_states_migration.md) — unreleased source-cutover guidance for clients; installed qualification remains separate.

### Strategy and measurements

- [Scientific model census](scientific_models/README.md) — provider roles,
  use in MolI, evidence, constraints and repository ownership.
- [competitive_landscape_and_vision.md](competitive_landscape_and_vision.md)
- [roadmap.md](roadmap.md)
- [benchmarking/README.md](benchmarking/README.md)
- [stabilization_handoff_2026-09-19.md](stabilization_handoff_2026-09-19.md) — dated
  operational ordering of the active installability, CI, form-contract and Ruff work;
  the linked issues remain authoritative for state.

### Release operations

- [Python 3.14 paired-support checkpoint](python_3_14_checkpoint.md) — dated
  evidence, missing gates, and the next handoff for MolSysMT, MolSysViewer,
  and their Qt-family dependency stack.
- [release_1_0_status.md](release_1_0_status.md) — live phase/stage status and
  evidence ledger for the remaining 1.0 work.
- [pre_1_0_contract_closeout.md](pre_1_0_contract_closeout.md) — owner returns,
  exact candidate inputs and installed-pair evidence requirements.
- [release_1_0_scope.md](release_1_0_scope.md) — accepted feature freeze, finite
  stabilization queue and preserved post-1.0 issues.
- [technical_handoff_for_1_0_documentation_review.md](technical_handoff_for_1_0_documentation_review.md)
  — accepted destination, finite work order and criteria for leaving only the
  maintainer's documentation review before the final release decision.
- [release_gate.md](release_gate.md) — exact-commit checklist required before
  tagging.
- [release_and_citation.md](release_and_citation.md) — GitHub Release, Zenodo,
  concept/version DOI, citation metadata, and post-release verification contract.
- [release_1_0_execution_plan.md](pending_proposals/release_1_0_execution_plan.md)
  — accepted ordering, weights, exit gates, and stop conditions.

Strategic documents describe direction. They do not override the API, testing,
dependency, or scientific contracts above.

## Work queues

[reporting_protocol.md](reporting_protocol.md) governs how an entry enters these
queues, how it is tracked on the issue board, and how it closes. Every entry carries
front matter that the validator checks and the queue indexes are generated from.

- [Pending bugs](pending_bugs/README.md) contain reproduced or suspected defects.
- [Pending proposals](pending_proposals/README.md) contain ideas awaiting a
  decision or implementation.
- [Documentation bugs](pending_bugs/docs/README.md) and
  [documentation proposals](pending_proposals/docs/README.md) contain the same two
  kinds of entry for work whose deliverable is user-facing documentation rather
  than code.
- [Archived material](archive/README.md) contains dated audits, assessments, and
  release checkpoints.
- [Library engineering and scientific audit — 4 November 2026](archive/assessments/library_engineering_and_scientific_audit_20261104.md)
  preserves a dated review of architecture, scientific evidence and improvement
  priorities; it is not the live implementation or release-status ledger.

Moving a document into a pending or archived directory changes its documentary
status; it does not close a bug, accept a proposal, or certify an implementation.

## Essential external guides

The repository root contains required integration guidance that complements this
directory:

- [`SMONITOR_GUIDE.md`](../SMONITOR_GUIDE.md)
- [`ARGDIGEST_GUIDE.md`](../ARGDIGEST_GUIDE.md)
- [`PYUNITWIZARD_GUIDE.md`](../PYUNITWIZARD_GUIDE.md)
- [`DEPDIGEST_GUIDE.md`](../DEPDIGEST_GUIDE.md)

## Maintenance check

Run the developer-guide validator after changing this directory:

```bash
python devtools/scripts/validate_devguide.py
```

The validator checks local Markdown targets, forbidden machine-specific links,
and references to retired document names. It does not prove that scientific or
implementation claims are true; those require tests and reproducible evidence.
