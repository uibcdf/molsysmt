(Cookbook_Checking_Prediction_Maps)=
# Checking prediction maps

*Tracing a pair of predicted errors back to native groups.*

Start with a local archive and independently retained receipt from
{ref}`Tutorial_Load_structure_prediction`. Two residues with the same name
can have different scores. Keep their original positions throughout the
comparison, even when the report includes missing candidates.

## Check the target

```python
from hashlib import sha256
from pathlib import Path
import molsysmt as msm

result = msm.build.load_structure_prediction(
    "archive/manifest.json",
    manifest_sha256=Path("receipt.sha256").read_text().split()[0],
    return_report=True,
)
report = result["report"]
for row in report["candidates"]:
    if row["status"] != "valid":
        print(row["requested_rank"], row["reasons"])
        continue
    molsys = result["candidates"][row["output_index"]]
    letters = msm.convert(molsys, to_form="string:amino_acids_1")
    assert sha256(letters.encode("ascii")).hexdigest() == report["sequence_sha256"]
    print(row["candidate_id"], len(letters), row["n_deposited_bonds"])
```

The sequence hash verifies the exact normalized chain. Compare it with
the intended target digest when using the result in a new study.

## Inspect both directions

For each usable candidate, examine the first two tokens. Preserve their
order when looking up the matrix. This readout converts lengths to nm and
keeps the original quantity intact.

```python
for row in report["candidates"]:
    index = row["output_index"]
    if index is None or report["length"] < 2:
        continue
    pae = result["confidence"][index]["pae"]
    if pae is None:
        print(row["candidate_id"], "PAE unavailable")
        continue
    positions = row["token_to_position"][:2]
    groups = [row["position_to_group_index"][pos] for pos in positions]
    labels = msm.get(result["candidates"][index], element="group",
                     selection=groups, group_id=True)
    errors = msm.pyunitwizard.get_value(pae, to_unit="nm")
    print(row["candidate_id"], groups, labels)
    print("Alignment at first, error at second (nm)", errors[0, 1])
    print("Alignment at second, error at first (nm)", errors[1, 0])
```

For example, with a first off-diagonal entry of 1 Å and its reverse of
3 Å, the two outputs are 0.1 and 0.3 nm. A missing matrix cannot support
either measurement. This check leaves acceptance to the consuming workflow.

Keep the mapped group positions when you need the same order or repeated
positions. To look up a label across the system, use a predicate such as
`chain_id=="A" and group_id in [106, "106A"]`. This matches the labels
`"106"` and `"106A"` on chain A. Include `"0106"` explicitly if the file
also contains that spelling. Check the selected indices before editing
coordinates.

:::{seealso}
:class: dropdown

**Related tools and references**

- {func}`molsysmt.build.load_structure_prediction` verifies a local archive.
- {func}`molsysmt.get` retrieves the native labels on the mapped groups.
:::
