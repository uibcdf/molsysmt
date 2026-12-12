"""Verify installed molecular inputs from inside the actual Jupyter kernel."""

import hashlib
import importlib
import importlib.metadata
import importlib.util
import json
import os
import re
import runpy
import sys
import sysconfig
from copy import deepcopy
from email.parser import BytesParser
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

_ARTIFACT_FIELDS = ("channel", "url", "fn", "sha256")
_CONDA_SCHEMA = "molsysmt.installed-conda-pair@1"
_WHEEL_SCHEMA = "molsysmt.installed-wheel-pair@1"
_FULL_SCHEMA = "molsysmt.installed-jupyter-inputs@2"
_LOADED_SCHEMA = "molsysmt.installed-jupyter-loaded@1"
_DISTRIBUTIONS = ("molsysmt", "molsysviewer")
_MODULE_OWNERS = {
    "molsysmt": "molsysmt",
    "molsysmt._rust": "molsysmt",
    "molsysviewer_molsysmt": "molsysmt",
    "molsysviewer_molsysmt.tools": "molsysmt",
    "molsysviewer": "molsysviewer",
    "molsysviewer.widget": "molsysviewer",
}
_PACKAGE_OWNERS = {
    name: owner for name, owner in _MODULE_OWNERS.items() if "." not in name
}
_SOURCE = Path(__file__).resolve().parents[2]


def read_pair_receipt(path):
    receipt = json.loads(path.read_text(encoding="utf-8"))
    minor = f"{sys.version_info.major}.{sys.version_info.minor}"
    if (
        not isinstance(receipt, dict)
        or receipt.get("schema") not in (_CONDA_SCHEMA, _WHEEL_SCHEMA)
        or receipt.get("python") != minor
        or not isinstance(receipt.get("packages"), dict)
        or set(receipt["packages"]) != set(_DISTRIBUTIONS)
    ):
        raise ValueError(f"Expected a Conda or wheel pair receipt for Python {minor}.")
    if receipt["schema"] == _CONDA_SCHEMA:
        if not _is_digest(receipt.get("candidate_sha"), 40) or any(
            type(receipt.get(key)) is not int or receipt[key] < 1
            for key in ("run_id", "run_attempt")
        ):
            raise ValueError("Expected the exact Conda candidate and run identity.")
        fields = set(_ARTIFACT_FIELDS)
    else:
        if sys.platform != "linux":
            raise ValueError("Installed wheel receiving requires Linux.")
        fields = {"path", "sha256", "source_sha"}
    for name, artifact in receipt["packages"].items():
        if (
            not isinstance(artifact, dict)
            or set(artifact) != fields
            or any(not isinstance(value, str) for value in artifact.values())
            or not _is_digest(artifact["sha256"], 64)
        ):
            raise ValueError(f"Incomplete artifact identity for {name}.")
        if receipt["schema"] == _WHEEL_SCHEMA:
            archive = Path(artifact["path"])
            if (
                not archive.is_absolute()
                or archive.suffix != ".whl"
                or not _is_digest(artifact["source_sha"], 40)
            ):
                raise ValueError(
                    f"Expected an absolute wheel path and source SHA for {name}."
                )
    return receipt


def _is_digest(value, length):
    return (
        isinstance(value, str)
        and len(value) == length
        and bool(re.fullmatch(r"[0-9a-f]+", value))
    )


def expose_test_fixtures():
    """Expose only the tests package even if the science checkouts are present."""
    root = _SOURCE / "tests"
    initializer = root / "__init__.py"
    if "tests" in sys.modules:
        if getattr(sys.modules["tests"], "__file__", None) != str(initializer):
            raise RuntimeError("A foreign tests package has already been imported.")
        return
    spec = importlib.util.spec_from_file_location(
        "tests", initializer, submodule_search_locations=[str(root)]
    )
    package = importlib.util.module_from_spec(spec)
    sys.modules["tests"] = package
    spec.loader.exec_module(package)


