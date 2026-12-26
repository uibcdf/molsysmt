"""Test the source notebooks, published pages and generated payloads separately."""

import json
from collections import Counter
from pathlib import Path

import pytest

from docs.generate_static_views import scene_audit as audit
from docs.generate_static_views import scene_export

DOCS = Path(__file__).resolve().parents[2] / "docs"


def test_reviewed_scenes_match_notebook_sources_and_displays():
    assert {p.name for p in (DOCS / "_static/views").glob("*.html")} == audit.EXPECTED
    for page, names in audit.PLACEMENTS.items():
        path = (DOCS / page).with_suffix(".ipynb")
        parser = audit._Page()
        sources = []
        for cell in json.loads(path.read_text())["cells"]:
            source = "".join(cell["source"])
            sources.append(source)
            if cell["cell_type"] == "markdown":
                parser.feed(source)
            for output in cell.get("outputs", []):
                parser.feed("".join(output.get("data", {}).get("text/html", [])))
        assert all(name in "\n".join(sources) for name in names), page
        assert Counter(Path(src).name for src in parser.frames) == Counter(names), page
        for src in parser.frames:
            assert (path.parent / src).resolve() == DOCS / "_static/views" / Path(
                src
            ).name
    get_form = DOCS / "content/user/tools/basic/get_form.ipynb"
    assert audit.FORM_INPUT in get_form.read_text()
    assert all(audit.FORM_INPUT not in names for names in audit.PLACEMENTS.values())


def test_page_placement_under_a_prefix(tmp_path):
    target = tmp_path / "_static/views/example.html"
    target.parent.mkdir(parents=True)
    target.touch()
    page = tmp_path / "tools/lesson.html"
    page.parent.mkdir()
    expected = {"tools/lesson.html": [target.name]}
    frame = '<iframe src="../_static/views/example.html"></iframe>'
    page.write_text(frame)
    assert audit.check_pages(tmp_path, expected) == 1
    for bad in (
        "",
        frame * 2,
        frame.replace("../", "/"),
        frame.replace("../", "../../"),
        frame.replace("../", "https://example.org/"),
        frame.replace("../", "file:///tmp/"),
    ):
        page.write_text(bad)
        with pytest.raises(ValueError):
            audit.check_pages(tmp_path, expected)


def test_bundle_checks_the_exporter_runtime_inventory_and_coordinates(tmp_path):
    scene = tmp_path / "views/example.html"
    scene.parent.mkdir()
    runtime = tmp_path / "source.js"
    runtime.write_text("pinned runtime")
    asset = tmp_path / "viewer.js"
    asset.write_bytes(runtime.read_bytes())
    fields = {
        "ui": {"scene_version": "1", "background_mode": "transparent"},
        "runtime-candidates": ["../viewer.js"],
        "runtime-source": "",
        "messages": [
            {
                "op": "load_molsys_payload",
                "payload": {
                    "atoms": {"atom_name": ["CA"]},
                    "structures": [{"coordinates": [[0, 1, 2]]}],
                },
            }
        ],
    }

    def write(**overrides):
        scene.write_text(
            "".join(
                f'<script type="application/json" id="molsysviewer-{key}">{json.dumps(value)}</script>'
                for key, value in (fields | overrides).items()
            )
        )

    def check():
        return audit.check_bundle(tmp_path, "1", runtime, expected={scene.name})

    write()
    assert check()["scenes"] == {scene.name: audit.digest(scene)}
    asset.write_text("other runtime")
    with pytest.raises(ValueError, match="runtime differs"):
        check()
    asset.write_bytes(runtime.read_bytes())
    unexpected = scene.with_name("stale.html")
    unexpected.touch()
    with pytest.raises(ValueError, match="inventory"):
        check()
    unexpected.unlink()
    for overrides in [
        {"ui": dict(fields["ui"], scene_version="0")},
        {"runtime-candidates": ["https://example.org/viewer.js"]},
        {"runtime-source": "embedded runtime"},
        {"messages": []},
    ]:
        write(**overrides)
        with pytest.raises(ValueError):
            check()
    for coordinates in ([], [[1, 2]], [[1, 2, float("nan")]], [[0, 0, False]]):
        fields["messages"][0]["payload"]["structures"][0]["coordinates"] = coordinates
        write()
        with pytest.raises(ValueError, match="coordinate"):
            check()


def test_recipe_obeys_reviewed_cell_order(monkeypatch, tmp_path):
    monkeypatch.setattr(scene_export, "DOCS", tmp_path)
    notebook = tmp_path / "content/lesson.ipynb"
    notebook.parent.mkdir()
    notebook.write_text(
        json.dumps(
            {
                "cells": [
                    {"id": "a", "cell_type": "code", "source": ["n = 1"]},
                    {
                        "id": "b",
                        "cell_type": "code",
                        "source": ["raise AssertionError()"],
                    },
                    {"id": "c", "cell_type": "code", "source": ["n += 1"]},
                ]
            }
        )
    )
    assert scene_export.run_lesson(notebook.name, "a", "c")["n"] == 2
    for ids in [("c", "a"), ("a", "missing")]:
        with pytest.raises(ValueError, match="order"):
            scene_export.run_lesson(notebook.name, *ids)
