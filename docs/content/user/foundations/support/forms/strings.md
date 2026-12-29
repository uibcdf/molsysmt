(user-foundations-support-forms-strings)=
# Strings

String forms in MolSysMT allow users to pass textual representations—ranging from PDB text buffers and chemical SMILES strings to database accession IDs and amino acid sequences—directly into API functions.

---

| String Form | Example Format / Content | Target Interpretation |
| :--- | :--- | :--- |
| **`string:pdb_text`** | Multi-line PDB formatted string | Parsed directly as a complete PDB structure in memory. |
| **`string:pdb_id`** | `"1TUP"`, `"pdb_id:4INS"` | Identifies a whole PDB entry. Reading its observations requires retrieval from RCSB. |
| **`string:uniprot_id`** | `"P04637"` | Fetches protein sequence and metadata from UniProt. |
| **`string:alphafold_id`** | `"AF-P04637-F1"` | Fetches predicted 3D structure from the AlphaFold DB. |
| **`string:smiles`** | `"CC(=O)OC1=CC=CC=C1C(=O)O"` | Chemical graph without coordinates. RDKit retains written atoms. OpenFF expands hydrogen counts. |
| **`string:amino_acids_1`** | `"ACDEFGHIKLMNPQRSTVWY"` | Native one-letter sequence-group representation. |
| **`string:amino_acids_3`** | `"AlaCysAspGluPhe"` | Native concatenated three-letter sequence-group representation. |


Use {ref}`a UniProt accession <Tutorial_Form_string_uniprot_id>` to query
sequence groups. For atomic positions use a
{ref}`model identifier <Tutorial_Form_string_alphafold_id>` such as
`AF-P52270-F1`. The suffix `-model_v6` requests a specific version of
that fragment. Identifiers are read-only. Keep a local file to pin the
retrieved data.

A PDB identifier remains the same when copied. A subset needs its own
molecular representation. For an entry with several models, a structure
index gives the position in the retrieved ensemble. The deposited model
number remains a separate label. See {ref}`Tutorial_Form_string_pdb_id`.

For `smiles:[H]OC`, the written H has atom index 0. For `smiles:CO`, the
same index refers to carbon. Query `isotope`, `atom_stereochemistry` or
`bond_stereochemistry` on the written graph. For a comparison between
these representations, see the {ref}`hydrogen example <Cookbook_SMILES_H>`.

When the source notation matters, convert the SMILES directly to
`molsysmt.MolSys`. Inspect `covalent_multiplicity` in the
{ref}`chemical audit <Tutorial_Chemical_Readiness>` to distinguish a
written order, a syntax default, aromatic notation and an order or
aromaticity assigned during perception.

## Native sequence groups

Recognition, extraction and translation between one- and three-letter strings are
native operations. Biopython is optional when explicitly requesting Bio.Seq or
Bio.SeqRecord, and for alignment algorithms that use it. These output conversions
do not make Biopython the default string parser.

Sequence indices address original groups, including terminal caps in a
three-letter source. Use `msm.get(molsys, n_groups=True)` to count those
positions. Select groups first. Caps contribute no amino-acid letter
when converting to one-letter text or Biopython. Order and repeated positions
remain meaningful. A conversion report identifies selected caps that will
disappear and names that will become parent or unknown codes. With
`strict=True`, either loss stops conversion. Explicit format prefixes are removed before constructing a
Biopython sequence; empty string outputs retain their alphabet prefix. Empty
Biopython objects are valid, while empty selections for sequence alignment or
identity remain invalid. See {ref}`Cookbook_Sequence_source_groups`.

## When a string has two readings

Bare `CCC` resolves to the one-letter peptide sequence Cys–Cys–Cys, including
on installations with RDKit. Use `amino_acids_1:CCC` for the peptide and
`smiles:CCC` for propane. The latter requires the RDKit-backed SMILES form.
Without RDKit, that explicit spelling raises `NotSupportedFormError`. For
other overlapping strings, the first available matching detector in catalogue
order determines the result. An application that needs a user's choice can ask
for a prefix before querying molecular properties. See {ref}`Tutorial_Get_form`.
