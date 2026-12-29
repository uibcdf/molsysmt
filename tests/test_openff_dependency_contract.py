"""Testing the optional OpenFF provider contracts."""

import sys
import tomllib
from contextlib import contextmanager
from pathlib import Path

import pytest
from depdigest import DepConfig, dep_digest, get_info, temporary_package_config
from depdigest.core import checker
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name
from packaging.version import Version

from devtools.scripts.audit_dependency_contract import audit
from devtools.scripts.validate_dependencies import SOFT_DEPENDENCIES
from molsysmt._depdigest import LIBRARIES

REPO = Path(__file__).resolve().parents[1]


@contextmanager
def _absent_provider(monkeypatch, capability):
    """Exercise discovery and guarded calls with one optional module unavailable."""
    with monkeypatch.context() as patch:
        patch.setitem(sys.modules, capability, None)
        checker.is_installed.cache_clear()
        try:
            yield
        finally:
            checker.is_installed.cache_clear()


def test_openff_runtime_bounds_are_in_ci_and_development_environments():
    contract = tomllib.loads((REPO / "devtools/dependency_contract.toml").read_text())
    environments = {entry["path"]: entry for entry in contract["environments"]}
    for relative_path in (
        "devtools/conda-envs/test_env.yaml",
        "devtools/conda-envs/development_env.yaml",
    ):
        assert {"openff.toolkit", "openff.units"} <= set(
            environments[relative_path]["conda_provider_required"]
        )
    assert audit(REPO) == []


def test_openff_runtime_bounds_are_noninstaller_provider_requirements():
    payload = tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))
    providers = payload["tool"]["molsysmt"]["provider-requirements"]
    installers = {
        canonicalize_name(Requirement(raw).name)
        for group in [
            payload["project"]["dependencies"],
            *payload["project"]["optional-dependencies"].values(),
        ]
        for raw in group
    }
    assert installers.isdisjoint(
        {
            "openff-interchange",
            "openff-interchange-base",
            "openff-toolkit",
            "openff-toolkit-base",
            "openff-units",
        }
    )
    for capability, name, minimum in (
        ("openff.interchange", "openff-interchange", "0.5.5"),
        ("openff.toolkit", "openff-toolkit", "0.17.1"),
        ("openff.units", "openff-units", "0.3.0"),
    ):
        requirement = Requirement(providers[capability])
        assert requirement.name == name
        assert requirement.marker is None
        assert not requirement.extras
        assert requirement.url is None
        assert any(
            spec.operator in {">=", ">"} and Version(spec.version) >= Version(minimum)
            for spec in requirement.specifier
        )


@pytest.mark.parametrize(
    ("capability", "package"),
    [
        ("openff.interchange", "openff-interchange-base"),
        ("openff.toolkit", "openff-toolkit-base"),
        ("openff.units", "openff-units"),
    ],
)
def test_absent_openff_provider_reports_its_supported_conda_route(
    monkeypatch, capability, package
):
    metadata = LIBRARIES[capability]
    assert metadata == {
        "type": "soft",
        "pypi": None,
        "conda": package,
        "channel": "conda-forge",
    }

    def operation():
        raise AssertionError("an absent provider must not execute its consumer")

    operation.__module__ = "openff_acquisition_probe.consumer"
    guarded = dep_digest(capability)(operation)
    with (
        _absent_provider(monkeypatch, capability),
        temporary_package_config(
            "openff_acquisition_probe", DepConfig(libraries={capability: metadata})
        ),
    ):
        info = get_info("openff_acquisition_probe", format="dict")["dependencies"][0]
        with pytest.raises(ImportError) as missing:
            guarded()
    command = f"conda install -c conda-forge {package}"
    assert info["installed"] is False
    assert info["package_name"] == {"pypi": None, "conda": package}
    assert info["install"] == {"pypi": None, "conda": command}
    assert command in str(missing.value)
    assert "pip install" not in str(missing.value)


def test_interchange_transfer_checks_its_optional_provider_before_reading(monkeypatch):
    import molsysmt as msm
    from molsysmt._private.smonitor import LibraryNotFoundError

    with (
        _absent_provider(monkeypatch, "openff.interchange"),
        pytest.raises(
            LibraryNotFoundError,
            match="conda install -c conda-forge openff-interchange-base",
        ),
    ):
        msm.third_party.openff.get_particle_parameters(
            None, None, atom_to_particle=None
        )


def test_dependency_validator_reads_openff_from_the_normative_registry():
    assert {"openff", "rdkit"} <= SOFT_DEPENDENCIES
