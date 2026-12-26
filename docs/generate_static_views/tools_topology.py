from scene_export import export_scene

import molsysmt as msm

# 1. tools_topology_get_dihedral_quartets_1.html
molsys = msm.convert(
    msm.systems["Met-enkephalin"]["met_enkephalin.h5msm"], to_form="molsysmt.MolSys"
)
view = msm.view(molsys)
export_scene(view, "tools_topology_get_dihedral_quartets_1.html")
