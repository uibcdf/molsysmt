# Ownership review for molecular modelling with learned models

Operational companion to the [census](README.md), 2026-12-15. This is a
MolSysMT assessment for discussion. The platform and suite registries retain
authority over membership.

## Decision for this review

Keep existing homes for the work already requested. A shared model catalogue,
a common executable and the use of a GPU each provide weak reasons to add a
scientific member. The strongest potential gap is **general protein design
when the identity of the protein is itself an output**. No reviewed contract
clearly accepts that whole domain. The evidence currently justifies defining
that boundary before opening a repository.

The [Rosetta Commons comparison](architecture_review.md) checks this division
against actual provider code, existing Praxis and Recorda contracts and the
declared dependencies of the suite.

The distinction is observable even for two copies of the same protein.
Predicting its isolated structure preserves a supplied sequence. Predicting
its homodimer preserves both copies and estimates their association. Sampling
the conformations of that dimer targets a distribution. Proposing a different
sequence changes the candidate's identity. These operations require different
checks even when a single provider implements all four.

## Scope and evidence

The workspace contained 43 Git checkouts including MolSysMT. Both published
registries matched their local files byte for byte. The MolI checkout was
behind its remote, so the platform comparison used the published revision.
The two rosters overlap through the MolSysSuite umbrella, which is a direct
MolI component and governs its own members.

