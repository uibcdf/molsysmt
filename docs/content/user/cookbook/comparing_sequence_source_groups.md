(Cookbook_Sequence_source_groups)=
# Comparing sequences with source groups

*Comparing selected sequences while retaining their molecular correspondence.*

A capped protein and an extracted uncapped protein can have identical sequence
letters with different group indices. Use those source maps when interpreting
an alignment or annotating the systems in a viewer.

:::{versionadded} 1.0.0
:::

1. Choose the query and reference systems and their independent selections.
   Group selections refer to each source inventory; they need not have the same
   group count or labels.
2. Calculate `msm.topology.get_sequence_identity`. The three outputs are the
   query-normalized percentage and corresponding source group-index lists.
   Molecular groups that supply no amino-acid letter contribute to neither
   list nor the denominator. Empty sequence selections raise an argument error.
3. Pair the returned lists positionally to annotate the original sources.
   For capped pentalanine compared with its extracted amino-acid inventory,
   identity is 100%, query indices are `[1, 2, 3, 4, 5]` and reference indices
   are `[0, 1, 2, 3, 4]`. Do not treat either list as group IDs.
4. Preserve comparison direction when reporting the percentage. The denominator
   is query length, so reversing sequences with different lengths can change it.
   Biopython supplies alignment; counting is adapted from Ensembler with this
   explicit normalization difference. Ackredit can record that runtime credit.

The {ref}`identity tutorial <Tutorial_Get_sequence_identity>` executes this
complete capped/extracted comparison. The {ref}`Topology foundation <user-foundations-native-world-classes-molsysmt-topology>`
explains the distinction between molecular groups and sequence positions.

For a single label, use
{func}`molsysmt.element.group.get_1_letter_code_from_name` with the actual source
`naming_scheme`. The former `element.group.amino_acid` entry is removed. The
historical table remains an explicit `legacy` profile; it is not a default.
For a complete system, use sequence conversion so each selected group retains
its stored context. See {ref}`Tutorial_Group_Name_Code` for both paths.

Before projecting a capped sequence, compare the source count with the
letters you expect. `msm.get("amino_acids_3:AceAlaGlyNme", n_groups=True)`
returns four. Only two of these groups contribute letters. The
{ref}`conversion report <Tutorial_Get_Conversion_Report>` identifies the
caps, so you can select the two amino acids explicitly for strict conversion.

For the optional Biopython object conversion, the source
`amino_acids_3:AceAlaGlyNme` converts to `Seq("AG")`. Selecting original groups
`[2, 1, 2, 0]` first produces `Seq("GAG")`: the selected cap contributes no
letter. An empty selection produces an empty Seq/SeqRecord, whereas an empty
alignment selection still rejects. Explicit prefixes are representation markers,
not sequence characters. Native one/three-letter translation and extraction do
not require Biopython; only the requested object output and alignment do.


## Measuring reference coverage

An exact fragment can match every query letter while representing only part of
the reference. Request a report to measure coverage and keep the source maps
from the same alignment.

```python
import molsysmt as msm

report = msm.topology.get_sequence_alignment(
    'ACD', reference_molecular_system='MACDE', return_report=True
)
assert report['identical_pairs'] == 3
assert report['query_coverage'] == 1.0 and report['reference_coverage'] == 0.6
assert report['query_indices'] == (None, 0, 1, 2, None)
assert report['reference_indices'] == (0, 1, 2, 3, 4)
```

Coverage counts paired letters, including substitutions. The maps follow
alignment-column order and use zero-based positions in the original inputs.
Use `alignment_index=None` if your workflow requires a unique optimum. See
{ref}`the alignment tutorial <Tutorial_Get_sequence_alignment>` for the fields.

## Inspecting FASTA sources

For submitted FASTA libraries, first inspect
`msm.form.file_fasta.read_records(path)` (or `parse_records(text)`) before
conversion or alignment. Retain each source record index, full header, raw
record and character span. Repeated and empty proposals remain distinct;
scientific admission belongs to your workflow. The joined sequence preserves
spaces, case, leading M and symbols, so an admitted molecular sequence view
must be chosen explicitly. Source record indices are separate from molecular
group indices and alignment positions. See
{ref}`FASTA ingestion <Tutorial_Form_file_fasta>` for the complete contract.


## Choosing native inventory

After admitting a sequence view, convert it to `molsysmt.Topology` or
`molsysmt.MolSys` when you need native group names and molecule membership.
The one-/three-letter string routes require no Biopython; FASTA conversion
retains its existing optional normalized reader. Three-letter caps survive,
and each FASTA record remains a separate declared occurrence. Keep the raw
source report alongside the result when source attribution matters.

These outputs contain no representative CA atoms or coordinates. Choose a
separate atomic-construction workflow when required by a downstream method.
You can query and select represented groups and their parents without atoms:

```python
molsys = msm.convert("AGW", to_form="molsysmt.MolSys")
assert molsys.get(element="chain", group_index=True) == [[0, 1, 2]]
subset = msm.extract(molsys, element="group", selection=[2, 0])
assert subset.get(element="group", group_name=True) == ["TRP", "ALA"]
assert subset.topology.chain_groups == ((1, 0),)
```

The group table follows your requested extraction order; chain membership keeps
its source sequence order with remapped group indices. Choose `element="chain"`
when you want to retain a chain as a whole, including an empty record. FASTA
chains receive generated IDs `A`, `B`, ..., `Z`, `AA`, `AB`, ...; record headers
remain separate metadata. A global one-letter string cannot encode boundaries
between multiple molecules. The
{ref}`Topology foundation <user-foundations-native-world-classes-molsysmt-topology>`
explains the partial inventory, and {ref}`FASTA adapter <Tutorial_Form_file_fasta>`
documents its conversion contract.

For FASTA and PIR, use `msm.get(path, element="chain", group_index=True)`
before comparing positions. For records containing `AC`, an empty sequence
and `GQE`, the result is `[[0, 1], [], [2, 3, 4]]`. The middle entry keeps
the third sequence at chain index 2 even if its ID repeats the first.
Use `msm.Iterator(path, element="chain", group_index=True, chunk=2)`
to read the same mapping in batches. Keep the original
{ref}`PIR records <Tutorial_Form_file_pir>` when you need their type tags.

## Reading sequence positions before export

For a Biopython `Seq` or `SeqRecord` with a known length, use
`msm.Iterator(item, element="group", group_index=True, chunk=32)`
to retain original positions. Add `group_name=True` when all letters
are defined. Matching a letter is case sensitive. On a partially defined
`Seq`, select known positions by index and check
`msm.get_conversion_report(item, selection=indices, to_form="out.fasta")`
before writing. If any selected position is undefined, the export fails
and the previous file remains intact. A `SeqRecord` requires the complete
record for conversion.

## Keeping the experimental construct during extraction

Read `reference = msm.topology.get_deposited_sequence(source)` before extracting
a chain. Keep the report with the extraction. For a chain with one declared
name at every position, `[row["name"] for row in reference["chains"]["A"]]`
gives the complete monomer list. You can pass that list keyed by the matching
chain ID to `msm.build.get_missing_residues(..., sequence={"A": names})`.
Keep the original report for its numbering. Check each unknown or ambiguous
assignment before transferring labels. The {ref}`1TCD example
<Tutorial_Get_Deposited_Sequence>` shows why an unobserved monomer can still
have a deposited PDB number.
