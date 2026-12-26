"""Regression tests for the multiplatform Rust-wheel CI contract."""

import tomllib
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
WORKFLOW = REPO / ".github" / "workflows" / "ci-rust-wheels.yaml"
PYPROJECT = REPO / "pyproject.toml"
TOOLCHAIN = REPO / "rust-toolchain.toml"


def _workflow():
    payload = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    assert isinstance(payload, dict)
    return payload


def test_workflow_builds_every_declared_platform_architecture():
    workflow = _workflow()
    linux = workflow["jobs"]["build-linux"]
    full = workflow["jobs"]["build-full"]
    targets = full["strategy"]["matrix"]["target"]
    observed = {
        (target["name"], target["runner"], target["arch"]) for target in targets
    }
    observed.add(("linux-x86_64", linux["runs-on"], "x86_64"))
    expected = {
        ("linux-x86_64", "ubuntu-24.04", "x86_64"),
        ("linux-aarch64", "ubuntu-24.04-arm", "aarch64"),
        ("macos-arm64", "macos-15", "arm64"),
        ("windows-x86_64", "windows-2022", "AMD64"),
    }
    assert observed == expected
    assert full["if"] == "github.event_name == 'workflow_dispatch'"
    assert full["continue-on-error"] == "${{ matrix.target.experimental }}"
    assert {target["name"]: target["experimental"] for target in targets} == {
        "linux-aarch64": False,
        "macos-arm64": False,
        "windows-x86_64": True,
    }
    assert "if" not in linux


def test_workflow_builds_validates_and_uploads_without_publish_credentials():
    text = WORKFLOW.read_text(encoding="utf-8")
    assert "cibuildwheel==3.4.1" in text
    assert "validate_installed_rust_wheel.py" in text
    assert "actions/upload-artifact@v7" in text
    assert "persist-credentials: false" in text
    assert "pypi" not in text.lower()
    assert "anaconda" not in text.lower()


def test_workflow_enforces_rust_quality_and_dependency_policy():
    workflow = _workflow()
    quality = workflow["jobs"]["rust-quality"]
    assert quality["runs-on"] == "ubuntu-24.04"

    text = WORKFLOW.read_text(encoding="utf-8")
    assert "cargo fmt --manifest-path rust/Cargo.toml --check" in text
    assert "cargo clippy --manifest-path rust/Cargo.toml" in text
    assert "cargo test --manifest-path rust/Cargo.toml" in text
    assert "EmbarkStudios/cargo-deny-action@v2" in text
    assert "manifest-path: rust/Cargo.toml" in text
    assert "--component rustfmt --component clippy" in text


def test_workflow_builds_a_wheel_from_the_validated_sdist():
    workflow = _workflow()
    sdist = workflow["jobs"]["source-distribution"]
    assert sdist["runs-on"] == "ubuntu-24.04"

    text = WORKFLOW.read_text(encoding="utf-8")
    assert "python -m build --sdist --outdir dist" in text
    assert "validate_rust_sdist.py dist" in text
    assert "python -m pip wheel dist/*.tar.gz --no-deps" in text
    assert "validate_rust_wheel.py sdist-wheelhouse" in text
    assert "name: molsysmt-source-distribution" in text


def test_workflow_distinguishes_release_and_experimental_platforms():
    workflow = _workflow()
    linux = workflow["jobs"]["test-linux"]
    installed = workflow["jobs"]["test-full"]
    targets = installed["strategy"]["matrix"]["target"]
    assert {target["name"] for target in targets} == {
        "linux-aarch64",
        "macos-arm64",
        "windows-x86_64",
    }
    assert linux["strategy"]["matrix"]["python"] == ["3.11", "3.12", "3.13", "3.14"]
    assert linux["needs"] == "build-linux"
    assert installed["strategy"]["matrix"]["python"] == ["3.11", "3.12", "3.13", "3.14"]
    assert installed["needs"] == "build-full"
    assert installed["continue-on-error"] == "${{ matrix.target.experimental }}"
    assert {target["name"]: target["experimental"] for target in targets} == {
        "linux-aarch64": False,
        "macos-arm64": False,
        "windows-x86_64": True,
    }

    pull_request = workflow["jobs"]["test-pull-request"]
    assert pull_request["strategy"]["matrix"]["python"] == [
        "3.11",
        "3.12",
        "3.13",
        "3.14",
    ]
    assert pull_request["needs"] == "build-linux"


