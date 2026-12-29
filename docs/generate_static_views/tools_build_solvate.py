from scene_export import export_scene

import molsysmt as msm

# View 1: cubic box solvated 1VII
molsys1 = msm.convert(
    msm.systems["chicken villin HP35"]["1vii.bcif.gz"], to_form="molsysmt.MolSys"
)
molsys1_cub = msm.build.solvate(
    molsys1, box_shape="cubic", clearance="14.0 angstroms", random_seed=732
)
molsys1_cub = msm.pbc.wrap_to_pbc(
    molsys1_cub, center_of_selection='molecule_type=="peptide"'
)
view1 = msm.view(molsys1_cub)
export_scene(view1, "tools_build_solvate_1.html")

# View 2: truncated octahedral box solvated 1VII
molsys1_oct = msm.build.solvate(
    molsys1,
    box_shape="truncated octahedral",
    clearance="14.0 angstroms",
    random_seed=732,
)
molsys1_oct = msm.pbc.wrap_to_pbc(
    molsys1_oct, center_of_selection='molecule_type=="peptide"'
)
view2 = msm.view(molsys1_oct)
export_scene(view2, "tools_build_solvate_2.html")
