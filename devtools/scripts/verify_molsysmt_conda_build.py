"""Verify installed MolSysMT imports or compare Conda builds using a Python 3.14 archive reader."""

import argparse
import hashlib
import importlib
import json
import subprocess
import sys
import sysconfig
import tarfile
import tempfile
import zipfile
from collections import Counter
from importlib import metadata
from pathlib import Path


def file_hash(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def archive_members(path):
    """Hash the actual uncompressed files, including the package metadata."""
    if "zst" not in tarfile.TarFile.OPEN_METH:
        raise RuntimeError(
            "Use Python 3.14 for archive inspection. --python selects the installed runtime."
        )
    members = {}
    components = {}
    index = None
    with zipfile.ZipFile(path) as package:
        for name in package.namelist():
            component = name.split("-", 1)[0] if name.endswith(".tar.zst") else name
            if component in components:
                raise ValueError(f"Duplicate Conda archive component {component}")
            with package.open(name) as stream:
                components[component] = hashlib.file_digest(
                    stream, "sha256"
                ).hexdigest()
            if component not in {"info", "pkg"}:
                continue
            with (
                package.open(name) as stream,
                tarfile.open(fileobj=stream, mode="r|zst") as tar,
            ):
                for entry in tar:
                    key = (component, entry.name)
                    if key in members:
                        raise ValueError(f"Duplicate Conda member {key}")
                    digest = None
                    if entry.isfile():
                        with tar.extractfile(entry) as payload:
                            if key == ("info", "info/index.json"):
                                contents = payload.read()
                                index = json.loads(contents)
                                digest = hashlib.sha256(contents).hexdigest()
                            else:
                                digest = hashlib.file_digest(
                                    payload, "sha256"
                                ).hexdigest()
                    members[key] = (
                        digest,
                        entry.type,
                        entry.linkname,
                        entry.mode,
                        entry.uid,
                        entry.gid,
                        entry.mtime,
                        entry.pax_headers,
                    )
    if (
        set(components) != {"pkg", "info", "metadata.json"}
        or not index
        or index["name"] != "molsysmt"
    ):
        raise ValueError("Expected a MolSysMT Conda v2 package")
    return index, components, members


def installed_imports():
    """Read origins from the selected interpreter, with the source checkout off its path."""
    distribution = metadata.distribution("molsysmt")
    direct_url = json.loads(distribution.read_text("direct_url.json") or "{}")
    if direct_url.get("dir_info", {}).get("editable"):
        raise ValueError("MolSysMT is installed in editable mode")
    site = Path(distribution.locate_file("")).resolve()
    prefix = Path(sys.prefix).resolve()
    if not site.is_relative_to(prefix) or site not in {
        Path(sysconfig.get_path(key)).resolve() for key in ("purelib", "platlib")
    }:
        raise ValueError(
            f"Distribution outside the target site-packages directory: {site}"
        )
    records = [
        record
        for path in (prefix / "conda-meta").glob("molsysmt-*.json")
        if (record := json.loads(path.read_text()))["name"] == "molsysmt"
    ]
    if len(records) != 1:
        raise ValueError("Expected one installed MolSysMT Conda record")
    files = {}
    for name in (
        "molsysmt",
        "molsysmt._version",
        "molsysmt.basic.convert",
        "molsysmt._rust",
    ):
        module = importlib.import_module(name)
        origin = Path(module.__file__).resolve()
        relative = origin.relative_to(site)
        if relative.parts[0] != "molsysmt":
            raise ValueError(f"Unexpected origin for {name}: {origin}")
        files[f"site-packages/{relative.as_posix()}"] = {
            "origin": str(origin),
            "sha256": file_hash(origin),
        }
    record = records[0]
    return {
        "python": sys.version.split()[0],
        "prefix": str(prefix),
        "files": files,
        "imported_version": sys.modules["molsysmt"].__version__,
        "distribution_version": distribution.version,
        "package": {
            key: record[key] for key in ("name", "version", "build", "fn", "sha256")
        },
    }


def verify(archive, python):
    with tempfile.TemporaryDirectory() as outside_source:
        result = subprocess.run(
            [str(python.resolve()), "-I", str(Path(__file__).resolve()), "imports"],
            cwd=outside_source,
            text=True,
            capture_output=True,
        )
    if result.returncode:
        raise RuntimeError(result.stderr)
    receipt = json.loads(result.stdout)
    index, _, members = archive_members(archive)
    record = receipt["package"]
    if (
        record["fn"] != archive.name
        or record["sha256"] != file_hash(archive)
        or any(index[key] != record[key] for key in ("name", "version", "build"))
        or receipt["imported_version"] != record["version"]
        or receipt["distribution_version"] != record["version"]
    ):
        raise ValueError(
            "The Conda archive, installed record and runtime version disagree"
        )
    for relative, observed in receipt["files"].items():
        if members[("pkg", relative)][0] != observed["sha256"]:
            raise ValueError(f"Installed bytes differ from the archive: {relative}")
    return receipt


def compare(first, second):
    _, left_components, left = archive_members(first)
    _, right_components, right = archive_members(second)
    digests = [file_hash(first), file_hash(second)]
    changed = sorted(
        key for key in left.keys() | right.keys() if left.get(key) != right.get(key)
    )
    payload_changes = []
    header_only_changes = 0
    header_fields = Counter()
    for group, name in changed:
        before = left.get((group, name))
        after = right.get((group, name))
        # A payload includes its entry type and the target of a hard or symbolic link.
        if before is None or after is None or before[:3] != after[:3]:
            payload_changes.append(f"{group}/{name}")
            continue
        header_only_changes += 1
        header_fields.update(
            field
            for field, old, new in zip(
                ("mode", "uid", "gid", "mtime", "pax_headers"), before[3:], after[3:]
            )
            if old != new
        )
    return {
        "archives": [
            {"name": path.name, "sha256": digest}
            for path, digest in zip((first, second), digests)
        ],
        "byte_identical": digests[0] == digests[1],
        "changed_components": sorted(
            k for k in left_components if left_components[k] != right_components[k]
        ),
        "changed_members": [f"{group}/{name}" for group, name in changed],
        "changed_payload_members": payload_changes,
        "header_only_member_count": header_only_changes,
        "header_only_field_counts": dict(header_fields),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    receive = commands.add_parser(
        "verify", help="Verify an installation using its interpreter and exact archive"
    )
    receive.add_argument("archive", type=Path)
    receive.add_argument("--python", type=Path, required=True)
    pair = commands.add_parser(
        "compare", help="Identify payload, build metadata and container differences"
    )
    pair.add_argument("first", type=Path)
    pair.add_argument("second", type=Path)
    commands.add_parser("imports", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.command == "imports":
        output = installed_imports()
    elif args.command == "verify":
        output = verify(args.archive, args.python)
    else:
        output = compare(args.first, args.second)
    print(json.dumps(output, indent=2))
