"""Show the forces and selected group energies calculated in the tutorials."""

import numpy as np
from scene_export import export_scene, run_lesson

import molsysmt as msm

forces = run_lesson(
    "user/tools/molecular_mechanics/get_forces.ipynb",
    "d1441d42",
    "6e644356",
    "155db209",
)
view = msm.view(forces["molsys_min"])
view.whole.set_color_by_values(forces["mag_vals"], element="atom", palette="viridis")
export_scene(view, "tools_mm_get_forces_1.html")

energy = run_lesson(
    "user/tools/molecular_mechanics/get_non_bonded_potential_energy.ipynb",
    "de6ca990",
    "52b3a164",
    "5ca494a8",
    "36f86d45",
)
view = msm.view(energy["molsys"])
# Each sum belongs only to the atoms of its selected group. Leave the rest
# of the complex uncolored so that missing coverage cannot appear as zero.
limit = float(np.max(np.abs([energy["u_barnase_res"], energy["u_barstar_res"]])))
for name in ("barnase", "barstar"):
    groups = energy[f"{name}_groups"]
    values = energy[f"u_{name}_res"]
    indices = np.concatenate(groups)
    region = view.regions.add(atom_indices=indices.tolist(), tag=name)
    region.set_color_by_values(
        np.repeat(values, [len(group) for group in groups]),
        element="atom",
        palette="coolwarm",
        value_range=[-limit, limit],
    )
export_scene(view, "tools_mm_get_non_bonded_potential_energy_1.html")
