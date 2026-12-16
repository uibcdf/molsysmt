"""Replay the 16 December mechanics checkpoint using committed sources.

Run with python -IBS from the repository root on Linux x86-64. See
devguide/development_plan_0_24_0.md for the required sibling clones,
interpreter and wheel. The checkout under development stays untouched.
"""

import hashlib
import os
import subprocess
import sys
import sysconfig
import tempfile
import zipfile
from pathlib import Path
from xml.etree import ElementTree

revision = "a3bbbc18878ffee42a2d6d591dca02378197f078"
sources = {
    "recorda": ("90017534c0d4019111f143f5b25c0301a901bb5a", "src/recorda"),
    "smonitor": ("a6cc25329377e010f1f6cf31986322e1ea11691e", "smonitor"),
    "argdigest": ("81f1c55e59a00f5afa3d5469b43cb23fc53833fe", "argdigest"),
    "depdigest": ("5ef6b22c8dc1ddec99cf33f030d9ec70d693bc4b", "depdigest"),
    "pyunitwizard": ("e26492d6eace02d64307b99e214d533be41fffe6", "pyunitwizard"),
    "ackredit": ("a95a95beece69748e1d5c5d936a7d4e58a1e786a", "ackredit"),
    "pytest-receptor": ("894c3b65df7f4c9afcc1c720994c5e848da01c3c", "pytest_receptor"),
}
targets = """
tests/native/test_mechanical_parameter_sets.py
tests/native/test_particle_parameters.py
tests/native/test_bonded_terms.py
tests/native/test_particle_geometry.py
tests/form/file_h5msm/test_saved_parameter_sets.py
tests/basic/test_mechanics_read_write.py
tests/third_party/openmm/test_rigid_water.py
""".split()


def export(source, ref, dest, paths):
    with subprocess.Popen(
        ["git", "archive", ref, *paths], cwd=source, stdout=subprocess.PIPE
    ) as archive:
        subprocess.run(["tar", "xf", "-"], cwd=dest, stdin=archive.stdout, check=True)
        if archive.wait():
            raise RuntimeError(source)


def main():
    if not (
        sys.flags.isolated
        and sys.flags.no_site
        and sys.flags.dont_write_bytecode
        and __debug__
    ):
        raise SystemExit(
            "Use python -IBS devtools/scripts/replay_mechanics_20261216.py from the checkout root."
        )

    repo = Path.cwd()
    site = Path(os.environ.get("MOLI_DATA_ROOT", "/fast_data_2/MolI"))
    assets = site / "molsysmt/local_data/qualification/0.24/installed-pair-600e76ad4"
    wheel = assets / "molsysmt-0.23.0+1132.g600e76ad4-cp311-abi3-linux_x86_64.whl"
    with wheel.open("rb") as stream:
        assert hashlib.file_digest(stream, "sha256").hexdigest() == (
            "04ba05b4182d1e94125e7196df0dfd1adf1c30a5f41bebb18423bc9d26ac3e6d"
        )
    assert subprocess.check_output(
        ["git", "rev-parse", revision + ":rust"]
    ).strip() == (b"298cdaead60a5710551d575cb0e30eb04317b319")

    for name, (ref, _) in sources.items():
        if not (repo.parent / name / ".git").exists():
            raise FileNotFoundError(
                f"Expected sibling checkout {name} containing {ref}"
            )
    with tempfile.TemporaryDirectory(prefix="msm-replay-") as work:
        root = Path(work).resolve()
        tree, deps = root / "tree", root / "deps"
        tree.mkdir()
        deps.mkdir()
        export(
            repo,
            revision,
            tree,
            ["molsysmt", "tests", "conftest.py", "pytest.ini", "pyproject.toml"],
        )
        for name, (ref, package) in sources.items():
            export(repo.parent / name, ref, deps, [package])
        member = "molsysmt/_rust.abi3.so"
        with zipfile.ZipFile(wheel) as archive:
            native = archive.read(member)
        assert hashlib.sha256(native).hexdigest() == (
            "92075d18e0037f8f8e9ebc929d0c2afb7c68912f8c5c4c46834ad8f44cba89d9"
        )
        (tree / member).write_bytes(native)
        os.environ.pop("PYTEST_ADDOPTS", None)
        os.environ.update(
            PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
            OPENMM_CPU_THREADS="1",
            OMP_NUM_THREADS="1",
            OPENBLAS_NUM_THREADS="1",
            MKL_NUM_THREADS="1",
            CUDA_VISIBLE_DEVICES="",
            RECORDA_JOURNAL_DIR=str(root / "journals"),
            XDG_CACHE_HOME=str(root / "cache"),
        )
        sys.path[:0] = [str(tree), str(deps), str(deps / "src")]
        sys.path.append(sysconfig.get_path("platlib"))
        os.chdir(tree)
        try:
            import pytest

            result = pytest.main(
                [
                    "-p",
                    "pytest_receptor.plugin",
                    "--receptor=llm",
                    "--tb=short",
                    "--junitxml=report.xml",
                    "--basetemp=" + str(root / "pytest"),
                    *targets,
                ]
            )
            if result:
                raise SystemExit(result)
            suite = ElementTree.parse("report.xml").find("testsuite")
            assert suite.get("tests") == "247" and suite.get("skipped") == "0"
            packages = {"molsysmt"} | {Path(v[1]).name for v in sources.values()}
            loaded = {
                k: Path(v.__file__).resolve()
                for k, v in list(sys.modules.items())
                if k.split(".")[0] in packages and getattr(v, "__file__", None)
            }
            assert packages <= loaded.keys() and "molsysmt._rust" in loaded
            for name, path in loaded.items():
                base = tree if name.split(".")[0] == "molsysmt" else deps
                assert path.is_relative_to(base), (name, path)
            print("Checked module origins", len(loaded))
        finally:
            os.chdir(repo)


if __name__ == "__main__":
    main()
