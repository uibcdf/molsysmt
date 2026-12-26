from scene_export import export_scene

import molsysmt as msm

molsys_A = msm.build.build_peptide("AceAlaNme")
molsys_B = msm.structure.translate(molsys_A, translation="[0.1, 0.1, 0.1] nanometers")
molsys_C = msm.structure.translate(molsys_A, translation="[0.2, 0.2, 0.2] nanometers")

msm.append_structures(molsys_A, molsys_B, in_place=True)
msm.append_structures(molsys_A, molsys_C, in_place=True)

view = msm.view(molsys_A)
export_scene(view, "tools_basic_append_structures.html")
