"""Exercise the distinction between installed bytes, package contents and compression."""

import io
import json
import subprocess
import tarfile
import zipfile

import pytest

from devtools.scripts import verify_molsysmt_conda_build as checker

pytestmark = pytest.mark.skipif(
    "zst" not in tarfile.TarFile.OPEN_METH, reason="Archive reader uses Python 3.14"
)


def tiny_package(path, module=b"original", comment=b"", mtime=0):
    index = dict(name="molsysmt", version="0.24.0.dev0", build="local")
    with zipfile.ZipFile(path, "w") as package:
        package.comment = comment
        package.writestr("metadata.json", json.dumps({"conda_pkg_format_version": 2}))
        for component, filename, contents in (
            ("info", "info/index.json", json.dumps(index).encode()),
            ("pkg", "site-packages/molsysmt/__init__.py", module),
        ):
            data = io.BytesIO()
            with tarfile.open(fileobj=data, mode="w:zst") as tar:
                entry = tarfile.TarInfo(filename)
                entry.size = len(contents)
                entry.mtime = mtime
                tar.addfile(entry, io.BytesIO(contents))
            package.writestr(f"{component}-molsysmt.tar.zst", data.getvalue())
    return index


def test_comparison_locates_inner_change_and_outer_metadata(tmp_path):
    left, right = tmp_path / "a.conda", tmp_path / "b.conda"
    tiny_package(left)
    right.write_bytes(left.read_bytes())
    assert checker.compare(left, right)["byte_identical"]
    with zipfile.ZipFile(right, "a") as package:
        package.comment = b"repacked"
    result = checker.compare(left, right)
    assert not result["byte_identical"]
    assert result["changed_components"] == result["changed_members"] == []
    assert result["changed_payload_members"] == []
    assert result["header_only_member_count"] == 0
    tiny_package(right, module=b"updated", mtime=3.5)
    result = checker.compare(left, right)
    assert result["changed_components"] == ["info", "pkg"]
    assert result["changed_members"] == [
        "info/info/index.json",
        "pkg/site-packages/molsysmt/__init__.py",
    ]
    assert result["changed_payload_members"] == [
        "pkg/site-packages/molsysmt/__init__.py"
    ]
    assert result["header_only_member_count"] == 1
    assert result["header_only_field_counts"] == {"mtime": 1, "pax_headers": 1}


def test_matching_record_without_matching_imported_bytes_fails(tmp_path, monkeypatch):
    import sys
    from pathlib import Path

    package = tmp_path / "molsysmt.conda"
    index = tiny_package(package)
    record = dict(index, fn=package.name, sha256=checker.file_hash(package))
    probe = {
        "package": record,
        "imported_version": index["version"],
        "distribution_version": index["version"],
        "files": {"site-packages/molsysmt/__init__.py": {"sha256": "a" * 64}},
    }
    monkeypatch.setattr(
        checker.subprocess,
        "run",
        lambda *a, **kw: subprocess.CompletedProcess(
            [], 0, stdout=json.dumps(probe), stderr=""
        ),
    )
    with pytest.raises(ValueError, match="Installed bytes differ"):
        checker.verify(package, Path(sys.executable))