def test_workflow_validates_the_declared_numpy_floor():
    workflow = _workflow()
    floor = workflow["jobs"]["test-numpy-floor"]
    observed = {
        (entry["python"], entry["numpy"])
        for entry in floor["strategy"]["matrix"]["include"]
    }
    assert observed == {
        ("3.11", "numpy==1.26.4"),
        ("3.12", "numpy==1.26.4"),
        ("3.13", "numpy==2.1.3"),
        ("3.14", "numpy==2.3.2"),
    }
    assert floor["needs"] == "build-linux"


def test_workflow_runs_installed_public_smoke_with_pinned_siblings():
    workflow = _workflow()
    smoke = workflow["jobs"]["test-public-smoke"]
    assert smoke["strategy"]["matrix"]["python"] == ["3.11", "3.12", "3.13", "3.14"]
    assert smoke["needs"] == "build-linux"
    install = next(
        step
        for step in smoke["steps"]
        if step.get("name") == "Install controlled hard dependencies"
    )
    assert "-r devtools/controlled_sources.txt" in install["run"]
    assert "validate_controlled_dependencies.py" in install["run"]
    assert (
        "git+https://github.com/uibcdf/molsysviewer@$MOLSYSVIEWER_SHA" in install["run"]
    )
    assert all("controlled-sources/" not in str(step) for step in smoke["steps"])
    text = WORKFLOW.read_text(encoding="utf-8")
    assert "molsysviewer_sha:" in text
    assert "validate_installed_molsysmt.py" in text
    assert "from argdigest import Domain, UnknownArgumentError" in text
    assert "python -m pip install --no-deps" in text
    assert '"aiohttp>=3.10"' in text
    assert '"anywidget>=0.9.15"' in text


def test_public_wheel_installer_resolves_dependencies_with_frozen_provider_sources():
    steps = _workflow()["jobs"]["test-public-smoke"]["steps"]
    installer = next(
        step for step in steps if "wheelhouse/*.whl" in step.get("run", "")
    )
    commands = installer["run"].splitlines()
    install = next(command for command in commands if "pip install" in command)
    assert "--no-deps" not in install
    assert "--constraint controlled-runtime-constraints.txt" in install
    assert "python -m pip check" in commands
    assert "python devtools/scripts/validate_controlled_dependencies.py" in commands
    preparation = next(
        step
        for step in steps
        if step.get("name") == "Install controlled hard dependencies"
    )
    assert (
        "python -m pip freeze --all > controlled-runtime-constraints.txt"
        in preparation["run"]
    )


def test_cibuildwheel_contract_is_single_cp311_abi3_build():
    config = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))
    cibw = config["tool"]["cibuildwheel"]
    assert cibw["build"] == "cp311-*"
    assert cibw["skip"] == "*-musllinux*"
    assert cibw["linux"]["manylinux-x86_64-image"] == "manylinux_2_28"
    assert cibw["linux"]["manylinux-aarch64-image"] == "manylinux_2_28"
    assert cibw["linux"]["environment"]["RUSTUP_TOOLCHAIN"] == "1.97.1"
    assert cibw["macos"]["environment"]["MACOSX_DEPLOYMENT_TARGET"] == "11.0"
    assert config["tool"]["distutils"]["bdist_wheel"]["py-limited-api"] == ("cp311")
    assert "numpy>=1.26" in config["project"]["dependencies"]
    assert "pyunitwizard>=0.29.2" in config["project"]["dependencies"]
    assert "argdigest>=0.14.0" in config["project"]["dependencies"]
    assert config["tool"]["setuptools"]["packages"]["find"]["include"] == [
        "molsysmt*",
        "molsysviewer_molsysmt",
        "molsysviewer_molsysmt._private*",
    ]


def test_rust_toolchain_is_pinned():
    config = tomllib.loads(TOOLCHAIN.read_text(encoding="utf-8"))
    assert config["toolchain"]["channel"] == "1.97.1"
    assert config["toolchain"]["profile"] == "minimal"
