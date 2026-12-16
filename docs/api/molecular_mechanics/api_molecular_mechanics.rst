.. _API Molecular Mechanics:

API Molecular Mechanics
=======================

For mapped AMBER models use :doc:`the OpenMM bridge <../third_party/openmm/api_openmm>`.
The seven AMBER names below refer to the same functions. Energy queries,
forces and minimization remain in ``molsysmt.molecular_mechanics``.

.. currentmodule:: molsysmt.molecular_mechanics

.. autosummary::
   :toctree: autosummary
   
   get_degrees_of_freedom
   get_engine_forcefield
   get_model_recipe
   check_particle_charge
   import_amber_model
   build_solvated_amber_model
   verify_solvated_amber_model
   derive_amber_partner_models
   export_amber_coordinates
   get_amber_polar_model
   compare_amber_parameter_inheritance
   get_forces
   get_non_bonded_pair_parameters
   get_non_bonded_partition_energies
   get_non_bonded_potential_energy
   get_potential_energy
   potential_energy_minimization
