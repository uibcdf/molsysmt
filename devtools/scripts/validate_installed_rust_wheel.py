#!/usr/bin/env python
"""Installing and validating a built MolSysMT Rust wheel."""

from __future__ import annotations

import argparse
import importlib.util
import json
import subprocess
import sys
import types
from importlib import metadata
from pathlib import Path

EXPORT_MANIFEST = Path(__file__).resolve().parents[1] / "data" / "rust_exports.json"


def expected_rust_exports() -> set[str]:
    """Returning the reviewed private-extension export contract."""

    payload = json.loads(EXPORT_MANIFEST.read_text(encoding="utf-8"))
    exports = payload.get("exports")
    if not isinstance(exports, list) or not all(
        isinstance(name, str) for name in exports
    ):
        raise RuntimeError("invalid Rust export manifest")
    if len(exports) != len(set(exports)):
        raise RuntimeError("duplicate names in Rust export manifest")
    return set(exports)


def find_single_wheel(path: Path) -> Path:
    """Returning the single wheel represented by a path."""

    path = path.resolve()
    wheels = sorted(path.glob("*.whl")) if path.is_dir() else [path]
    if len(wheels) != 1 or not wheels[0].is_file():
        raise RuntimeError(f"expected exactly one wheel at {path}, found {len(wheels)}")
    return wheels[0]


def is_editable_direct_url(content: str | None) -> bool:
    """Returning whether direct-url metadata declares an editable install."""

    if not content:
        return False
    try:
        payload = json.loads(content)
    except json.JSONDecodeError as error:
        raise RuntimeError("invalid direct_url.json metadata") from error
    return bool(payload.get("dir_info", {}).get("editable", False))


def _extension_path(distribution: metadata.Distribution) -> Path:
    files = distribution.files or ()
    candidates = [
        distribution.locate_file(item).resolve()
        for item in files
        if item.parent.as_posix() == "molsysmt"
        and item.name.startswith("_rust.")
        and item.suffix in {".so", ".pyd", ".dylib"}
    ]
    if len(candidates) != 1:
        raise RuntimeError(
            "expected exactly one installed molsysmt._rust extension, "
            f"found {len(candidates)}"
        )
    return candidates[0]


def _load_private_extension(extension_path: Path):
    package = types.ModuleType("molsysmt")
    package.__path__ = [str(extension_path.parent)]
    package.__package__ = "molsysmt"
    package.__spec__ = importlib.util.spec_from_loader(
        "molsysmt",
        loader=None,
        is_package=True,
    )
    sys.modules["molsysmt"] = package

    spec = importlib.util.spec_from_file_location(
        "molsysmt._rust",
        extension_path,
    )
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load extension from {extension_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules["molsysmt._rust"] = module
    spec.loader.exec_module(module)
    return module


def _validate_rust_exports(rust) -> int:
    """Require the actual extension surface to match its reviewed inventory."""
    public_exports = {name for name in dir(rust) if not name.startswith("_")}
    expected_exports = expected_rust_exports()
    missing = sorted(expected_exports - public_exports)
    unexpected = sorted(public_exports - expected_exports)
    if missing or unexpected:
        raise RuntimeError(
            "installed Rust export contract differs from the reviewed manifest: "
            f"missing={missing}, unexpected={unexpected}"
        )
    return len(public_exports)


def validate_release_profile(rust) -> str:
    """Verifying the compiled extension's release profile and returning its opt level."""

    profile = getattr(rust, "_build_profile", None)
    if (
        isinstance(profile, tuple)
        and len(profile) == 3
        and profile[0] == "release"
        and profile[1] in ("1", "2", "3", "s", "z")
        and profile[2] is False
    ):
        return profile[1]
    raise RuntimeError(f"expected an optimized Rust release build, found {profile!r}")


def validate_installed_extension() -> dict[str, object]:
    """Validating the installed private extension without importing MolSysMT."""

    import numpy as np

    distribution = metadata.distribution("molsysmt")
    if is_editable_direct_url(distribution.read_text("direct_url.json")):
        raise RuntimeError("installed MolSysMT distribution is editable")

    extension_path = _extension_path(distribution)
    prefix = Path(sys.prefix).resolve()
    if not extension_path.is_relative_to(prefix):
        raise RuntimeError(
            f"extension resolves outside the environment: {extension_path}"
        )

    rust = _load_private_extension(extension_path)
    opt_level = validate_release_profile(rust)
    export_count = _validate_rust_exports(rust)

    box = np.diag([10.0, 10.0, 10.0])
    wrapped = rust.wrap_to_mic_vector_single_structure(
        np.array([7.5, 0.0, 0.0]),
        box,
    )
    minimum_image = float(np.linalg.norm(wrapped))
    if minimum_image != 2.5:
        raise RuntimeError(
            f"minimum-image smoke returned {minimum_image}, expected 2.5"
        )

    return {
        "extension": str(extension_path),
        "exports": export_count,
        "minimum_image": minimum_image,
        "opt_level": opt_level,
    }


def main() -> int:
    """Installing one wheel and running its binary contract."""

    parser = argparse.ArgumentParser()
    parser.add_argument("wheel_or_directory", type=Path)
    args = parser.parse_args()

    wheel = find_single_wheel(args.wheel_or_directory)
    subprocess.run(
        [
            sys.executable,
            str(Path(__file__).with_name("validate_rust_wheel.py")),
            str(wheel),
        ],
        check=True,
    )

    subprocess.run(
        [
            sys.executable,
            "-m",
            "pip",
            "install",
            "--force-reinstall",
            "--no-deps",
            str(wheel),
        ],
        check=True,
    )
    result = validate_installed_extension()
    print(
        "MolSysMT installed Rust wheel validation passed: "
        f"{wheel.name} | exports={result['exports']} | "
        f"minimum_image={result['minimum_image']} | "
        f"profile=release | opt_level={result['opt_level']} | "
        f"extension={result['extension']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
