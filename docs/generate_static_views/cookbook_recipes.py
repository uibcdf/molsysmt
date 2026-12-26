from scene_export import export_scene, run_lesson

import molsysmt as msm

# 1. cookbook_binding_pocket.html
molsys = msm.convert(
    msm.systems["T4 lysozyme L99A"]["181l.h5msm"], to_form="molsysmt.MolSys"
)
pocket = msm.extract(
    molsys,
    selection='(molecule_type=="protein" within 0.5 nm of group_name=="BNZ") or group_name=="BNZ"',
)
view = msm.view(pocket)
export_scene(view, "cookbook_binding_pocket.html")

# Use the selected chains, transform and reconstruction from the recipe.
example = run_lesson(
    "user/cookbook/building_complex_dimers.ipynb",
    "d2dd9ee3",
    "15a1edd1",
    "afb8b0b1",
    "59b6b2c6",
)
export_scene(msm.view(example["barnase"]), "cookbook_dimers_initial.html")
export_scene(
    msm.view([example["barnase"], example["barstar_aligned"]]),
    "cookbook_dimers_aligned.html",
)
export_scene(msm.view(example["dimer"]), "cookbook_dimers_final.html")

# 5. cookbook_solvated_box.html
molsys = msm.convert(
    msm.systems["chicken villin HP35"]["chicken_villin_HP35.h5msm"],
    to_form="molsysmt.MolSys",
)
molsys = msm.build.add_missing_terminal_cappings(molsys)
solvated_molsys = msm.build.solvate(
    [molsys, {"forcefield": "AMBER14", "water_model": "TIP3P"}],
    box_shape="cubic",
    clearance="10.0 angstroms",
    to_form="molsysmt.MolSys",
    engine="OpenMM",
    random_seed=732,
)
view = msm.view(solvated_molsys)
export_scene(view, "cookbook_solvated_box.html")

# 6. cookbook_mutagenesis_mutant.html
molsys_wt = msm.convert(
    msm.systems["T4 lysozyme L99A"]["181l.h5msm"], to_form="molsysmt.MolSys"
)
molsys_wt = msm.extract(molsys_wt, selection='molecule_type=="protein"')
molsys_mut = msm.build.mutate(molsys_wt, mutations={18: "ALA"}, keys="group_index")
molsys_mut = msm.build.add_missing_heavy_atoms(molsys_mut)
molsys_mut = msm.build.add_missing_hydrogens(molsys_mut, pH=7.4, random_seed=732)
view = msm.view(molsys_mut)
export_scene(view, "cookbook_mutagenesis_mutant.html")

# 7. cookbook_simulation_solvated.html
molsys = msm.convert(
    msm.systems["chicken villin HP35"]["chicken_villin_HP35.h5msm"],
    to_form="molsysmt.MolSys",
)
molsys = msm.build.add_missing_terminal_cappings(molsys)
molsys = msm.build.add_missing_hydrogens(molsys, random_seed=732)
solvated_molsys = msm.build.solvate(
    [molsys, {"forcefield": "AMBER14", "water_model": "TIP3P"}],
    box_shape="cubic",
    clearance="10.0 angstroms",
    to_form="molsysmt.MolSys",
    engine="OpenMM",
    random_seed=732,
)
view = msm.view(solvated_molsys)
export_scene(view, "cookbook_simulation_solvated.html")
