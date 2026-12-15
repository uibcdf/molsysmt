# MolI readiness for an investigation

Operational assessment from MolSysMT, 2026-12-15. This review asks what a
second scientist can recover, check and repeat. The
[platform architecture](https://git.uibcdf.org/MolI/MolI/src/commit/9217ea61859e09933fef5cfecada3c5c9fe6904d/architecture_1.0/DECISIONS.md)
and the [responsibility map](https://git.uibcdf.org/MolI/MolI/src/commit/9217ea61859e09933fef5cfecada3c5c9fe6904d/devguide/governance/component_responsibilities.md)
remain authoritative. These observations inform the [ProteinMT discussion](protein.md)
and confer no component or release approval.

**Assessment.** The existing division of responsibilities can accommodate
a protein inference specialist. The larger deficit is preserving the
reason a scientist accepted, challenged or superseded a conclusion when
the inputs, method or available evidence change. A repeatable calculation
can still support a mistaken conclusion.

## What was checked

The six direct components were compared with their Forgejo main revisions.
The central working tree lagged its remote and had a local recipe edit.
The central checks used an isolated export of the published revision.
The two scientific examples used Linux, Python 3.14.10, local source and
a single CPU thread per numerical library. Python socket connections were
blocked during those examples.

| Check | Observation | Limit |
| --- | --- | --- |
| [MolI 9217ea6](https://git.uibcdf.org/MolI/MolI/src/commit/9217ea61859e09933fef5cfecada3c5c9fe6904d) | Governance validation passed. All six components passed the core repository check, with the delegated option for MolSysSuite. All 107 tests under `tests/` passed. | These checks cover administrative rules and tooling. |
| [Sabueso to Recorda](https://git.uibcdf.org/MolI/MolI/src/commit/9217ea61859e09933fef5cfecada3c5c9fe6904d/examples/sabueso_recorda/README.md) | All 19 receiving tests passed with Sabueso `04020cce`, Recorda `90017534` and [Ackredit a95a95b](https://git.uibcdf.org/MolI/ackredit/src/commit/a95a95beece69748e1d5c5d936a7d4e58a1e786a). Coverage includes original bytes, attribution, missing files and altered artifacts. | Receiving an artifact leaves interpretation and authorization open. |
| [Two-process 1VII check](continuity.md#execution-and-replay-control) | Both valid RMSD measurements reopened and replayed exactly. New attempts pointed to their originals. The example accepted two swapped coordinate rows with the original map and reported 0.09005 nm after fitting a rigid translation. | [Praxis #26](https://git.uibcdf.org/MolI/praxis/issues/26) concerns the example's prerequisite. A complete recording can preserve an invalid comparison. |
| [MolSysSuite e068557](https://git.uibcdf.org/MolI/MolSysSuite/src/commit/e0685579f48ba90cfea17d23f1df297fd62957cc/suite.toml) | Of 12 scientific members, MolSysMT and MolSysViewer are classified as stabilizing and ten as incubating. | Maturity is a registry classification. Each operation needs evidence for its own inputs, units, engine and intended use. |
| [Nextia 27acab5](https://git.uibcdf.org/MolI/nextia/src/commit/27acab5c44390babaf454ffa4c51d382e675c7d4/NEXT_STEPS.md) and [Moli 1836dea](https://git.uibcdf.org/MolI/moli-agent/src/commit/1836dead6fc7b073f0eacca9c851c952260aaf09/README.md) | Both main trees define scope and governance. Nextia explicitly paused implementation pending a concrete project. | The reviewed trees provide no executable project history or platform agent. Direct use by scientists is part of the architecture. |

Use the central validator and component checker from the cited revision,
then run the two pytest selections separately with `--receptor=llm`. For
`examples/sabueso_recorda/tests`, point `SABUESO_CHECKOUT` at the pinned
[Sabueso tree](https://git.uibcdf.org/MolI/sabueso/src/commit/04020cce055e8fe542cd55623f862641e193b8db)
including its public fixtures. Check that Sabueso, Recorda and Ackredit
import from the selected sources. This is a source comparison in an
existing environment. No full suite of every member was run.

## What a project still needs

[MolI's twelve stress cases](https://git.uibcdf.org/MolI/MolI/src/commit/9217ea61859e09933fef5cfecada3c5c9fe6904d/architecture_1.0/APPENDIX_OPERATIONAL_EPISTEMIC_STRESS_TESTS.md)
are conceptual tests. Use them to choose executable controls. The following
order reflects the risk of silently accepting the wrong conclusion.

1. **Check the inputs behind the result.** For the 1VII comparison,
   validate the ordered map against the actual source rows before running.
   Preserve the reference, units and measurement convention. A changed
   source and a missing source need distinct outcomes. Retain the original
   history in both cases.
2. **Recover a decision without rerunning a method.** In
   [Nextia #1](https://git.uibcdf.org/MolI/nextia/issues/1), start with the
   [two proposed journeys](https://git.uibcdf.org/MolI/nextia/src/commit/27acab5c44390babaf454ffa4c51d382e675c7d4/devguide/INITIAL_SLICE.md).
   Include a manual observation with no computation. For the second,
   preserve the question, observations, evidence for and against, actor,
   decision and rationale. A later correction should supersede the decision
   without erasing the earlier view. Reject dangling local links. Show
   historical external references even when currently unavailable.
3. **Distinguish execution, evidence and authority.** For
   [MolI #7](https://git.uibcdf.org/MolI/MolI/issues/7), reopen a project
   elsewhere. Independently report whether its history is readable, its
   source and journal resolve, the method is runnable, the evidence remains
   adequate and another run is authorized. Use [Sabueso references](https://git.uibcdf.org/MolI/MolI/issues/1)
   and [Recorda operations](https://git.uibcdf.org/MolI/MolI/issues/101).
   Keep partial, failed and inconclusive attempts distinguishable. Retry
   without overwriting the original attempt.
4. **Demonstrate learning.** Add one conflicting measurement from a
   fictional assay with conditions, a control, uncertainty and a result
   below a detection limit. Verify that a reviewer can revise a decision
   without equating missing data with zero. Separately demonstrate curated
   transfer of a finding to Sabueso or a validated method to Praxis under
   the [learning loop](https://git.uibcdf.org/MolI/MolI/src/commit/9217ea61859e09933fef5cfecada3c5c9fe6904d/architecture_1.0/LEARNING_LOOP.md).
   A successful run alone supplies no promotion or publication authority.

A real case now exists in the review history of [Praxis #20](https://git.uibcdf.org/MolI/praxis/issues/20).
Use the private study to identify what scientists needed to reconstruct.
For a shared regression, reproduce the decision pattern with fictional
data. Keep the historical and revised assessments, including an attempt
that computes successfully but fails an independent check. This tests
Nextia's purpose without moving project content into platform fixtures.

## Reproduction across installations

**Local observation.** The [development manager](https://git.uibcdf.org/MolI/MolI/src/commit/9217ea61859e09933fef5cfecada3c5c9fe6904d/devtools/scripts/manage_moli_editables.py)
accepted 54 required internal dependencies across 19 selected clones.
The separate installed-metadata inspection from a neutral directory
found all 19 editable sources. Seventeen version labels differed from
the current checkouts and two dependency declarations differed. Editable
sources can advance after installation. These counts describe one working
environment. No import failure can be inferred from a version difference alone.

In the MolSysMT checkout, ignored `egg-info` took precedence for
`importlib.metadata`. From another directory the same Python package file
reported the same runtime version but distribution discovery used the
installed metadata. See the [local diagnostic](../molsysviewer_addon.md#development-metadata-receiving).
Record the imported source, revision, local changes, native artifact and
installed metadata separately. Test a clean installation before relying
on an editable run as a distribution guarantee.

The same environment had Conda's `openff-toolkit-base` 0.19.1. Python's
`pip check` reported four missing requirements of `openff-toolkit` while the
[selected conversion test](../../devtools/tests/test_audit_native_conversion_routes.py)
`test_chemical_bridges_check_charges_graph_and_parent_labels` passed.
This supports the specific conversion route. The wider dependency report
remains unresolved. [MolI #103](https://git.uibcdf.org/MolI/MolI/issues/103)
defines the requested base profile.

The [production profile](https://git.uibcdf.org/MolI/MolI/src/commit/9217ea61859e09933fef5cfecada3c5c9fe6904d/devtools/conda-envs/README.md)
covers a smaller set of published artifacts. [MolI #56](https://git.uibcdf.org/MolI/MolI/issues/56)
tracks that distinction. The [suite dependency review](architecture_review.md)
also identified discrepancies in the registry and joint qualification
needs. A new protein package would add a separate receiving obligation.

## What to qualify across the platform

Use a small set of studies to exercise boundaries shared by multiple
methods. Include a structural comparison, a non-protein case and an
observation originating outside a calculation. For each, report the
applicable cases, failures, unassessed cases, uncertainty and independent
reference. Keep a separate test set for the intended domain. A successful
file round trip measures interoperability. Predictive performance requires
different evidence.

Start with [Praxis's existing benchmark and audit operations](https://git.uibcdf.org/MolI/praxis/src/commit/34f6c23ef485d294a06fc2aaba0aa5e8609cad85/src/praxis/__init__.py)
when reviewing [MolI #23](https://git.uibcdf.org/MolI/MolI/issues/23).
Before scaling a workflow under [MolI #25](https://git.uibcdf.org/MolI/MolI/issues/25),
demonstrate recovery after interrupting one task, preserve the cost and
partial results of both attempts and enforce the project's data access
rules on export. This review did not test a scheduler, a laboratory
integration, access enforcement or an autonomous agent.

## Implication for ProteinMT

Keep the proposed scientific scope. A small [protein control](protein.md#what-would-change-the-recommendation)
can exercise the same handoff with different evidence for the same sequence.
First demonstrate that a consumer can explain a retained conclusion, its
limits and a later revision. This is a prioritization recommendation. It
does not make Nextia, an agent or an additional service a dependency of
a standalone scientific tool.

## Where the findings are tracked

The following links record the handoffs from this review on 2026-12-15.
The owning issues carry current status. Filing a study leaves the decision
to its owner.

| Question to resolve | Owning issue or review comment |
| --- | --- |
| Will a comparison reject source rows that disagree with the declared mapping? | [Praxis #26](https://git.uibcdf.org/MolI/praxis/issues/26#issuecomment-15505) |
| Can a scientist inspect the earlier decision after a correction? | [Nextia #1](https://git.uibcdf.org/MolI/nextia/issues/1#issuecomment-15509) |
| Which records remain available, which methods can run and who may authorize a new run? | [MolI #7](https://git.uibcdf.org/MolI/MolI/issues/7#issuecomment-15506) |
| How should independent measurements, missing data and detection limits enter a decision? | [MolI #105](https://git.uibcdf.org/MolI/MolI/issues/105) |
| Can a finding enter Sabueso independently of a method review in Praxis? | [MolI #3](https://git.uibcdf.org/MolI/MolI/issues/3#issuecomment-15539) and [MolI #106](https://git.uibcdf.org/MolI/MolI/issues/106) |
| What scientific evidence supports each operation and its intended use? | [MolSysSuite #144](https://git.uibcdf.org/MolI/MolSysSuite/issues/144) and [MolI #23](https://git.uibcdf.org/MolI/MolI/issues/23#issuecomment-15552) |
| How can interrupted work resume with its costs, partial results and permissions intact? | [MolI #25](https://git.uibcdf.org/MolI/MolI/issues/25#issuecomment-15555) |
| Can a person decline an agent proposal and verify that nothing ran? | [Moli agent #4](https://git.uibcdf.org/MolI/moli-agent/issues/4) and [MolI #15](https://git.uibcdf.org/MolI/MolI/issues/15#issuecomment-15542) |
| Do the selected clones, installed distributions and imported providers agree? | [MolI #56](https://git.uibcdf.org/MolI/MolI/issues/56#issuecomment-15511) and [MolI #103](https://git.uibcdf.org/MolI/MolI/issues/103#issuecomment-15559) |
| What would justify a protein specialist or other shared infrastructure? | [MolSysSuite #145](https://git.uibcdf.org/MolI/MolSysSuite/issues/145) and [MolI #16](https://git.uibcdf.org/MolI/MolI/issues/16#issuecomment-15546) |
