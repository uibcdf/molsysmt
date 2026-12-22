"""Regression tests for the MolSysMT Rust source-distribution validator."""

import tarfile
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import pytest

from devtools.scripts.viewer_tools_contract import TOOLS_FILES

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "validate_rust_sdist.py"
SPEC = spec_from_file_location("validate_rust_sdist", SCRIPT)
MODULE = module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


def _write_sdist(path, *, omit=(), extras=(), directories=()):
    root = "molsysmt-1.0.0"
    required = (MODULE.REQUIRED_SUFFIXES | TOOLS_FILES) - set(omit)
    with tarfile.open(path, mode="w:gz") as archive:
        for name in directories:
            directory = tarfile.TarInfo(f"{root}/{name}")
            directory.type = tarfile.DIRTYPE
            archive.addfile(directory)
        for name in sorted(required | {"rust/src/geometry.rs"} | set(extras)):
            source = path.parent / name.replace("/", "_")
            source.write_bytes(b"test")
            archive.add(source, arcname=f"{root}/{name}")


def test_valid_sdist_passes(tmp_path):
    archive = tmp_path / "molsysmt-1.0.0.tar.gz"
    _write_sdist(archive)
    assert MODULE.validate_sdist(archive) == []


@pytest.mark.parametrize("required_file", ["rust/Cargo.toml", "rust/build.rs"])
def test_missing_required_rust_source_fails(tmp_path, required_file):
    archive = tmp_path / "molsysmt-1.0.0.tar.gz"
    _write_sdist(archive, omit={required_file})
    problems = MODULE.validate_sdist(archive)
    assert any(required_file in problem for problem in problems)


def test_cache_and_binary_artifacts_fail(tmp_path):
    archive = tmp_path / "molsysmt-1.0.0.tar.gz"
    _write_sdist(
        archive,
        extras={
            "molsysmt/.pytest_cache/v/cache/nodeids",
            "molsysmt/lib/__pycache__/kernel.pyc",
            "rust/target/release/libmolsysmt.so",
        },
    )
    problems = MODULE.validate_sdist(archive)
    assert any("artifacts are present" in problem for problem in problems)


def test_unexpected_top_level_source_fails(tmp_path):
    archive = tmp_path / "molsysmt-1.0.0.tar.gz"
    _write_sdist(archive, extras={"tests/test_accidental.py"})
    problems = MODULE.validate_sdist(archive)
    assert any("unexpected top-level" in problem for problem in problems)


def test_retired_addon_source_fails(tmp_path):
    archive = tmp_path / "molsysmt-1.0.0.tar.gz"
    _write_sdist(archive, extras={"molsysviewer_molsysmt/runtime.py"})
    assert any(
        "retired or unreviewed" in problem for problem in MODULE.validate_sdist(archive)
    )


def test_addon_cache_is_rejected_even_when_its_source_is_reviewed(tmp_path):
    from importlib.util import cache_from_source

    archive = tmp_path / "molsysmt-1.0.0.tar.gz"
    _write_sdist(archive, extras={cache_from_source("molsysviewer_molsysmt/tools.py")})
    problems = MODULE.validate_sdist(archive)
    assert any("artifacts are present" in problem for problem in problems)
    assert any("retired or unreviewed" in problem for problem in problems)


@pytest.mark.parametrize("suffix", ["", "/"])
def test_real_addon_directories_are_not_unreviewed_files(tmp_path, suffix):
    archive = tmp_path / "molsysmt-1.0.0.tar.gz"
    directories = [
        "molsysviewer_molsysmt" + suffix,
        "molsysviewer_molsysmt/_private" + suffix,
        "molsysviewer_molsysmt/_private/argument" + suffix,
        "molsysviewer_molsysmt/_private/function" + suffix,
    ]
    _write_sdist(archive, directories=directories)
    assert MODULE.validate_sdist(archive) == []
    _write_sdist(
        archive, directories=directories, extras={"molsysviewer_molsysmt/runtime.py"}
    )
    assert any("retired or unreviewed" in p for p in MODULE.validate_sdist(archive))


@pytest.mark.parametrize(
    "name",
    [
        "rust/Cargo.toml",
        "molsysviewer_molsysmt/tools.py",
        "molsysviewer_molsysmt/_supported.py",
    ],
)
def test_directory_cannot_satisfy_a_required_file(tmp_path, name):
    archive = tmp_path / "molsysmt-1.0.0.tar.gz"
    _write_sdist(archive, omit={name}, directories=[name])
    assert any(name in p and "missing" in p for p in MODULE.validate_sdist(archive))