- [MolI registry at 9217ea6](https://git.uibcdf.org/MolI/MolI/src/commit/9217ea61859e09933fef5cfecada3c5c9fe6904d/moli.toml)
  lists six direct components.
- [MolSysSuite registry at e068557](https://git.uibcdf.org/MolI/MolSysSuite/src/commit/e0685579f48ba90cfea17d23f1df297fd62957cc/suite.toml)
  lists 22 members, comprising 12 scientific components, six support
  libraries, three developer tools and one specialist subsystem.
- Fourteen other local repositories support infrastructure, scientific
  resources, testing or subsystem implementation. MolI itself accounts for
  the remaining checkout. Directory placement alone does not confer membership.

The review compared registry names to the sibling directories, inspected
descriptions and project metadata, searched tracked Python, TypeScript and
TOML files for the providers and followed relevant matches to public exports,
adapters and tests. It also reviewed the component scopes, the tickets below
and the local planning and consumer files identified in the census. This
bounds the search. Private notebooks, deployed services and other branches
may provide additional evidence. A new audit should refresh the two rosters,
record published revisions separately from working trees and inspect the
actual calls behind any matches.

## Platform responsibilities

| Direct MolI component | Contribution and boundary |
| --- | --- |
| Sabueso | Reference identity, assertions, discovery and retrieval of deposited predictions with their sources. |
| Praxis | Scientific capabilities, method applicability, protocols, provider binding and comparative methodology. A scientist can also use the owner's API directly. |
| Nextia | Investigation, candidate history, evidence and decisions, including why a candidate was rejected. |
| Recorda | Execution observations and links to durable evidence. A run record alone cannot establish prediction accuracy. |
| Moli agent (`moli-agent`) | Optional assistance across components under the user's authority. |
| MolSysSuite | Modelling operations, member contracts and decisions about adding or extending scientific components. |

[MolI #16](https://git.uibcdf.org/MolI/MolI/issues/16) and
[Praxis #4](https://git.uibcdf.org/MolI/praxis/issues/4) preserve the scope
of the earlier GitHub discussions MolI #84 and Praxis #18. They favour
provider-neutral scientific contracts, a distributed implementation and
Chaperone as an engineering reference. They already call for contrasting a
predictor with a designer through saved or simulated results.
[Praxis #5](https://git.uibcdf.org/MolI/praxis/issues/5) covers comparability.
The historical numbers can refer to different work on Forgejo.

## Scientific members

| MolSysSuite member | Relevant responsibility | Consequence for this census |
| --- | --- | --- |
| MolSysMT | Molecular data, transformations, preparation, correspondence, generic structure and interaction analysis | Natural home for fixed-sequence monomers, local reconstruction and reusable input/output mappings. [#755](https://git.uibcdf.org/MolI/molsysmt/issues/755) is proposed. |
| BindingMT | Association of declared partners, docking, complex prediction and refinement, interfaces and binding endpoints | Includes homomers, heteromers and protein–ligand complexes. [Source at 05deea07](https://git.uibcdf.org/MolI/bindingmt/src/commit/05deea07f60e890d841bd2d46769301f96da4240/bindingmt/template_complex.py) implements template placement. [#55](https://git.uibcdf.org/MolI/bindingmt/issues/55) preserves an earlier Boltz-2 proposal. General sequence generation lies outside the stated scope. |
| LandscapeMT | Conformational distributions, landscape statistics, kinetics and reweighting | Best fit for BioEmu2 ensemble analysis and any separately justified time interpretation. See [LandscapeMT #1](https://git.uibcdf.org/MolI/landscapemt/issues/1) and [suite #129](https://git.uibcdf.org/MolI/MolSysSuite/issues/129). |
| PeptideMT | Peptide generation, redesign, constraints and peptide-specific evaluation | Owns peptide design, including target-directed cases. Its [existing review](https://git.uibcdf.org/MolI/peptidemt/issues/8) and [public surface](https://git.uibcdf.org/MolI/peptidemt/src/commit/f2a0d160b8c7d7b42e03df7ce2535a23f46eab28/src/peptidemt/__init__.py) are the closest precedent for general design. |
| ViableMT | Developability, liabilities and applicability to an assay context | Provides bounded property assessments. Its ADMET-AI implementation concerns small molecules. |
| AlloMT | Allosteric mechanisms and interpretation | Can use structural ensembles with evidence for the allosteric claim. |
| ElastNetMT | Elastic networks, normal modes and flexibility | Can supply an independent physical comparison on compatible molecular axes. |
| MembraneMT | Membrane preparation, permeation and membrane context | Owns membrane-specific assumptions and observables for model assessment. |
| TopoMT | Cavities, pockets and surface topography | Provides spatial observations. BindingMT interprets them in an association question. |
| PharmacophoreMT | Pharmacophore construction and evaluation | Uses structures and chemical evidence for feature-based hypotheses. |
| MolSysViewer | 3D presentation and interaction | Can present candidates, missing values and uncertainty using the owner's mappings. |
| MolSysSketcher | 2D molecular and interaction views | Can show identities and existing provider annotations. |

The registry records responsibilities at different maturities. A downstream
use in this table conveys potential relevance. The individual census entries
identify the narrower implementation evidence.

## Support and other repositories

| Group | Checkouts | Implication |
| --- | --- | --- |
| Suite support | `argdigest`, `depdigest`, `smonitor`, `pyunitwizard`, `ackredit`, `opencastp` | Validate arguments, detect dependencies, report diagnostics, handle units, attribute methods and supply the CASTp numerical kernel respectively. |
| Suite developer tools | `pytest-receptor`, `gh-run-receptor`, `lindelint` | Test reports, CI inspection and interpolation support. |
| Specialist subsystem | `molsys-ai` | Understanding and operating the suite. The scientific owners validate the molecular outputs. |
| Subsystem implementations | `molsys-ai-agent`, `molsys-ai-client`, `molsys-ai-server` | Specialist assistance, service transport and server capabilities. These three repositories illustrate how one member can have several implementations. |
| Infrastructure and operations | `MolI-Infraestructura`, `MolI-git`, `moli-monitor`, `uibcdf-monitor`, `jupyhop` | Computing resources, Git services, monitoring and remote notebook access. |
| Storage | `moli-storage`, `molsyssuite-storage` | Asset cataloguing, access and retention are distinct from the meaning of an output. |
| Experiments | `MolI-sandbox`, `recorda-lab` | Temporary validation and isolated exercises. |
| External code or mirrors | `hydramp`, `py-mmcif` | Existing provider or format code. Follow the consuming component to determine MolI adoption. |

## What PeptideMT can already represent

**Local observation, 2026-12-15.** This data-only check used PeptideMT
`f2a0d160b` on Python 3.14.10. It deliberately tests duplicate inputs,
scope limits and out-of-order provider rows. The scalar describes string
length only. No model, provider or scientific assay ran.

- [InputRecord](https://git.uibcdf.org/MolI/peptidemt/src/commit/f2a0d160b8c7d7b42e03df7ce2535a23f46eab28/src/peptidemt/inputs.py)
  kept all five occurrences through JSON. The original sequence view flagged
  three cases, including the 100-character input, an initial methionine and
  declared chemistry.
- [AssessmentSet](https://git.uibcdf.org/MolI/peptidemt/src/commit/f2a0d160b8c7d7b42e03df7ce2535a23f46eab28/src/peptidemt/assessments.py)
  accepted all five character counts under an independent profile. Tightening
  only that profile's length rule excluded precisely the 100-character case
  at field level. Checking only the global findings would miss that exclusion.
- The evidence favours reusing occurrence, profile and provenance concepts.
  It establishes no molecular validation. In particular, the more specialised
  [round redesign adapter](https://git.uibcdf.org/MolI/peptidemt/src/commit/f2a0d160b8c7d7b42e03df7ce2535a23f46eab28/src/peptidemt/round_redesign.py)
  consumes HydrAMP analogue receipts. Its ability to represent a proposed
  protein sequence with several structures, atom maps and a fixed-position
  contract is unproven. A provider's length limit cannot define a scientific
  boundary between peptides and proteins.

<details>
<summary>Replay with PeptideMT at the cited revision on the Python path</summary>

```python
from dataclasses import replace

import peptidemt as pt

records = pt.prepare_sequences([
    "A" * 99, "A" * 100, "M" + "A" * 98, "A" * 99,
    pt.SequenceRecord("A" * 99, chemistry={"annotation": "synthetic"}),
])
origin = pt.Provenance("synthetic", "no-run", "controlled-fixture")
receipt = pt.ResultSet("inventory", records, (), origin)
saved = pt.ResultSet.from_json(receipt.to_json())
assert saved.inputs == records
assert len({row.token for row in saved.inputs}) == 5
assert [row.issues for row in saved.inputs] == [
    (), ("outside_provisional_length_scope",),
    ("sequence_changing_native_preprocessing",), (),
    ("unassessed_explicit_chemistry",),
]

profile = pt.AssessmentProfile(
    "syntax", (pt.OutputDefinition("length", "n", "Character count"),),
    input_contract={"min_length": 1},
)
run = pt.AssessmentRun(
    "count", "syntax",
    tuple(pt.ProviderRow(r.token, {"n": len(r.proposal.sequence)})
          for r in reversed(records)), origin,
    views={r.token: {"sequence": r.proposal.sequence} for r in records},
)
data = pt.AssessmentSet("probe", records, (profile,), (run,))
again = pt.AssessmentSet.from_json(data.to_json())
assert again.inputs == records and again.runs == (run,)
assert not again.findings
assert {r.token: r.value for r in again.values if r.passes_checks} == {
    r.token: len(r.proposal.sequence) for r in records
}

limited = replace(profile, input_contract={"max_length_exclusive": 100})
control = pt.AssessmentSet("control", records, (limited,), (run,))
assert [(v.token, v.issues) for v in control.values if not v.passes_checks] == [
    ("input-1", ("outside_profile_length_scope",)),
]
```

</details>

**Can a design round verify the molecular correspondence?** A second
[manual round](https://git.uibcdf.org/MolI/peptidemt/src/commit/f2a0d160b8c7d7b42e03df7ce2535a23f46eab28/src/peptidemt/design_round.py)
probe used two occurrences of one synthetic string, each with a different
structure label in its free context. Both survived the round trip. Replacing
the saved assessment invalidated the original selection. A fresh round also
accepted a context containing group index 2 on a declared two-group axis.
This is expected for arbitrary metadata. It demonstrates snapshot integrity
and leaves molecular validation to a tool that understands those fields.
The probe exercised neither a molecular file nor a design engine.

<details>
<summary>Replay the metadata control with the same PeptideMT revision</summary>

```python
import json
import peptidemt as pt

def draft(last):
    rows = pt.prepare_sequences([
        pt.SequenceRecord("A" * 100, context={
            "parent": "p", "structure": key, "group_indices": [0, idx],
            "n_groups": 2,
        }) for key, idx in (("a", 1), ("b", last))
    ])
    data = pt.AssessmentSet("probe", rows, (), ())
    saved = pt.AssessmentSet.from_json(data.to_json())
    assert saved.inputs == rows and len({r.token for r in rows}) == 2
    tokens = [r.token for r in reversed(rows)]
    choice = {"schema": "peptidemt.manual_selection@1",
              "purpose": "Test identity", "selected": tokens,
              "assessment_sha256": pt.review_assessments(data)["assessment_sha256"]}
    requests = [{"token": t, "action": "redesign", "reason": "Test replay"}
                for t in tokens]
    inputs = (data.to_json().encode(), json.dumps(choice).encode(),
              json.dumps(requests).encode())
    record = json.dumps(pt.prepare_manual_round(*inputs)).encode()
    pt.verify_round(*inputs, record)
    return inputs, record

first, original = draft(1)
second, changed = draft(2)
assert first[0] != second[0] and original != changed
try:
    pt.verify_round(second[0], first[1], first[2], original)
except ValueError as error:
    print(str(error))
else:
    raise AssertionError("wrong snapshot accepted")
```

</details>

## When to reconsider a repository

| Alternative | What it would own | Assessment |
| --- | --- | --- |
| Keep the existing distribution | Each scientific member implements the operation it can validate. Praxis composes methods. | Best fit for known-sequence predictions, association, ensembles and peptide work. Identical parsing needs should be reported to MolSysMT. |
| Extend PeptideMT | Reuse its design and evaluation concepts for proteins of broader scope. | Strongest existing candidate if the same representation, constraints and evaluation contracts transfer. Broadening the molecular scope requires its owner's agreement. |
| Extend BindingMT | Generate new identities for association problems. | Conflicts with its current fixed-identity boundary and leaves target-independent design unserved. Keep association assessment reusable. |
| Extend MolSysMT | Add molecular editing and general construction primitives. | A good fit for applying specified substitutions or completing an existing structure. Generating a new identity under design constraints carries a separate scientific obligation. |
| Admit a general protein-design member | A standalone scientific result describing new identities, prescribed and variable regions, optional structures, alternatives, uncertainty and origin. | Reconsider if a concrete target-independent protein task and a target-conditioned task need that shared result beyond the peptide contract. BindingMT and PeptideMT would remain independent consumers or collaborators. |
| Extract a small support library | Proven repeated technical work such as a common provider invocation or receipt reader. | Require evidence of repeated implementation in independent consumers and a compatibility burden that an existing owner cannot remove. Follow Praxis #4. Heavy dependencies alone are insufficient. |

**Test for the next discussion.** Compare two data-only records under
the [Praxis study](https://git.uibcdf.org/MolI/praxis/issues/4).

| Record | What a receiving component must preserve | Ownership question |
| --- | --- | --- |
| One supplied sequence with two alternative structures | Both coordinates, confidence axes, common input identity and separate candidate IDs after reopening | Can the proposed MolSysMT record cover both without inventing a new sequence? |
| A proposed alternative sequence for a supplied fold with two alternative structures | Parent and child IDs, changed and unchanged positions, atom correspondence for each structure, unassessed chemistry, rejected alternatives and their reasons | Can PeptideMT represent this result without peptide-specific assumptions or a provider-specific receipt? |

Consider the second question first without a binding partner, then with a
declared partner. Adding the partner should introduce association evidence
without changing the meaning of sequence ancestry. If every independent
requirement can be met by existing contracts, record those owners. If the
need is specific to a single study, keep the protocol in Praxis. A new
scientific member would need a reusable public result and independent checks
that outlive a single method or campaign.

If those cases expose an independent domain, take its scope, interfaces,
dependencies and validation responsibility to MolSysSuite for admission
before scaffolding. Escalate changes to the platform boundary to MolI.
The [suite guide](../../MOLSYSSUITE_GUIDE.md#component-responsibility-map)
and the [member registry](https://git.uibcdf.org/MolI/MolSysSuite/src/commit/e0685579f48ba90cfea17d23f1df297fd62957cc)
are the starting points. No component was admitted in this review.

## Three ways to organise design

The comparison concerns who stands behind a **new molecular identity**.
All options can use the same external [models and workflow software](design.md#the-proteina-family-and-chaperone).
In each case, MolSysMT supplies molecular data and correspondence tools.
BindingMT can evaluate supplied partners, including the pose delivered
with a proposal. Praxis decides how a study uses those observations.
Recorda can trace execution independently of the candidate records.

| Question | Separate protein design member | Broader PeptideMT | General molecular design member |
| --- | --- | --- | --- |
| What can users ask for? | A protein proposal with independently checked sequence, structural alternatives and constraints, even without a partner. | Peptide and protein proposals through one set of candidate and assessment tools. | A common design operation across molecular classes, with separate checks for each representation. |
| What becomes simpler? | Protein methods can evolve independently. PeptideMT retains its specialised scope and release schedule. | Existing occurrence tracking, review, saved selections and peptide records can stay together. No handoff is needed for a miniprotein. | Several specialists could reuse the same scientific rules for relating a proposal to a parent and identifying preserved parts. |
| What becomes harder? | Two owners could duplicate candidate records, checks and adapters. A miniprotein can need both kinds of evidence. | A broader public remit and distinct molecular validation paths must coexist with published peptide schemas and provider-specific assumptions. | Polymer position maps and small-molecule graph correspondences have different semantics. A common format can silently lose stereochemistry or unsupported constraints. |
| What would justify the cost? | Independent protein use with and without a partner needs the same result, and peptide users can consume it without reciprocal imports. | Both cases can share a checked result while existing peptide records still reopen and peptide-only rules remain local. | A second molecular class needs the same independently testable operation. Shared files, job submission and logging alone provide little evidence. |

**Provisional reading.** Test the PeptideMT extension first on saved data.
For a miniprotein, hold the proposed identity constant and add a binding
partner. The sequence ancestry should stay identical. Verify separately
that an impossible group index fails even in a freshly saved record.
If only the review machinery transfers and protein proposals have an
independent scientific contract, the separate protein member becomes
more attractive. Revisit the general member when a second molecular
class exposes a concrete common check. A single multi-purpose engine
does not settle the division of responsibilities.

## What the composition test changes

**Recommendation for this review.** Use PeptideMT as the first place
to test a broader design result on saved data, subject to agreement on
scope. Leave its current public remit intact. A new repository would have
to justify a new scientific responsibility beyond the work below.

At [PeptideMT f2a0d16](https://git.uibcdf.org/MolI/peptidemt/src/commit/f2a0d160b8c7d7b42e03df7ce2535a23f46eab28/src/peptidemt/assessments.py),
a controlled test used two occurrences of an identical 120-character
string with different origins. Two invented reviews labelled `isolated`
and `partner` returned rows in reverse order. After composition and
reopening, four values, both view labels and both source hashes agreed.
Swapping the origins while keeping the occurrence tokens and strings
unchanged caused composition to fail. This verifies preservation of
declared ancestry. Neither the strings nor the view labels exercised
molecular geometry or a design model.

The same source revision passed 86 tests across `test_assessment_composition`,
`test_design_round_api`, `test_round_assessment`, `test_round_docking` and
`test_round_redesign` in an isolated source export on Linux with Python
3.14.10 and pytest-receptor. These include controlled provider data.
The [pose tests](https://git.uibcdf.org/MolI/peptidemt/src/commit/f2a0d160b8c7d7b42e03df7ce2535a23f46eab28/tests/test_round_docking.py)
substitute the archive reader. The [actual reader](https://git.uibcdf.org/MolI/peptidemt/src/commit/f2a0d160b8c7d7b42e03df7ce2535a23f46eab28/src/peptidemt/round_docking.py)
checks a complete peptide chain on the selected pose. The
[redesign receiver](https://git.uibcdf.org/MolI/peptidemt/src/commit/f2a0d160b8c7d7b42e03df7ce2535a23f46eab28/src/peptidemt/round_redesign.py)
expects a HydrAMP analogue receipt. General validation of a new protein
identity across several structures remains unproven.

| Decision point | Retain or change direction when this happens |
| --- | --- |
| Broader PeptideMT | Reuse its occurrence, assessment and review machinery. Test a saved proposal with two structural samples and an independently permuted atom axis, then add a partner. Require preserved ancestry, separately checked protected positions and an explicit reason for every missing correspondence. Keep peptide-specific rules confined to their stated profiles. |
| Separate protein design member | Prefer this if both partner-free and partner-associated cases need their own reusable protein validation that would distort the peptide contracts. Require an independent user and test that a specialist can consume the same saved result without reciprocal package requirements. |
| General molecular design member | Reopen this option when a second molecular class demonstrates a shared scientific check. For instance, preserving a specified substructure across graph edits differs from preserving positions in a polymer. If only file storage, dispatch and retries overlap, review those as technical services. |

The decisive question is whether the **same checked proposal** can serve
both uses. A miniprotein can have a peptide-specific assessment and a
binding assessment attached to a single origin. Length gives no reliable
repository boundary. The scientific contract should remain meaningful
even if the implementation changes from a learned model to a classical
method.

Related investigations are [PeptideMT #8](https://git.uibcdf.org/MolI/peptidemt/issues/8),
[Praxis #5](https://git.uibcdf.org/MolI/praxis/issues/5) and
[Nextia #3](https://git.uibcdf.org/MolI/nextia/issues/3). The
[1VII example](continuity.md) shows why intact metadata alone cannot
prove a molecular correspondence.

<details>
<summary>Repeat the controlled composition check with the cited PeptideMT source</summary>

```python
from hashlib import sha256
import peptidemt as pt

rows = pt.prepare_sequences([
    pt.SequenceRecord("A" * 120, context={"origin": key}) for key in ("alpha", "beta")
])
profile = pt.AssessmentProfile(
    "syntax", (pt.OutputDefinition("count", "n", "Character count"),),
    input_contract={"min_length": 1},
)

def sample(label, pool, context):
    run = pt.AssessmentRun(
        label, "syntax",
        tuple(pt.ProviderRow(r.token, {"n": len(r.proposal.sequence)}) for r in reversed(pool)),
        pt.Provenance("invented", "offline", "controlled-fixture"),
        views={r.token: {"sequence": r.proposal.sequence} for r in pool},
        details={"view": context},
    )
    return pt.AssessmentSet(label, pool, (profile,), (run,))

base = sample("one", rows, "isolated")
extra = sample("two", rows, "partner")
output = pt.compose_assessments([(base, ["one"]), (extra, ["two"])], snapshot_id="both")
again = pt.AssessmentSet.from_json(output.to_json())
assert again.inputs == rows
assert len([v for v in again.values if v.passes_checks]) == 4
assert [r.details["view"] for r in again.runs] == ["isolated", "partner"]
assert [o["assessment_sha256"] for o in again.details["composition"]] == [
    sha256(s.to_json().encode()).hexdigest() for s in (base, extra)
]
swapped = pt.prepare_sequences([r.proposal for r in reversed(rows)])
assert all(a.token == b.token and a.proposal.sequence == b.proposal.sequence
           for a, b in zip(rows, swapped))
try:
    pt.compose_assessments([(base, ["one"]), (sample("two", swapped, "partner"), ["two"])],
                           snapshot_id="wrong")
except ValueError as e:
    assert "different ordered candidate pools" in str(e)
else:
    raise AssertionError("Swapped ancestry went unnoticed")
print("2 occurrences, 2 views, 4 checked values, 2 hashes, swapped origins rejected")
```

</details>
