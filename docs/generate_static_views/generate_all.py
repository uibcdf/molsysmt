"""Generate scenes in isolation or audit a built Sphinx site."""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from importlib.resources import files
from pathlib import Path

from scene_audit import EXPECTED, check_bundle, check_pages

HERE = Path(__file__).resolve().parent

GENERATORS = [
    "1BRS_molecule_index_zero.py",
    "tools_basic_add.py",
    "tools_basic_append_structures.py",
    "tools_basic_concatenate_structures.py",
    "tools_basic_convert.py",
    "tools_basic_get_form.py",
    "tools_basic_merge.py",
    "tools_basic_view.py",
    "tools_build_build_peptide.py",
    "tools_build_make_bioassembly.py",
    "tools_build_solvate.py",
    "tools_mm.py",
    "tools_pbc.py",
    "tools_structure.py",
    "tools_topology.py",
    "cookbook_recipes.py",
    "showcase_views.py",
    "course_alzheimer_peptide.py",
]


def generate(static, structures=None):
    """Keep partial output out of the published tree if a generator fails."""
    import molsysviewer as msv

    if os.environ.get("MSM_VIEWS_FROM_HTML_FILES", "").lower() == "true":
        raise RuntimeError("Run outside notebook pre-execution to create real views")
    with tempfile.TemporaryDirectory(prefix="molsysmt-scenes-") as tmp:
        stage = Path(tmp).resolve()
        env = dict(os.environ, MSM_SCENE_STATIC_DIR=str(stage), MPLBACKEND="Agg")
        if structures is not None:
            env["MSM_SCENE_STRUCTURE_DIR"] = str(structures.resolve())
        for name in GENERATORS:
            cmd = [sys.executable, str(HERE / name)]
            if name == "course_alzheimer_peptide.py":
                cmd.extend(
                    [
                        "--output",
                        str(stage / "views/course_alzheimer_peptide_helix.html"),
                    ]
                )
            subprocess.run(cmd, cwd=HERE.parents[1], env=env, check=True)
        report = check_bundle(stage, msv.__version__, files(msv) / "viewer.js")
        views = static / "views"
        extras = {p.name for p in views.glob("*.html")} - EXPECTED
        if extras:
            raise ValueError(
                f"Review unexpected files before refreshing scenes: {extras}"
            )
        views.mkdir(parents=True, exist_ok=True)
        for source in [stage / "viewer.js", *sorted((stage / "views").glob("*.html"))]:
            destination = static / source.relative_to(stage)
            if destination.is_symlink():
                raise ValueError(f"Unexpected link {destination}")
            shutil.copyfile(source, destination)
    return report


def main():
    import molsysviewer as msv

    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument(
        "--output-dir", type=Path, help="Static asset directory (default docs/_static)"
    )
    mode.add_argument(
        "--check-site",
        type=Path,
        help="Audit an existing HTML build without generating scenes",
    )
    cli.add_argument(
        "--structures",
        type=Path,
        help="Read 1out.bcif.gz and 2buk.bcif.gz offline from this directory",
    )
    cli.add_argument("--receipt", type=Path)
    args = cli.parse_args()
    if args.check_site:
        if args.structures:
            cli.error("--structures only applies to generation")
        report = check_bundle(
            args.check_site / "_static", msv.__version__, files(msv) / "viewer.js"
        )
        report["placements"] = check_pages(args.check_site)
    else:
        report = generate(args.output_dir or HERE.parent / "_static", args.structures)
    if args.receipt:
        args.receipt.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(
        f"Verified {len(report['scenes'])} scenes with MolSysViewer {msv.__version__}"
    )


if __name__ == "__main__":
    main()
