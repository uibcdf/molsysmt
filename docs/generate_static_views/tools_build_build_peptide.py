from pathlib import Path

import molsysmt as msm

static_dir = Path(__file__).resolve().parents[1] / "_static"
output_dir = static_dir / "views"
output_dir.mkdir(parents=True, exist_ok=True)

# View 1: AceAlaNme peptide
molsys1 = msm.build.build_peptide("AceAlaNme")
path1 = output_dir / "tools_build_build_peptide_1.html"
with msm.view(molsys1) as view:
    view.export.html(
        str(path1), shared_runtime=str(static_dir), background="transparent"
    )
print(f"Generated {path1}")

# View 2: Solvated cationic peptide
molsys2 = msm.build.build_peptide("GRKFRRKFKK")
molsys2 = msm.build.add_missing_terminal_cappings(
    molsys2, N_terminal="ACE", C_terminal="NME"
)
molsys2 = msm.structure.center(molsys2)
molsys2 = msm.build.solvate(
    molsys2, box_shape="truncated octahedral", clearance="14.0 angstroms"
)
molsys2 = msm.pbc.wrap_to_mic(molsys2)
path2 = output_dir / "tools_build_build_peptide_2.html"
with msm.view(molsys2) as view:
    view.export.html(
        str(path2), shared_runtime=str(static_dir), background="transparent"
    )
print(f"Generated {path2}")