def _require_pair_records(receipt):
    validator = runpy.run_path(
        str(_SOURCE / "devtools/scripts/validate_conda_staging.py")
    )
    expected_artifacts = receipt["packages"]
    sources = {
        "staging"
        if artifact["url"].startswith(validator["_STAGING_CHANNEL_ROOT"] + "/")
        else "public"
        for artifact in expected_artifacts.values()
    }
    if len(sources) != 1:
        raise RuntimeError(
            "The two Conda packages must come from the same channel label."
        )
    records = {}
    for name, artifact in expected_artifacts.items():
        record = validator["_require_conda_install"](
            name,
            importlib.metadata.version(name),
            require_abi3=name == "molsysmt",
            require_staging_provenance=sources == {"staging"},
            require_public_provenance=sources == {"public"},
        )
        if any(record[field] != artifact[field] for field in _ARTIFACT_FIELDS):
            raise RuntimeError(
                f"Installed {name} does not match the exact Conda pair receipt."
            )
        records[name] = record
    return records


def _wheel_files(name, artifact, sites):
    distribution = importlib.metadata.distribution(name)
    direct_url = distribution.read_text("direct_url.json")
    if direct_url and json.loads(direct_url).get("dir_info", {}).get("editable", False):
        raise RuntimeError(f"{name} is an editable installation.")
    if Path(distribution.locate_file("")).resolve() not in sites.values():
        raise RuntimeError(
            f"{name} distribution metadata is outside the installed environment."
        )

    files = {}
    with Path(artifact["path"]).open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != artifact["sha256"]:
            raise RuntimeError(f"The {name} wheel does not match its receipt SHA-256.")
        with ZipFile(stream) as wheel:
            metadata = [
                member
                for member in wheel.namelist()
                if PurePosixPath(member).match("*.dist-info/METADATA")
            ]
            if len(metadata) != 1:
                raise RuntimeError(
                    f"Expected one distribution metadata file in the {name} wheel."
                )
            package = BytesParser().parsebytes(wheel.read(metadata[0]))
            if (package["Name"] or "").lower().replace("-", "_") != name or (
                package["Version"] != distribution.version
            ):
                raise RuntimeError(
                    f"The installed {name} distribution differs from the wheel."
                )

            for member in wheel.infolist():
                entry = PurePosixPath(member.filename)
                if member.is_dir() or not entry.parts:
                    continue
                location = "platlib" if name == "molsysmt" else "purelib"
                parts = entry.parts
                if len(parts) > 2 and parts[0].endswith(".data") and parts[1] in sites:
                    location = parts[1]
                    parts = parts[2:]
                if _PACKAGE_OWNERS.get(parts[0]) != name or (
                    entry.suffix not in {".py", ".so"} and entry.name != "viewer.js"
                ):
                    continue
                target = sites[location].joinpath(*parts)
                if target in files or ".." in parts:
                    raise RuntimeError(
                        f"Invalid installed path in the {name} wheel: {entry}"
                    )
                with wheel.open(member) as payload:
                    files[target] = hashlib.file_digest(payload, "sha256").hexdigest()
    return files


def _record_prefixed_file(path, name, owned_files, prefix, sites, source):
    path = Path(path).resolve()
    if not path.is_relative_to(prefix) or not any(
        path.is_relative_to(site / name.split(".")[0]) for site in sites
    ):
        raise RuntimeError(f"{name} resolves outside the installed package: {path}")
    with path.open("rb") as stream:
        observed = hashlib.file_digest(stream, "sha256").hexdigest()
    if observed != owned_files.get(path):
        raise RuntimeError(
            f"{name} does not match its installed {source} file hash: {path}"
        )
    return {"origin": str(path), "sha256": observed}


def verify_installed_recovery(baseline, observation, *, loaded_only=False):
    """Check continuity within one evidence scope, allowing additional imports."""
    schema = _LOADED_SCHEMA if loaded_only else _FULL_SCHEMA
    for snapshot in (baseline, observation):
        if snapshot.get("schema") != schema:
            raise RuntimeError(f"Expected {schema} evidence for installed recovery.")
        loaded = snapshot["loaded_modules"]
        required = snapshot["modules"]
        if not loaded_only and set(required) != set(_MODULE_OWNERS):
            raise RuntimeError("Incomplete installed add-on evidence.")
        if any(
            not entry or loaded.get(name) != entry for name, entry in required.items()
        ):
            raise RuntimeError("Missing evidence for a required installed module.")
        if ("molsysviewer.widget" in loaded) != bool(snapshot["runtime"]):
            raise RuntimeError("Inconsistent widget runtime evidence.")
    previous = baseline["loaded_modules"]
    current = observation["loaded_modules"]
    # A passive snapshot can precede the host's first widget import.
    evolving = {"loaded_modules"}
    if loaded_only and baseline["runtime"] is None:
        evolving.add("runtime")
    if any(current.get(name) != entry for name, entry in previous.items()) or any(
        observation.get(key) != value
        for key, value in baseline.items()
        if key not in evolving
    ):
        raise RuntimeError(
            "Installed inputs or kernel identity changed after session recovery."
        )


