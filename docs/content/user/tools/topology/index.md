# Topology

`molsysmt.topology` provides stable-inventory correspondence and sequence comparison.
Native `Topology` owns atoms, groups, molecules, entities and chains. It has no
bonds, components or chemical-state facade, even while attached to MolSys.

For selected-state graphs, covalent components, rings, torsion definitions and
chemical correspondence, use the [Chemical States tools](../chemical_states/index.md).
See {ref}`Topology <user-foundations-native-world-classes-molsysmt-topology>` for
stable membership and {ref}`ChemicalStates <user-foundations-native-world-classes-molsysmt-chemicalstates>`
for independent chemical storage.

| Tool | Purpose |
| :--- | :--- |
| {ref}`Match atom names <Tutorial_Get_Atom_Name_Correspondence>` | Matching selected unique atom labels and elements while retaining source indices. |
| {ref}`Read the deposited sequence <Tutorial_Get_Deposited_Sequence>` | Reading full construct sequences and numbering from the source document. |
| [Get sequence alignment](get_sequence_alignment.ipynb) | Aligning represented amino-acid sequences while retaining source group indices. |
| [Assess a region of an alignment](assess_sequence_alignment_region.md) | Comparing a region across tied optimal alignments under a work budget. |
| [Find invariant sequence pairs](get_invariant_sequence_pairs.md) | Finding every source pair shared by all optimal alignments. |
| [Get sequence identity](get_sequence_identity.ipynb) | Computing identity between aligned sequences. |

```{toctree}
:maxdepth: 2
:hidden:

get_deposited_sequence
get_sequence_alignment
assess_sequence_alignment_region
get_invariant_sequence_pairs
get_sequence_identity
get_atom_name_correspondence
```
