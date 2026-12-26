"""Export a documentation scene against the runtime next to the views directory."""

import json
import os
from pathlib import Path

DOCS = Path(__file__).resolve().parents[1]


def run_lesson(path, *cell_ids):
    """Run reviewed scientific cells in order, without the display or file cells."""
    lesson = DOCS / "content" / path
    cells = json.loads(lesson.read_text(encoding="utf-8"))["cells"]
    selected = [cell for cell in cells if cell.get("id") in cell_ids]
    if tuple(cell["id"] for cell in selected) != cell_ids:
        raise ValueError(f"Check the selected cells and their order in {path}")
    scope = {"__name__": "__scene_recipe__"}
    for cell in selected:
        if cell["cell_type"] != "code":
            raise ValueError(f"Expected a code cell in {path} at {cell['id']}")
        exec(compile("".join(cell["source"]), str(lesson), "exec"), scope)
    return scope


def export_scene(view, name):
    """Write a single-use view and release its resources even on failure."""
    directory = Path(os.environ.get("MSM_SCENE_STATIC_DIR", DOCS / "_static"))
    target = directory / "views" / name
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        view.export.html(
            str(target), shared_runtime=str(directory), background="transparent"
        )
        print(f"Generated {target}")
    finally:
        view.close()
