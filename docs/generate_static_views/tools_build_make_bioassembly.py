import os
from pathlib import Path

from scene_export import export_scene

import molsysmt as msm


def source(pdb_id):
    directory = os.environ.get("MSM_SCENE_STRUCTURE_DIR")
    if directory:
        return str(Path(directory) / f"{pdb_id.lower()}.bcif.gz")
    return pdb_id


# View 1: 1OUT asymmetric unit
molsys1 = msm.convert(source("1OUT"))
view1 = msm.view(molsys1)
export_scene(view1, "tools_build_make_bioassembly_1.html")

# View 2: 1OUT bioassembly 1
molsys1_bio = msm.build.make_bioassembly(molsys1, bioassembly="1")
view2 = msm.view(molsys1_bio)
export_scene(view2, "tools_build_make_bioassembly_2.html")

# View 3: 2BUK asymmetric unit
molsys2 = msm.convert(source("2BUK"))
view3 = msm.view(molsys2)
export_scene(view3, "tools_build_make_bioassembly_3.html")

# View 4: 2BUK bioassembly 1
molsys2_bio = msm.build.make_bioassembly(molsys2, bioassembly="1")
view4 = msm.view(molsys2_bio)
export_scene(view4, "tools_build_make_bioassembly_4.html")
