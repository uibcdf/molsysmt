(Cookbook)=
# Cookbook

Welcome to the **MolSysMT Cookbook**. Here, you will find self-contained recipes designed to solve structural biology tasks with elegance, speed, and reproducibility.

Each recipe combines multiple MolSysMT tools and demonstrates how to interface with external engines such as OpenMM, MDAnalysis, NetworkX, and MolSysViewer.

| Recipe | Objective |
| :--- | :--- |
| **{doc}`clustering_poses`** | Comparing saved positions and grouping their physical dissimilarities. |
| **{doc}`aligning_components_by_sequence`** | Mapping atomic anchors through sequences and checking rigid component fits. |
| **{doc}`placing_selected_centers`** | Moving populations between explicit source and destination centers. |
| **{doc}`copying_disk_systems`** | Keeping byte-preserving file snapshots and editable native copies independent. |
| **{doc}`exporting_secondary_structure_propensities`** | Exporting named dimensionless reference categories with source group indices. |
| **{doc}`group_free_hierarchy`** | Adding groups and using external selections while preserving source molecules. |
| **{doc}`molecular_descriptors`** | Joining state-preserving TPSA and lipophilicity descriptors with source maps. |
| **{doc}`tpsa_descriptors`** | Exporting unit-aware molecular TPSA with source indices and provenance. |
| **{doc}`exporting_bulkiness`** | Exporting selected reference bulkiness with explicit area units. |
| **{doc}`weighting_pca`** | Checking weighted covariance, squared-length units and principal-component projections. |
| **{doc}`summarizing_torsions`** | Summarizing each backbone torsion with weights on the structure axis. |
| **{doc}`comparing_sequence_source_groups`** | Comparing sequence letters with their original molecular group indices. |
| **{doc}`symmetry_pose_rmsd`** | Comparing ligand poses with declared chemical symmetry and a preserved positional baseline. |
| **{doc}`reconstructing_terminal_segments`** | Restoring a known sequence from one peptide flank and retaining coordinate lineage. |
| **{doc}`editing_labels_and_structure_metadata`** | Editing string atom labels and querying selected B factors with H5MSM 0.5 persistence. |
| **{doc}`assigning_partial_charges`** | Calculating ligand or conventional protein charges with explicit model and coverage. |
| **{doc}`applying_chemical_templates`** | Filling declared chemical assignments while preserving a ligand pose. |
| **{doc}`aligning_stored_hydrogen_policies`** | Applying an explicit indexed-H permission policy before strict correspondence. |
| **{doc}`delivering_coordinates`** | Assigning unit-bearing pose values with declared atom correspondence and explicit target structures. |
| **{doc}`building_complex_dimers`** | Harvesting, superimposing, and merging monomers from multi-chain PDBs into a complete complex. |
| **{doc}`simulation_workflow`** | Setting up, solvating, and executing an OpenMM molecular dynamics simulation with in-memory frame streaming. |
| **{doc}`big_data_trajectories`** | Streaming and slicing large trajectory datasets with constant memory using H5MSM. |
| **{doc}`from_pdb_to_solvated_box`** | Preparing, capping, and solvating experimental structures in a neutral periodic box. |
| **{doc}`binding_pocket_isolation`** | Extracting active site residues and computing ligand contact distances using spatial selections. |
| **{doc}`trajectory_performance_analysis`** | Computing RMSD, per-residue RMSF, and radius of gyration time series across trajectory structures. |
| **{doc}`structural_surgery_mutagenesis`** | Introducing point mutations in memory, rebuilding side chains, and superimposing against the wild type. |
| **{doc}`form_teleportation`** | Converting molecular systems across OpenMM, MDAnalysis, NetworkX, MDTraj, and BioPython. |
| **{doc}`permuting_export_order`** | Restoring a declared molecular atom axis with inverse maps and persistence. |
| **{doc}`comparing_coordinate_endpoints`** | Comparing independently indexed coordinate sources and inclusive neighborhoods. |
| **{doc}`native_sdf`** | Reading and writing a bounded native SDF subset without RDKit. |
| **{doc}`native_pdbqt`** | Reading prepared AutoDock data and preserving declared torsion trees. |
| **{doc}`checking_prediction_maps`** | Connecting directional prediction errors to native groups and original labels. |
| **{doc}`auditing_residue_chemistry`** | Distinguishing supported residue atom gaps from unassessed chemistry before repair. |
| **{doc}`querying_sparse_interactions`** | Comparing synthetic interaction observations across selected structures and atom sets. |
| **{doc}`migrating_h5msm`** | Migrating to default H5MSM 1.0, with a separate explicit 0.5 helper. |
| **{doc}`preparing_aromatic_participants`** | Preparing complete ring participants from declared aromatic chemistry. |
| **{doc}`preparing_charged_participants`** | Recognizing local charged centers and selecting complete chemical participants. |
| **{doc}`saving_ionic_interactions`** | Calculating, naming, saving, and querying an ionic-contact analysis. |
| **{doc}`saving_cation_pi_interactions`** | Saving attributed cation–π observations and a separate geometric proposal. |
| **{doc}`saving_mediated_interactions`** | Saving metal candidates and one- or two-water paths with original provenance. |
| **{doc}`saving_hydrophobic_interactions`** | Naming, saving and remapping a typed fragment-interface analysis. |
| **{doc}`saving_halogen_bonds`** | Naming, saving and remapping four-role halogen observations. |
| **{doc}`saving_hbond_interactions`** | Persisting named hydrogen-bond definitions and sparse coverage. |
| **{doc}`saving_pi_pi_interactions`** | Calculating, naming, saving, and querying aromatic ring geometry. |

```{eval-rst}
.. toctree::
   :maxdepth: 1
   :hidden:

   comparing_sequence_source_groups.md
   delivering_coordinates.md
   weighting_pca.md
   summarizing_torsions.md
   exporting_bulkiness.md
   tpsa_descriptors.md
   molecular_descriptors.md
   group_free_hierarchy.ipynb
   exporting_secondary_structure_propensities.md
   copying_disk_systems.md
   placing_selected_centers.md
   aligning_components_by_sequence.md
   clustering_poses.ipynb
   symmetry_pose_rmsd.ipynb
   reconstructing_terminal_segments.md

   saving_mediated_interactions
   applying_chemical_templates.md
   aligning_stored_hydrogen_policies.md
   editing_labels_and_structure_metadata.ipynb
   assigning_partial_charges.md
   saving_hydrophobic_interactions.ipynb
   saving_halogen_bonds.ipynb
   building_complex_dimers.ipynb
   simulation_workflow.ipynb
   big_data_trajectories.ipynb
   from_pdb_to_solvated_box.ipynb
   binding_pocket_isolation.ipynb
   trajectory_performance_analysis.ipynb
   structural_surgery_mutagenesis.ipynb
   form_teleportation.ipynb
   permuting_export_order.md
   comparing_coordinate_endpoints.md
   native_sdf.md
   native_pdbqt.md
   checking_prediction_maps.md
   auditing_residue_chemistry.md
   querying_sparse_interactions.md
   migrating_h5msm.md
   preparing_aromatic_participants.ipynb
   preparing_charged_participants.ipynb
   saving_ionic_interactions.ipynb
   saving_hbond_interactions.ipynb
   saving_pi_pi_interactions.ipynb
   saving_cation_pi_interactions.ipynb
```

:::{tip}
:class: dropdown

Use these recipes as templates for your computational structural biology pipelines. For detailed function documentation and arguments, consult the **{doc}`Toolbox <../tools/index>`** and **{doc}`API Reference <../../../api/index>`**.
:::
