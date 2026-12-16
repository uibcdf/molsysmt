# Ownership review for molecular modelling with learned models

Operational companion to the [census](README.md), 2026-12-15. This is a
MolSysMT assessment for discussion. The platform and suite registries retain
authority over membership.

## Decision for this review

Keep existing homes for the work already requested. A shared model catalogue,
a common executable and the use of a GPU each provide weak reasons to add a
scientific member. The initial design review identified a gap when the
protein's identity is itself an output. The [protein inference review](protein.md)
found a second gap for supplied sequences, independent of design. Use
**ProteinMT** as the working name for the combined scope and
**ProteinDesignMT** for the narrower option. Both remain under discussion.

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
| MolSysMT | Molecular data, transformations, preparation, correspondence, generic structure and interaction analysis | Local reconstruction, reusable mappings and the experimental [#755](https://git.uibcdf.org/MolI/molsysmt/issues/755) archive reader. Full-chain inference is under [separate review](architecture_review.md#structural-prediction-and-assessment). |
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
| Extend PeptideMT | Reuse its design and evaluation concepts for proteins of broader scope. | The composition test supports reusing assessment records. Keep the peptide scope while general protein validation remains unresolved. |
| Extend BindingMT | Generate new identities for association problems. | Conflicts with its current fixed-identity boundary and leaves target-independent design unserved. Keep association assessment reusable. |
| Extend MolSysMT | Add molecular editing and general construction primitives. | A good fit for applying specified substitutions or completing an existing structure. Generating a new identity under design constraints carries a separate scientific obligation. |
| Admit a general protein-design member | A standalone scientific result describing new identities, prescribed and variable regions, optional structures, alternatives, uncertainty and origin. | Reconsider if a concrete target-independent protein task and a target-conditioned task need that shared result beyond the peptide contract. BindingMT and PeptideMT would remain independent consumers or collaborators. |
| Extract a small support library | Proven repeated technical work such as a common provider invocation or receipt reader. | Require evidence of repeated implementation in independent consumers and a compatibility burden that an existing owner cannot remove. Follow Praxis #4. Heavy dependencies alone are insufficient. |

**Test for the next discussion.** Compare two data-only records under
the [Praxis study](https://git.uibcdf.org/MolI/praxis/issues/4).

| Record | What a receiving component must preserve | Ownership question |
| --- | --- | --- |
| One supplied sequence with two alternative structures | Both coordinates, confidence axes, common input identity and separate candidate IDs after reopening | Can the proposed MolSysMT record cover both without inventing a new sequence? |
| A proposed alternative sequence for a supplied fold with two alternative structures | Parent and child IDs, changed and unchanged positions, atom correspondence for each structure, unassessed chemistry, rejected alternatives and their reasons | Which checks belong to the protein design provider and what evidence can other specialists reuse? |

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

The [PeptideMT architecture review](https://git.uibcdf.org/MolI/peptidemt/src/commit/f2a0d160b8c7d7b42e03df7ce2535a23f46eab28/devguide/scientific_model_integration_architecture_review_2026_11_11.md)
places peptide binder design in PeptideMT and leaves general protein design
open. Keep the name **PeptideMT** in all three options. Its
[scientific scope](https://git.uibcdf.org/MolI/peptidemt/src/commit/f2a0d160b8c7d7b42e03df7ce2535a23f46eab28/devguide/vision_scope.md)
allows two independent questions. A user can request a peptide binder for a
target without requiring any additional activity. A user can also request
a functional prediction from a supplied peptide sequence using machine
learning without specifying a binding target. A future filter combining
both requirements should keep separate evidence for each. An unassessed
function remains unknown.

| Proposed addition | Benefit | Cost or ambiguity | Evidence that would justify it |
| --- | --- | --- | --- |
| One protein specialist | Users have one place to request a new or redesigned protein, with or without a partner. Protein validation can evolve independently of peptide rules. | Candidate records and provider adapters could be duplicated. A miniprotein may need assessments from both specialists. | Two independent uses need the same checked protein proposal. One use works without a partner. Another component can read the result independently. |
| One general design member, DesignMT | A single scientific operation could serve several classes of molecules. Specialists could delegate that operation while retaining their domain decisions. | Polymer positions and molecular graph edits carry different meanings. A shared format risks losing constraints. The name also suggests experimental or protocol design. | Demonstrate a common check across molecular classes, such as verifying which parts of a parent were preserved, with the same meaning and failure conditions. |
| Both a protein specialist and a general design member | A reusable operation could evolve separately from protein-specific interpretation and validation. | Two new interfaces, dependency contracts and release cycles. Users could encounter three entry points for a peptide proposal. | Both results have independent users and scientific tests. PeptideMT and the protein specialist can call the general operation without reverse dependencies or forwarding the same request twice. |

### Choosing a name

**ProteinDesignMT** describes the narrower responsibility of proposing
and checking a protein identity. It covers
new proposals and redesign, including cases without a target. It leaves
specified molecular edits with MolSysMT. The [prediction review](architecture_review.md#structural-prediction-and-assessment)
considers who generates structures for supplied identities. [BindingMT](https://git.uibcdf.org/MolI/bindingmt/src/commit/05deea07f60e890d841bd2d46769301f96da4240/devguide/SCIENTIFIC_SCOPE.md)
assesses association once the partners are specified. A single
[external model](design.md#the-proteina-family-and-chaperone) can contribute
to several of these operations.

**ProteinMT** is the preferred name if the remit also includes functional
inference and property predictions on supplied proteins. The
[1S3P and ProteinGym checks](protein.md#two-predictions-for-one-protein)
give examples that remain useful after removing all design operations.
State the [division of responsibilities](protein.md#which-question-belongs-where)
explicitly so that users can find structure, binding and ensemble analysis
in their existing components.

**MolecularDesignMT** would make the molecular scope of DesignMT explicit
if the cross-class case succeeds. A shared runner, model catalogue or
execution record alone would justify neither name. These are working
names for discussion ahead of [suite review](https://git.uibcdf.org/MolI/MolSysSuite/src/commit/e0685579f48ba90cfea17d23f1df297fd62957cc/devguide/new_component_starter_kit.md).

## What the composition test changes

The earlier preference for extending PeptideMT rested on its ability to
track several assessments of one candidate. The test below supports reusing
that evidence. It leaves the scientific validation of a general protein
proposal open.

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

For a saved miniprotein proposal, declare whether the original request
was for peptide design or general protein design. Retain its origin and
candidate ID when another specialist adds an assessment. Test two
structural samples and a permuted atom axis. Check protected positions
independently and reject an impossible group index even in a freshly
saved record. Adding a partner must leave the original ancestry intact.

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
