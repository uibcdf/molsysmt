# Build

|      |      |
| :--- | :--- |
| [Project atom names](project_atom_names.md) | Projecting export names with reversible source lineage |
| [Assign autodock atom types](assign_autodock_atom_types.md) | Attaching named chemical type provenance to a detached single-state MolSys |
| [Assign partial charges](assign_partial_charges.md) | Attaching a validated full-atom mechanical assignment to a detached MolSys |
| [Add fixed-state ligand hydrogens](fixed_state_hydrogens.md) | Materializing a prepared H inventory while retaining the source pose |
| [Add terminal atoms](add_terminal_atoms.md) | Appending declared atoms with full-frame coordinates and stable original indices |
| [Add missing bonds](add_missing_bonds.ipynb) | Adding the missing bonds in a molecular system |
| [Add missing heavy atoms](add_missing_heavy_atoms.ipynb) | Adding the missing heavy atoms in a molecular system |
| [Transfer selected hydrogen positions](apply_hydrogen_addition.md) | Attaching verified hydrogen positions to the original native graph |
| [Add missing hydrogens](add_missing_hydrogens.ipynb) | Adding the missing hydrogen atoms in a molecular system |
| [Add missing residues](add_missing_residues.md) | Inserting declared residues with supplied coordinates and source correspondence |
| [Model a terminal peptide segment](model_terminal_segment.md) | Proposing and measuring a missing segment from a single flank |
| [Reopen a predicted chain](load_structure_prediction.md) | Verifying archived candidates, sequence maps and directional confidence offline |
| [Sample complete side chains](sample_side_chain_rotamers.md) | Sampling existing side chains while keeping the backbone fixed |
| {ref}`Assess peptide junctions <Tutorial_Assess_peptide_junctions>` | Measuring bond lengths, angles, torsions and close nonbonded pairs |
| [Add missing virtual sites](add_missing_virtual_sites.md) | Preparing existing waters for a four- or five-site template |
| [Assess protonation removal](assess_protonation.ipynb) | Inspecting positional removal maps and applying the same reference-rule decision |
| [Add missing terminal cappings](add_missing_terminal_cappings.ipynb) | Adding the missing terminal cappings in a molecular system |
| [Build peptide](build_peptide.ipynb) | Building a peptide |
| [Editable](editable.ipynb) | Creating an editable molecular system builder to modify or construct topologies |
| [Get disulfide bonds](get_disulfide_bonds.ipynb) | Identifying structure-specific disulfide candidates and using the build wrapper |
| [Get covalent bond candidates](get_covalent_bond_candidates.md) | Inspecting exact heavy-group templates and explicit candidate coverage |
| [Get peptide bond candidates](get_peptide_bond_candidates.md) | Reviewing adjacent source-group C–N evidence and exclusions |
| [Infer covalent bonds](infer_covalent_bonds.md) | Applying supported native candidates with persisted historical provenance |
| [Get missing bonds](get_missing_bonds.ipynb) | Getting the missing bonds of a molecular system |
| [Get missing heavy atoms](get_missing_heavy_atoms.ipynb) | Getting the missing heavy atoms of a molecular system |
| {ref}`Get missing residue coordinates from a template <Tutorial_Get_missing_residue_coordinates_from_template>` | Fitting donor coordinates and measuring candidate junctions |
| [Get missing residues](get_missing_residues.ipynb) | Getting the missing residues of a molecular system |
| [Get missing terminal cappings](get_missing_terminal_cappings.ipynb) | Getting the missing terminal cappings of a molecular system |
| [Get non standard residues](get_non_standard_residues.ipynb) | Getting the non standard residues of a molecular system |
| [Get residue chemical coverage](get_residue_chemical_coverage.md) | Comparing stored residue chemistry with exact supported templates |
| [Has hydrogens](has_hydrogens.ipynb) | Checking if a molecular system has hydrogen atoms |
| [Is solvated](is_solvated.ipynb) | Checking if a molecular system is solvated |
| [Make bioassembly](make_bioassembly.ipynb) | Making a bioassembly of a molecular system |
| [Make water box](make_water_box.ipynb) | Making a water box system |
| {ref}`Model a missing loop <Tutorial_Model_missing_loop>` | Generating bounded candidates and screening their junctions and contacts |
| [Add ions](add_ions.ipynb) | Replacing complete waters with reproducible periodic monovalent ion placement |
| [Mutate](mutate.ipynb) | Mutating residues in a molecular system |
| [Remove overlapping molecules](remove_overlapping_molecules.ipynb) | Removing overlapping molecules in a molecular system |
| [Solvate](solvate.ipynb) | Solvating of a molecular system |
| [Solve atoms with alternate location](solve_atoms_with_alternate_locations.ipynb) | Solving the coordinates of atoms with alternate locations in a molecular system |


```{eval-rst}
.. toctree::
   :maxdepth: 2
   :hidden:

   add_missing_bonds.ipynb
   add_missing_heavy_atoms.ipynb
   add_missing_hydrogens.ipynb
   apply_hydrogen_addition.md
   add_missing_residues.md
   model_terminal_segment.md
   load_structure_prediction.md
   sample_side_chain_rotamers.md
   add_missing_virtual_sites.md
   assess_protonation.ipynb
   fixed_state_hydrogens.md
   assign_autodock_atom_types.md
   assign_partial_charges.md
   merge_nonpolar_hydrogens.md
   add_terminal_atoms.md
   add_missing_terminal_cappings.ipynb
   build_peptide.ipynb
   editable.ipynb
   get_disulfide_bonds.ipynb
   get_covalent_bond_candidates.md
   get_peptide_bond_candidates.md
   infer_covalent_bonds.md
   get_missing_bonds.ipynb
   get_missing_heavy_atoms.ipynb
   get_missing_residues.ipynb
   get_missing_terminal_cappings.ipynb
   get_non_standard_residues.ipynb
   get_residue_chemical_coverage.md
   has_hydrogens.ipynb
   is_solvated.ipynb
   make_bioassembly.ipynb
   make_water_box.ipynb
   add_ions.ipynb
   mutate.ipynb
   remove_overlapping_molecules.ipynb
   solvate.ipynb
   solve_atoms_with_alternate_locations.ipynb
   project_atom_names.md
```
