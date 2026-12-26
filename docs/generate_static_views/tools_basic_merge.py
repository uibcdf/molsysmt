from scene_export import export_scene

import molsysmt as msm

molsys_A = msm.build.build_peptide("AceProNme")
molsys_B = msm.build.build_peptide("AceValNme")
molsys_C = msm.build.build_peptide("AceLysNme")

molsys_B = msm.structure.translate(molsys_B, translation="[-1.0, 0.0, 0.0] nanometers")
molsys_C = msm.structure.translate(molsys_C, translation="[1.0, 0.0, 0.0] nanometers")

molsys_D = msm.merge([molsys_A, molsys_B, molsys_C])

view = msm.view(molsys_D)
export_scene(view, "tools_basic_merge.html")
