from scene_export import export_scene, run_lesson

import molsysmt as msm

# --- Quickstart Views ---
molsys_181l = msm.convert(
    msm.systems["T4 lysozyme L99A"]["181l.bcif.gz"],
    selection='molecule_type=="protein"',
)
v = msm.view(molsys_181l)
export_scene(v, "quickstart_1.html")

pep = msm.build.build_peptide("AceAlaAlaAlaNme")
pep_solv = msm.build.solvate(
    pep, box_shape="truncated octahedral", clearance="14.0 angstroms"
)
pep_mic = msm.pbc.wrap_to_mic(pep_solv, center_of_selection='molecule_type=="peptide"')
v = msm.view(pep_mic)
export_scene(v, "quickstart_2.html")

v = msm.view(molsys_181l)
export_scene(v, "quickstart_3.html")

# Use the exact chains and transform shown by the 1BRS notebook.
example = run_lesson(
    "showcase/barnase_barstar.ipynb",
    "96a0a88e-777b-4134-bb1b-2c96ac62d61b",  # Imports
    "0beea7d1-6e73-4b82-9e18-b5644df644fb",  # 1BRS
    "402451e7-cba7-4bea-b204-936c625d131f",  # Protein selection
    "0fe6ad16-5306-4a00-b813-a93434a2ea45",  # Chains B, E and F
    "3f6ff7b5-6743-405f-b38a-df2b26b37220",  # F aligned onto E
    "5e215d45-fc61-4e47-964d-39b21725ace2",  # B and aligned F
)
export_scene(msm.view(example["molecular_system"]), "barnase_barstar_1.html")
for number, donor in [(2, "barstar_F"), (3, "barstar_F_over_E")]:
    partners = [example["barnase"], example["barstar_E"], example[donor]]
    export_scene(msm.view(partners), f"barnase_barstar_{number}.html")
export_scene(msm.view(example["barnase_barstar"]), "barnase_barstar_4.html")

# --- Dialanine Monte Carlo View ---
dialanine = msm.build.build_peptide("AceAlaNme")
v = msm.view(dialanine)
export_scene(v, "dialanine_monte_carlo_1.html")

# Use the same selected structures and fit as the plots.
analysis = run_lesson("showcase/md_trajectory.ipynb", "e7d82414", "f75a35b9")
export_scene(msm.view(analysis["molsys"]), "showcase_md_trajectory.html")

# Display the simulated coordinates after the example's 500 steps.
simulation = run_lesson(
    "showcase/openmm.ipynb",
    "c2195aae",
    "0c08260c",
    "9cd4c2b6",
    "8aa06628",
    "6a457971",
)
export_scene(msm.view(simulation["molsys"]), "showcase_openmm.html")
