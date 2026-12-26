"""Check the published placements independently of the scene generators."""

import hashlib
import json
import math
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

PLACEMENTS = json.loads(Path(__file__).with_name("placements.json").read_text())
# get_form displays the form name. Its static view is an input during execution.
FORM_INPUT = "tools_basic_get_form.html"
EXPECTED = {name for names in PLACEMENTS.values() for name in names} | {FORM_INPUT}


class _Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.frames = []
        self.data = {}
        self._field = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "iframe":
            src = attrs.get("src") or ""
            if "_static/views/" in unquote(src):
                self.frames.append(src)
        if tag == "script" and attrs.get("type") == "application/json":
            field = attrs.get("id", "")
            if field.startswith("molsysviewer-"):
                if field in self.data:
                    raise ValueError(f"Duplicate scene field {field}")
                self._field = field
                self.data[field] = ""

    def handle_endtag(self, tag):
        if tag == "script":
            self._field = None

    def handle_data(self, data):
        if self._field:
            self.data[self._field] += data


def check_pages(site, placements=PLACEMENTS):
    """Require the reviewed frames and relative URLs under any deployment prefix."""
    site = site.resolve()
    expected = Counter(
        (page, name) for page, names in placements.items() for name in names
    )
    found = Counter()
    for path in site.rglob("*.html"):
        rel = path.relative_to(site)
        if rel.parts[0] == "_static":
            continue
        source = path.read_text(encoding="utf-8")
        if "<iframe" not in source.lower():
            continue
        parser = _Page()
        parser.feed(source)
        for src in parser.frames:
            url = urlsplit(src)
            target = Path(unquote(url.path))
            actual = (path.parent / target).resolve()
            if (
                url.scheme
                or url.netloc
                or target.is_absolute()
                or actual.parent != site / "_static/views"
                or not actual.is_file()
            ):
                raise ValueError(
                    f"{rel} has an unsafe or missing scene reference {src!r}"
                )
            found[rel.as_posix(), target.name] += 1
    if expected != found:
        raise ValueError(
            f"Scene placements differ. Missing {expected - found}, unexpected {found - expected}"
        )
    return sum(found.values())


def inspect_scene(path, version):
    """Check exported data, including the molecular load used to draw the scene."""
    parser = _Page()
    parser.feed(path.read_text(encoding="utf-8"))
    try:

        def field(name):
            return json.loads(parser.data["molsysviewer-" + name])

        ui = field("ui")
        if ui["scene_version"] != version or ui["background_mode"] != "transparent":
            raise ValueError(f"Unexpected exporter or background in {path.name}")
        if (
            field("runtime-candidates") != ["../viewer.js"]
            or field("runtime-source") != ""
        ):
            raise ValueError(f"Expected the shared runtime alone in {path.name}")
        loads = [
            m["payload"] for m in field("messages") if m["op"] == "load_molsys_payload"
        ]
        if not loads:
            raise ValueError(f"Missing molecular load in {path.name}")
        for payload in loads:
            n_atoms = len(payload["atoms"]["atom_name"])
            structures = payload["structures"]
            if (
                not n_atoms
                or not structures
                or any(len(row["coordinates"]) != n_atoms for row in structures)
            ):
                raise ValueError(f"Empty or misaligned coordinates in {path.name}")
            if any(
                len(xyz) != 3
                or not all(type(x) in (int, float) and math.isfinite(x) for x in xyz)
                for row in structures
                for xyz in row["coordinates"]
            ):
                raise ValueError(f"Invalid coordinate in {path.name}")
    except (KeyError, TypeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Invalid scene data in {path.name}: {exc}") from exc


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def check_bundle(static, version, runtime, expected=EXPECTED):
    """Verify a complete isolated export before any copies reach the documentation."""
    views = static / "views"
    names = {path.name for path in views.glob("*.html")}
    if names != expected:
        raise ValueError(
            f"Scene inventory differs. Missing {expected - names}, unexpected {names - expected}"
        )
    asset = static / "viewer.js"
    if not asset.is_file() or asset.is_symlink() or digest(asset) != digest(runtime):
        raise ValueError("Shared runtime differs from the installed MolSysViewer asset")
    hashes = {}
    for name in sorted(names):
        path = views / name
        if path.is_symlink():
            raise ValueError(f"Unexpected scene link {path}")
        inspect_scene(path, version)
        hashes[name] = digest(path)
    return {"molsysviewer": version, "runtime_sha256": digest(asset), "scenes": hashes}
