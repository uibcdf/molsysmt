"""Run the shared source checks on two commits without changing either checkout."""

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONTRACT = "tests/integration/test_molsysmt_view_contract.py"
CHECKS = (
    "tests/molsysviewer_molsysmt/test_result_destinations.py",
    "tests/molsysviewer_molsysmt/test_module_panels.py",
    "devtools/tests/test_smoke_addon_test_command.py",
    "devtools/tests/test_molsysviewer_tools_api_inventory.py",
    "devtools/tests/test_native_viewer_integration.py",
)


def git(repo, *args):
    return subprocess.check_output(["git", "-C", repo, *args], text=True).strip()


def snapshot(repo, commit, dest, package, *paths):
    if not re.fullmatch(r"[a-f0-9]{40}", commit):
        raise ValueError("Use the full Git commit SHA.")
    if git(repo, "rev-parse", f"{commit}^{{commit}}") != commit:
        raise ValueError(f"Expected a commit in {repo}.")
    with subprocess.Popen(
        ["git", "-C", repo, "archive", commit, package, *paths], stdout=subprocess.PIPE
    ) as process:
        with tarfile.open(fileobj=process.stdout, mode="r|") as archive:
            archive.extractall(dest, filter="data")
        if process.wait():
            raise RuntimeError(f"Unable to archive {commit}.")
    tag, distance, revision = git(repo, "describe", "--tags", "--long", commit).rsplit(
        "-", 2
    )
    version = tag if distance == "0" else f"{tag}+{distance}.{revision}"
    stamp = dest / package / "_version.py"
    if not stamp.exists():
        stamp.write_text(f"__version__ = {version!r}\n")
    return git(repo, "rev-parse", f"{commit}^{{tree}}")


def native_extension(commit, dest, wheel):
    with wheel.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    # The shared wheel has a separate producer receipt. A local replacement
    # must also identify its producer and bytes through its checksum manifest.
    checksums = (wheel.parent / "SHA256SUMS").read_text().splitlines()
    source = wheel.parent / "source-head.txt"
    for name, expected in (
        (wheel.name, digest),
        (source.name, hashlib.sha256(source.read_bytes()).hexdigest()),
    ):
        if not any(row.split() == [expected, name] for row in checksums):
            raise ValueError(f"Checksum mismatch for {name}.")
    producer = source.read_text().strip()
    if not re.fullmatch(r"[a-f0-9]{40}", producer):
        raise ValueError("Expected a full native producer SHA.")
    if git(
        ROOT,
        "diff",
        "--name-only",
        producer,
        commit,
        "--",
        "rust",
        "pyproject.toml",
        "setup.py",
    ):
        raise ValueError("The native build inputs changed. Supply a matching wheel.")
    with zipfile.ZipFile(wheel) as archive:
        binary = archive.read("molsysmt/_rust.abi3.so")
    (dest / "molsysmt/_rust.abi3.so").write_bytes(binary)
    return {
        "producer": producer,
        "wheel_sha256": digest,
        "extension_sha256": hashlib.sha256(binary).hexdigest(),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("molsysmt")
    parser.add_argument("molsysviewer")
    parser.add_argument(
        "--viewer-root", type=Path, default=ROOT.parent / "molsysviewer"
    )
    parser.add_argument("--wheel", type=Path)
    parser.add_argument("--receipt", type=Path)
    args = parser.parse_args()
    if args.wheel is None:
        site = Path(os.environ.get("MOLI_DATA_ROOT", "/fast_data_2/MolI"))
        location = (
            site
            / "molsysmt/local_data/qualification/cif-collection-771-20261222-3cf36e507"
        )
        wheels = list(location.glob("*.whl"))
        if len(wheels) != 1:
            parser.error(
                "Supply --wheel with SHA256SUMS and source-head.txt beside it."
            )
        args.wheel = wheels[0]
    receipt = (
        args.receipt.resolve()
        if args.receipt
        else Path(tempfile.mkdtemp(prefix="viewer-pair-"))
    )
    if args.receipt:
        receipt.mkdir(mode=0o700, parents=True)
    print(f"Receipt {receipt}", flush=True)
    with tempfile.TemporaryDirectory(prefix="viewer-source-") as tmp:
        mt, mv = Path(tmp) / "mt", Path(tmp) / "mv"
        mt_tree = snapshot(
            ROOT,
            args.molsysmt,
            mt,
            "molsysmt",
            "molsysviewer_molsysmt",
            "pyproject.toml",
            "tests",
            "devtools",
            ".github",
        )
        mv_tree = snapshot(
            args.viewer_root, args.molsysviewer, mv, "molsysviewer", CONTRACT
        )
        native = native_extension(args.molsysmt, mt, args.wheel)
        env = dict(
            os.environ,
            PYTHONPATH=os.pathsep.join((str(mt), str(mv))),
            PYTHONNOUSERSITE="1",
            PYTHONDONTWRITEBYTECODE="1",
            MPLCONFIGDIR=str(Path(tmp) / "mpl"),
        )
        for variable in (
            "OPENBLAS_NUM_THREADS",
            "OMP_NUM_THREADS",
            "MKL_NUM_THREADS",
            "RAYON_NUM_THREADS",
        ):
            env[variable] = "1"
        env.pop("PYTEST_ADDOPTS", None)
        env.pop("PYTEST_DISABLE_PLUGIN_AUTOLOAD", None)
        command = [
            sys.executable,
            "-B",
            "-m",
            "pytest",
            "--receptor=llm",
            "--import-mode=importlib",
            f"--receptor-events={receipt / 'events.jsonl'}",
            f"--junitxml={receipt / 'junit.xml'}",
            str(mv / CONTRACT),
            *CHECKS,
        ]
        result = subprocess.run(command, cwd=mt, env=env)
        events = receipt / "events.jsonl"
        finish = (
            json.loads(events.read_text().splitlines()[-1]) if events.exists() else {}
        )
        passed = (
            result.returncode == 0
            and finish.get("complete")
            and finish.get("outcome") == "PASS"
        )
        counts = finish.get("counts", {})
        passed = bool(
            passed
            and counts.get("passed") == counts.get("collected")
            and counts.get("passed")
            and not counts.get("deselected")
        )
        report = {
            "molsysmt": args.molsysmt,
            "molsysviewer": args.molsysviewer,
            "trees": [mt_tree, mv_tree],
            "python": sys.version,
            "native": native,
            "command": command,
            "counts": counts,
            "exit_code": result.returncode,
            "passed": passed,
        }
        (receipt / "pair.json").write_text(json.dumps(report, indent=2) + "\n")
        return result.returncode or int(not passed)


if __name__ == "__main__":
    raise SystemExit(main())
