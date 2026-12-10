(Tutorial_Get_Deposited_Sequence)=
# Reading the deposited sequence

*Reading each polymer chain in the experimental construct, including positions without coordinates.*

:::{admonition} API documentation
:class: dropdown

{func}`molsysmt.topology.get_deposited_sequence`
:::

:::{versionadded} Unreleased
:::

Pass the original structure document or its parsed container. For 1TCD the
depositor declared 249 positions in each chain. The first position of chain A
has a PDB number even though its author sequence number is unknown.

```python
import molsysmt as msm

source = msm.systems["TcTIM"]["1tcd.bcif.gz"]
container = msm.convert(source, to_form="mmcif.PdbxContainers.DataContainer")
reference = msm.topology.get_deposited_sequence(container)
chains = reference["chains"]
assert {chain: len(rows) for chain, rows in chains.items()} == {"A": 249, "B": 249}
first = chains["A"][0]
assert (first["name"], first["pdb_sequence_id"], first["author_sequence_id"]) == ("SER", "3", None)
```

`reference_index` counts from zero within the declared chain. PDBx chain keys
use the asym ID in `struct_asym` or the numbering scheme. If both are absent,
the reader uses the strand IDs declared for the polymer entity. The
`label_sequence_id` identifies the position in the entity sequence.
`pdb_sequence_id`, `author_sequence_id` and `insertion_code` are separate
deposited labels. Each is a string when known. SEQRES in a classic PDB file
provides the ordered monomers alone.

| `numbering_status` | Meaning |
| --- | --- |
| `available` | Both PDB and author sequence IDs are known. |
| `partial` | A unique assignment supplies some labels. Others are `None`. |
| `unavailable` | The source supplies no numbering for this position. |
| `ambiguous` | The source allows conflicting assignments. The returned numbering fields are `None`. |

Identical scheme rows count as one assignment. Different monomers declared at
one position share one reference index. In that case `name` is `None` and
`alternative_names` lists the monomers. A source without a polymer declaration
returns `status="unavailable"` and an empty `chains` dictionary. The returned
report is detached and can be serialized as JSON. Keep it alongside any subset
you extract when you need to trace that subset to the deposited construct.

:::{seealso}
:class: dropdown

{ref}`Auditing observed gaps <Tutorial_Get_missing_residues>` ·
{ref}`Comparing sequences with source groups <Cookbook_Sequence_source_groups>`
:::
