# Can a molecular comparison be reconstructed?

Operational audit, 2026-12-15. This is an offline check of the
[MolI responsibilities](ownership.md#platform-responsibilities) with
published components. The [Rosetta Commons comparison](architecture_review.md)
motivated the question. The procedures below exercise the scientific and
recording APIs directly. No model, external service, agent or job scheduler
participates.

**Result.** A second Python process recovered both results, their measurement
conventions, method records, source assertions and recording links. The test
caller supplied the knowledge links and checked the atom correspondence.
Those checks are essential. The published example accepted two incompatible
atom lists at preparation time. The experiment ends at recoverable results.
Deciding what the results mean in an investigation remains a separate step.

## Follow a single observation

The [bundled 1VII structure](../../molsysmt/data/pdb/1vii.pdb) has SHA-256
`ebecd3d6c0dd9c8b34bcbea9b57c73e4f73986cc674150f0aaa0687db66e77ef`.
The question is whether adding a rigid displacement of 1 nm changes the
internal geometry of the 36 selected alpha carbons. The known transformation
gives a numerical control with two different expected answers.

| Boundary | Observed behaviour | Responsibility retained by the caller |
| --- | --- | --- |
| MolSysMT to Sabueso | A supplied FASTA Card preserves the record, sequence assertion and parent file digest. | The sequence comes from the same PDB. The taxon is copied from its SOURCE field. This checks continuity within one source and supplies no independent confirmation of identity. |
| Sabueso to Praxis | The caller adds the Card reference and assertion ID to the example's source dictionary. Praxis stores the dictionary with each intent. | Bind those references to the exact sequence and source. Extra metadata acquires no validation automatically. |
| Praxis to MolSysMT | The same coordinate pair gives 1 nm in the fixed frame and 0 nm after optimal superposition, within 1e-6 nm. | Keep the convention. Ranking these numbers as competing quality estimates would discard the question each answers. |
| Praxis to Recorda | Two distinct attempts link to their own root and child operations. Ten journal operations were present overall. | Join through the recorded operation IDs. The total number of observed operations may change with the recording policy. |
| Reopening | Read both stored measurements and traces before constructing another execution context. Recover the Card by its pinned reference and resolve the assertion. | Verify the content digests and ordered atom correspondence. Keep historical inspection separate from permission or readiness to rerun. |

## What a successful read can miss

| Change, one at a time | Result in both protocols | Interpretation |
| --- | --- | --- |
| Append one newline to the copied PDB | Replay preflight declined | The retained digest guards byte identity. The scientific content need not have changed. |
| Move identical bytes to another path | Replay preflight declined | This example requires the original local path. A portable resolver would have to locate and verify the retained content explicitly. |
| Hide the Card after verifying it | Replay preflight remained ready | The example requires the PDB. A study that also requires the assertion must declare that prerequisite. |
| Exchange the first two atom indices while keeping the coordinate rows fixed | A fresh preparation was ready | Reindexing the original coordinates by that list no longer reproduces the input. |
| Set the first index to the atom count | A fresh preparation was ready | A unique integer can still be outside the original axis. |
| Replace the caller's assertion ID with a missing one | A fresh preparation was ready | The reference added by this experiment needs a separate resolution check. |

The [example checkers](https://git.uibcdf.org/MolI/praxis/src/commit/34f6c23ef485d294a06fc2aaba0aa5e8609cad85/examples/molsysmt_comparison.py)
check dimensions, count, uniqueness and source digest. The last three
controls stop at `prepare`. They establish a bounded limitation of the
example. The original preparation checks executed no malformed comparison.
The [follow-up](#execution-and-replay-control) below tests a separate case
through execution. These observations say
nothing about unrelated Praxis protocols or the accuracy of MolSysMT's
RMSD implementation.

The appropriate control for this example is to check that the declared
indices identify the selected atoms and that the original coordinate rows
match those indices in the declared order and units. A consistently
permuted selection may be legitimate. The translated comparison side is
expected to differ. Methods that legitimately transform the source need
the corresponding mapping and transformation evidence.

## Where the investigation continues

For the question about internal geometry, the fitted value supports the
expected invariance. For a question about absolute placement, the
fixed-frame value detects the displacement. Both observations survive a
change of question. A later decision should cite the relevant result,
the convention, the actor and the reason, retaining the previous decision.

[Nextia's initial design](https://git.uibcdf.org/MolI/nextia/src/commit/27acab5c44390babaf454ffa4c51d382e675c7d4/devguide/INITIAL_SLICE.md)
assigns that interpretation to the investigation. Its reviewed revision
does not provide a runnable project store. This is a concrete point at
which to resume [MolI #7](https://git.uibcdf.org/MolI/MolI/issues/7),
[Nextia #1](https://git.uibcdf.org/MolI/nextia/issues/1) and
[MolI #1](https://git.uibcdf.org/MolI/MolI/issues/1). Keep a historical
decision readable after a cited file becomes unavailable. Record the
current resolution failure separately. This follows the platform's
[identity and portability principle](https://git.uibcdf.org/MolI/MolI/src/commit/9217ea61859e09933fef5cfecada3c5c9fe6904d/architecture_1.0/OBJECT_IDENTITY_AND_PORTABILITY.md).

## Repeat the measurement

**Local observation.** Linux, Python 3.14.10, one CPU thread per numerical
library. Put MolSysMT `65a088086`, [Sabueso](https://git.uibcdf.org/MolI/sabueso/src/commit/5e5b3c500541facc985d546209a19890c5927753/sabueso/tools/card/supplied_fasta.py)
`5e5b3c500`, Praxis `34f6c23ef` and
[Recorda](https://git.uibcdf.org/MolI/recorda/src/commit/90017534c0d4019111f143f5b25c0301a901bb5a/src/recorda/reader.py)
`90017534c` on the import path, including the Praxis `examples` directory.
Use the normal development dependencies and a built MolSysMT checkout.
The review used temporary exports of the other three revisions, checked
the imported paths and blocked socket connections.

Use a new empty scratch directory as the working directory for both blocks.
Run each in a fresh Python process. Keep it disposable. The second block
temporarily changes and moves the first block's copies. The printed
readiness values are observations to compare against the table. A future
fix can change those values without invalidating the numerical control.

<details>
<summary>First process. Record the source and both comparisons</summary>

```python
from hashlib import sha256
from pathlib import Path
import json
import shutil
import molsysmt as msm
import molsysmt_comparison as ex
import praxis as px
import pyunitwizard as puw
import recorda
import sabueso as sab

pdb = Path("structure.pdb")
shutil.copyfile(Path(msm.__file__).parent / "data/pdb/1vii.pdb", pdb)
digest = sha256(pdb.read_bytes()).hexdigest()
sequence = msm.convert(str(pdb), to_form="string:amino_acids_1")
fasta = f">local\n{sequence}\n".encode()
card = sab.get_protein_card_from_fasta(
    fasta, record_id="local", source_ref="local:1VII#structure.pdb",
    taxon_id=9031, artifact_sha256=digest,
    expected_record_sha256=sha256(fasta).hexdigest(),
)
citation, = sab.query(card).get(supplied_sequence=True, output="both").sources
card.to_json(Path("card.json"))
catalog, context, inputs, moved = ex.build(Path("methods"), pdb)
assert len(sequence) == len(inputs["source"]["atom_indices"]) == 36
assert inputs["source"]["sha256"] == digest
inputs["source"].update(capture=card.pinned_ref(), assertion_id=citation.assertion_id)
inputs["right"] = moved
ids = []
with recorda.session("review", path=Path("journal.jsonl")) as session:
    context.recorder = px.RecordaRecorder(session)
    for protocol, expected in [(ex.DIRECT, 1.0), (ex.FITTED, 0.0)]:
        request = px.MethodRequest(ex.CAPABILITY, inputs, protocol_ref=protocol,
                                   binding_ref=ex.binding_ref(protocol))
        intent = px.prepare(request, catalog=catalog, context=context)
        outputs, attempt = px.execute(intent, catalog=catalog, context=context)
        assert attempt.recording_status == "complete_declared_boundaries"
        rmsd = puw.QuantityRecord.from_dict(outputs["rmsd"]).to_quantity(
            field="comparison.rmsd", unit="nanometer", form="pint",
        )
        print(outputs["convention"], rmsd)
        assert abs(float(rmsd.magnitude) - expected) < 1e-6
        ids.append(attempt.identifier)
assert len(set(ids)) == 2
Path("attempts.json").write_text(json.dumps(ids))
```

</details>

<details>
<summary>Second process. Inspect the history and check changed inputs</summary>

```python
import copy
from hashlib import sha256
from pathlib import Path
import json
import numpy as np
import molsysmt as msm
import molsysmt_comparison as ex
import praxis as px
import pyunitwizard as puw
import recorda
import sabueso as sab
from sabueso.core.card import Card

pdb = Path("structure.pdb")
records = px.MethodRecords(Path("methods/records"))
ids = json.loads(Path("attempts.json").read_text())
ops = {op["id"]: op for op in recorda.inspect(Path("journal.jsonl")).operations}
assert len(set(ids)) == 2
for key, expected in zip(ids, [1.0, 0.0], strict=True):
    attempt = records.attempt(key)
    value = puw.QuantityRecord.from_dict(attempt.outputs["rmsd"]).to_quantity(
        field="comparison.rmsd", unit="nanometer", form="pint",
    )
    assert abs(float(value.magnitude) - expected) < 1e-6
    intent = records.prepared(attempt.prepared_id)
    assert px.trace_execution(key, records=records)["prepared"] == intent.to_dict()
    source = intent.inputs["source"]
    card = Card.from_json(Path("card.json"), expected_ref=source["capture"])
    citation, = sab.query(card).get(supplied_sequence=True, output="both").sources
    assert citation.assertion_id == source["assertion_id"]
    assert citation.capture_ref == source["capture"]
    assert card.source_assertion_store.get(citation.assertion_id)["source_metadata"][
        "artifact_sha256"
    ] == source["sha256"] == sha256(pdb.read_bytes()).hexdigest()
    root, step = [ops[r["operation_id"]] for r in attempt.recording_refs]
    assert root["inputs"]["attempt_id"] == key and step["parent_id"] == root["id"]
print("linked attempts", len(ids), "journal operations", len(ops))

catalog, context, _, _ = ex.build(Path("methods"), pdb)

def ready():
    return [px.replay_preflight(k, catalog=catalog, context=context).ready for k in ids]

assert ready() == [True, True]
original = pdb.read_bytes()
try:
    pdb.write_bytes(original + b"\n")
    changed_status = ready()
    assert changed_status == [False, False]
    print("changed file", changed_status)
finally:
    pdb.write_bytes(original)
renamed = Path("same-bytes.pdb")
pdb.rename(renamed)
try:
    assert sha256(renamed.read_bytes()).hexdigest() == source["sha256"]
    print("relocated", ready())
finally:
    renamed.rename(pdb)
Path("card.json").rename("hidden.json")
try:
    print("hidden card", ready())
finally:
    Path("hidden.json").rename("card.json")

indices = list(msm.select(str(pdb), selection=source["selection"]))
assert source["atom_indices"] == indices
xyz = msm.get(str(pdb), coordinates=True, structure_indices=0)
left = puw.QuantityRecord.from_dict(intent.inputs["left"]).to_quantity(
    field="comparison.left", unit="nanometer", form="pint",
)
values = puw.get_value(xyz, to_unit="nm")
np.testing.assert_array_equal(values[:, indices, :], left.magnitude)
for case in ["swap", "outside", "missing assertion"]:
    changed = copy.deepcopy(intent.inputs)
    proposed = changed["source"]
    axis = proposed["atom_indices"]
    if case == "swap":
        axis[0], axis[1] = axis[1], axis[0]
        assert not np.array_equal(values[:, axis, :], left.magnitude)
    elif case == "outside":
        axis[0] = len(values[0])
        assert axis[0] not in indices
    else:
        proposed["assertion_id"] = "missing"
        assert proposed["assertion_id"] != citation.assertion_id
    for protocol in (ex.DIRECT, ex.FITTED):
        req = px.MethodRequest(ex.CAPABILITY, changed, protocol_ref=protocol,
                               binding_ref=ex.binding_ref(protocol))
        print(case, protocol.identifier, px.prepare(req, catalog=catalog, context=context).ready)
```

</details>

## Execution and replay control

**Local observation, 2026-12-15.** We repeated both processes with
[MolSysMT 64cbb41ee](https://git.uibcdf.org/MolI/molsysmt/src/commit/64cbb41eec69f1e8de1f5c326ed8246bc449ae58)
and [Sabueso 04020cce](https://git.uibcdf.org/MolI/sabueso/src/commit/04020cce055e8fe542cd55623f862641e193b8db)
and the same Praxis and Recorda revisions as above. Both valid comparisons
replayed offline. Each produced a distinct attempt linked by `replay_of`.
We checked the complete output dictionaries for equality ourselves.
No scientific equivalence comparator was requested from Praxis.

| File temporarily unavailable | Stored method outputs readable | Both replay checks ready |
| --- | --- | --- |
| Original PDB | Yes | No |
| Sabueso Card | Yes | Yes |
| Recorda journal | Yes | Yes |

The [Praxis preflight](https://git.uibcdf.org/MolI/praxis/src/commit/34f6c23ef485d294a06fc2aaba0aa5e8609cad85/src/praxis/replay.py)
checks declared requirements. This example requires the PDB. A project
that cites the Card or journal must separately check whether the reference
still resolves. In each case the file was restored before the next test.

We then exchanged only the first two coordinate rows on the source side
of a fresh request. The selected indices, PDB, digest, physical units and
translated comparison side were unchanged. Both attempts completed with
`supported` and `complete_declared_boundaries`.

| RMSD in nm | Valid translation | Source rows exchanged |
| --- | ---: | ---: |
| Fixed frame | 1 | 1.0040462902 |
| Optimal superposition | 0 | 0.0900497239 |

This is a failure of the example's correspondence check, tracked by
[Praxis #26](https://git.uibcdf.org/MolI/praxis/issues/26). The computation
measures the arrays it receives and the journal captures the declared
operations. A regression test should keep the valid translation and reject
the mismatched source before execution.

<details>
<summary>Extend the second process above in the same scratch directory</summary>

```python
for filename in ["journal.jsonl", "card.json", "structure.pdb"]:
    f = Path(filename)
    f.rename("hold")
    try:
        print(filename, ready(), [
            px.trace_execution(key, records=records)["attempt"]["outputs"]["convention"]
            for key in ids
        ])
    finally:
        Path("hold").rename(f)

with recorda.session("rerun", path=Path("rerun.jsonl")) as journal:
    context.recorder = px.RecordaRecorder(journal)
    for key in ids:
        output, child, comparison = px.replay_execution(key, catalog=catalog, context=context)
        assert child.replay_of == key and child.identifier != key
        assert output == records.attempt(key).outputs and comparison is None
        assert px.trace_execution(child.identifier, records=records)["attempt"]["replay_of"] == key

changed = copy.deepcopy(intent.inputs)
moved_rows = np.array(left.magnitude, copy=True)
moved_rows[:, [0, 1], :] = moved_rows[:, [1, 0], :]
assert not np.array_equal(values[:, indices, :], moved_rows)
changed["left"] = puw.QuantityRecord.from_quantity(
    puw.quantity(moved_rows, "nanometer", form="pint"),
    field="comparison.left", unit="nanometer",
).to_dict()
assert changed["source"] == intent.inputs["source"]
with recorda.session("changed_rows", path=Path("changed_rows.jsonl")) as journal:
    context.recorder = px.RecordaRecorder(journal)
    for protocol in (ex.DIRECT, ex.FITTED):
        request = px.MethodRequest(ex.CAPABILITY, changed, protocol_ref=protocol,
                                   binding_ref=ex.binding_ref(protocol))
        prepared = px.prepare(request, catalog=catalog, context=context)
        print(protocol.identifier, "ready", prepared.ready)
        if prepared.ready:
            output, attempt = px.execute(prepared, catalog=catalog, context=context)
            value = puw.QuantityRecord.from_dict(output["rmsd"]).to_quantity(
                field="comparison.rmsd", unit="nanometer", form="pint",
            )
            print(attempt.operational_status, attempt.contract_status, attempt.recording_status, value)
```

</details>
