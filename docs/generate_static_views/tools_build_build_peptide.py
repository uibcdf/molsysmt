from scene_export import export_scene

import molsysmt as msm

# View 1: AceAlaNme peptide
molsys1 = msm.build.build_peptide("AceAlaNme")
export_scene(msm.view(molsys1), "tools_build_build_peptide_1.html")

# View 2: Solvated cationic peptide
molsys2 = msm.build.build_peptide("GRKFRRKFKK")
molsys2 = msm.build.add_missing_terminal_cappings(
    molsys2, N_terminal="ACE", C_terminal="NME"
)
molsys2 = msm.structure.center(molsys2)
molsys2 = msm.build.solvate(
    molsys2,
    box_shape="truncated octahedral",
    clearance="14.0 angstroms",
    random_seed=732,
)
molsys2 = msm.pbc.wrap_to_mic(molsys2)
export_scene(msm.view(molsys2), "tools_build_build_peptide_2.html")
