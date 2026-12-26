from scene_export import export_scene

import molsysmt as msm

molsys_A = msm.build.build_peptide("AceProNme")
molsys_B = msm.build.build_peptide("AceValNme")
molsys_C = msm.build.build_peptide("AceLysNme")

molsys_B = msm.structure.translate(molsys_B, translation="[-1.0, 0.0, 0.0] nanometers")
molsys_C = msm.structure.translate(molsys_C, translation="[1.0, 0.0, 0.0] nanometers")

msm.add(molsys_A, molsys_B, in_place=True)
msm.add(molsys_A, molsys_C, in_place=True)

view = msm.view(molsys_A)
export_scene(view, "tools_basic_add.html")
