from scene_export import export_scene

import molsysmt as msm

v1 = msm.view(msm.systems["T4 lysozyme L99A"]["181l.bcif.gz"])
export_scene(v1, "tools_basic_view_1.html")

v2 = msm.view(
    msm.systems["T4 lysozyme L99A"]["181l.bcif.gz"],
    selection='molecule_name=="BENZENE"',
)
export_scene(v2, "tools_basic_view_2.html")

ms = msm.convert(
    msm.systems["T4 lysozyme L99A"]["181l.bcif.gz"],
    selection='molecule_type=="protein" or molecule_name=="BENZENE"',
    to_form="openmm.Modeller",
)
v3 = msm.view(
    ms, selection='all within 7.0 angstroms of molecule_type=="small molecule"'
)
export_scene(v3, "tools_basic_view_3.html")
