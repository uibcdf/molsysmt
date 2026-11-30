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
from pathlib import Path

_ARTIFACT_FIELDS = ("channel", "url", "fn", "sha256")
_DISTRIBUTIONS = ("molsysmt", "molsysviewer")
_MODULE_OWNERS = {
    "molsysmt": "molsysmt",
    "molsysmt._rust": "molsysmt",
    "molsysviewer_molsysmt": "molsysmt",
    "molsysviewer_molsysmt.tools": "molsysmt",
    "molsysviewer": "molsysviewer",
    "molsysviewer.widget": "molsysviewer",
}
_SOURCE = Path(__file__).resolve().parents[2]


def read_pair_receipt(path):
    receipt = json.loads(path.read_text(encoding="utf-8"))
    minor = f"{sys.version_info.major}.{sys.version_info.minor}"
    if (
        not isinstance(receipt, dict)
        or receipt.get("schema") != "molsysmt.installed-conda-pair@1"
        or not isinstance(receipt.get("candidate_sha"), str)
        or re.fullmatch(r"[0-9a-f]{40}", receipt["candidate_sha"]) is None
        or any(
            type(receipt.get(key)) is not int or receipt[key] < 1
            for key in ("run_id", "run_attempt")
        )
        or receipt.get("python") != minor
        or not isinstance(receipt.get("packages"), dict)
        or set(receipt["packages"]) != set(_DISTRIBUTIONS)
    ):
        raise ValueError(f"Expected an exact Conda pair receipt for Python {minor}.")
    for name, artifact in receipt["packages"].items():
        if (
            not isinstance(artifact, dict)
            or set(artifact) != set(_ARTIFACT_FIELDS)
            or any(not isinstance(value, str) for value in artifact.values())
        ):
            raise ValueError(f"Incomplete artifact identity for {name}.")
    return receipt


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


def _record_prefixed_file(path, name, owned_files, prefix, sites):
    path = Path(path).resolve()
    if not path.is_relative_to(prefix) or not any(
        path.is_relative_to(site / name.split(".")[0]) for site in sites
    ):
        raise RuntimeError(f"{name} resolves outside the installed package: {path}")
    relative = path.relative_to(prefix).as_posix()
    entry = owned_files.get(relative, {})
    expected = entry.get("sha256_in_prefix") or entry.get("sha256")
    with path.open("rb") as stream:
        observed = hashlib.file_digest(stream, "sha256").hexdigest()
    if observed != expected:
        raise RuntimeError(
            f"{name} does not match its installed Conda file hash: {path}"
        )
    return {"origin": str(path), "sha256": observed}


def record_installed_pair(receipt, output, *, baseline=None):
    """Bind kernel module paths and the served runtime to the selected archives."""
    if not sys.flags.isolated or not sys.flags.no_user_site:
        raise RuntimeError("Installed receiving requires an isolated Python kernel.")
    records = _require_pair_records(receipt)
    prefix = Path(sys.prefix).resolve()
    sites = {Path(sysconfig.get_path(key)).resolve() for key in ("purelib", "platlib")}
    owned_files = {
        name: {
            entry["_path"]: entry
            for entry in record.get("paths_data", {}).get("paths", [])
        }
        for name, record in records.items()
    }

    modules = {}
    for module_name, owner in _MODULE_OWNERS.items():
        # Check the proposed origin before importing, then check what actually
        # loaded. Conda metadata alone cannot exclude an editable path injection.
        spec = importlib.util.find_spec(module_name)
        if spec is None or not spec.origin:
            raise RuntimeError(f"Missing installed module {module_name}.")
        entries = owned_files[owner]
        predicted = _record_prefixed_file(
            spec.origin, module_name, entries, prefix, sites
        )
        module = importlib.import_module(module_name)
        if Path(module.__file__).resolve() != Path(predicted["origin"]):
            raise RuntimeError(
                f"The loaded origin for {module_name} changed during import."
            )
        modules[module_name] = predicted

    widget = sys.modules["molsysviewer.widget"]
    runtime = _record_prefixed_file(
        widget._VIEWER_JS_PATH,
        "molsysviewer",
        owned_files["molsysviewer"],
        prefix,
        sites,
    )
    if widget.MolSysViewerWidget._viewer_js_digest != runtime["sha256"]:
        raise RuntimeError(
            "The runtime served by the widget differs from the packaged bundle."
        )

    # Also exclude outside-prefix submodules loaded along the scientific paths.
    for name, module in tuple(sys.modules.items()):
        root = name.partition(".")[0]
        if root in _MODULE_OWNERS and getattr(module, "__file__", None):
            origin = Path(module.__file__).resolve()
            if not any(origin.is_relative_to(site / root) for site in sites):
                raise RuntimeError(
                    f"Loaded {name} outside the installed package: {origin}"
                )

    observation = {
        "schema": "molsysmt.installed-jupyter-inputs@1",
        "pair": receipt,
        "kernel_pid": os.getpid(),
        "prefix": str(prefix),
        "executable": sys.executable,
        "modules": modules,
        "runtime": runtime,
    }
    if baseline is not None and observation != baseline:
        raise RuntimeError(
            "Installed inputs or kernel identity changed after session recovery."
        )
    output.write_text(json.dumps(observation, indent=2) + "\n", encoding="utf-8")
    return observation
