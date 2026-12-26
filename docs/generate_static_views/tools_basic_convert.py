from scene_export import export_scene

import molsysmt as msm

# Build system from pentalanine traj and convert to Topology and Structures items
molsys = msm.systems["pentalanine"]["traj_pentalanine.h5"]
topology, structures = msm.convert(
    molsys, to_form=["molsysmt.Topology", "molsysmt.Structures"]
)

view = msm.view([topology, structures], structure_indices=3500)
export_scene(view, "tools_basic_convert.html")