class InstalledPair:
    """Verify loaded module and runtime bytes against the selected pair."""

    def __init__(self, receipt):
        if not sys.flags.isolated or not sys.flags.no_user_site:
            raise RuntimeError(
                "Installed receiving requires an isolated Python kernel."
            )
        self.receipt = deepcopy(receipt)
        self.prefix = Path(sys.prefix).resolve()
        self.sites = {
            key: Path(sysconfig.get_path(key)).resolve()
            for key in ("purelib", "platlib")
        }
        if receipt["schema"] == _CONDA_SCHEMA:
            self.source = "Conda"
            self.owned_files = {
                name: {
                    self.prefix / entry["_path"]: entry.get("sha256_in_prefix")
                    or entry.get("sha256")
                    for entry in record.get("paths_data", {}).get("paths", [])
                }
                for name, record in _require_pair_records(receipt).items()
            }
        else:
            self.source = "wheel"
            self.owned_files = {
                name: _wheel_files(name, artifact, self.sites)
                for name, artifact in receipt["packages"].items()
            }

    def _record_file(self, path, name):
        owner = _PACKAGE_OWNERS[name.partition(".")[0]]
        return _record_prefixed_file(
            path,
            name,
            self.owned_files[owner],
            self.prefix,
            self.sites.values(),
            self.source,
        )

    def record(self, output, *, baseline=None):
        """Import and verify the complete installed scientific add-on pair."""
        for name in _MODULE_OWNERS:
            spec = importlib.util.find_spec(name)
            if spec is None or not spec.origin:
                raise RuntimeError(f"Missing installed module {name}.")
            predicted = self._record_file(spec.origin, name)
            module = importlib.import_module(name)
            if Path(module.__file__).resolve() != Path(predicted["origin"]):
                raise RuntimeError(
                    f"The loaded origin for {name} changed during import."
                )
        return self._observe(output, baseline, _MODULE_OWNERS, loaded_only=False)

    def record_loaded(self, output, *, baseline=None, required_modules=()):
        """Verify already loaded files without importing the add-on or its providers.

        Pass the same required module names at each checkpoint. Missing required
        imports fail the observation. A passive receipt cannot qualify the full
        installed add-on, even when every module happened to be loaded.
        """
        return self._observe(output, baseline, required_modules, loaded_only=True)

    def _observe(self, output, baseline, required_modules, *, loaded_only):
        loaded = {}
        runtime = None
        for name, module in tuple(sys.modules.items()):
            if module is None or name.partition(".")[0] not in _PACKAGE_OWNERS:
                continue
            # Access through vars(module) or getattr(module, ...) can execute a deferred loader.
            metadata = object.__getattribute__(module, "__dict__")
            path = metadata.get("__file__")
            if path:
                loaded[name] = self._record_file(path, name)
            if name == "molsysviewer.widget":
                if not path or not metadata.get("_VIEWER_JS_PATH"):
                    raise RuntimeError("Cannot verify the loaded widget and runtime.")
                runtime = self._record_file(metadata["_VIEWER_JS_PATH"], "molsysviewer")
                widget = metadata.get("MolSysViewerWidget")
                if (
                    widget is None
                    or vars(widget).get("_viewer_js_digest") != runtime["sha256"]
                ):
                    raise RuntimeError(
                        "The runtime served by the widget differs from the packaged bundle."
                    )
        required = {}
        for name in required_modules:
            if name not in loaded:
                raise RuntimeError(f"Required installed module {name} is not loaded.")
            required[name] = loaded[name]
        observation = {
            "schema": _LOADED_SCHEMA if loaded_only else _FULL_SCHEMA,
            "pair": deepcopy(self.receipt),
            "kernel_pid": os.getpid(),
            "prefix": str(self.prefix),
            "executable": sys.executable,
            "modules": required,
            "loaded_modules": loaded,
            "runtime": runtime,
        }
        if baseline is not None:
            verify_installed_recovery(baseline, observation, loaded_only=loaded_only)
        output.write_text(json.dumps(observation, indent=2) + "\n", encoding="utf-8")
        return observation
