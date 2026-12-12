"""Exercise provenance with small files in an isolated Python prefix."""

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from textwrap import dedent
from venv import EnvBuilder
from zipfile import ZipFile

import pytest

from tests.molsysviewer_molsysmt import installed_jupyter_inputs as inputs


@pytest.fixture
def installed_prefix(tmp_path):
    # These are provenance fixtures, not release artifacts or molecular tests.
    prefix = tmp_path / "installed"
    builder = EnvBuilder(with_pip=False)
    builder.create(prefix)
    executable = Path(builder.ensure_directories(prefix).env_exe)
    site = Path(
        subprocess.check_output(
            [
                str(executable),
                "-I",
                "-c",
                "import sysconfig; print(sysconfig.get_path('purelib'))",
            ],
            text=True,
            timeout=30,
        ).strip()
    )
    (prefix / "conda-meta").mkdir()
    runtime = b"// packaged test runtime\n"
    packages = {
        "molsysmt": {
            "molsysmt/__init__.py": b"from ._helper import VALUE\n",
            "molsysmt/_rust.py": b"",
            "molsysmt/_helper.py": b"VALUE = 1\n",
            "molsysmt/_optional.py": b"OPTIONAL = True\n",
            "molsysviewer_molsysmt/__init__.py": b"",
            "molsysviewer_molsysmt/tools.py": b"",
        },
        "molsysviewer": {
            "molsysviewer/__init__.py": b"",
            "molsysviewer/viewer.js": runtime,
            "molsysviewer/widget.py": (
                "from pathlib import Path\n"
                "_VIEWER_JS_PATH = Path(__file__).with_name('viewer.js')\n"
                "class MolSysViewerWidget:\n"
                f"    _viewer_js_digest = {hashlib.sha256(runtime).hexdigest()!r}\n"
            ).encode(),
        },
    }
    receipt = {
        "schema": "molsysmt.installed-conda-pair@1",
        "candidate_sha": "a" * 40,
        "run_id": 1,
        "run_attempt": 1,
        "python": f"{sys.version_info.major}.{sys.version_info.minor}",
        "packages": {},
    }
    for name, files in packages.items():
        metadata = site / f"{name}-1.0.0.dist-info"
        metadata.mkdir(parents=True)
        (metadata / "METADATA").write_text(f"Name: {name}\nVersion: 1.0.0\n")
        entries = []
        for relative, payload in files.items():
            path = site / relative
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(payload)
            entries.append(
                {
                    "_path": path.relative_to(prefix).as_posix(),
                    "sha256_in_prefix": hashlib.sha256(payload).hexdigest(),
                }
            )
        build = "pyabi3habcd_0" if name == "molsysmt" else "py_0"
        channel = "https://conda.anaconda.org/uibcdf/label/staging"
        filename = f"{name}-1.0.0-{build}.conda"
        artifact = {
            "channel": channel,
            "url": f"{channel}/linux-64/{filename}",
            "fn": filename,
            "sha256": "b" * 64,
        }
        receipt["packages"][name] = artifact
        record = {
            **artifact,
            "build": build,
            "depends": ["python", "cpython", "_python_abi3_support", "py-mmcif"],
            "paths_data": {"paths": entries},
        }
        path = prefix / "conda-meta" / f"{name}-1.0.0-{build}.json"
        path.write_text(json.dumps(record))
    receipt_path = tmp_path / "pair.json"
    receipt_path.write_text(json.dumps(receipt))
    return executable, site, receipt_path


@pytest.fixture(params=["conda", "wheel"])
def installed_pair(installed_prefix, request):
    executable, site, receipt = installed_prefix
    if request.param == "conda":
        return installed_prefix
    if sys.platform != "linux":
        pytest.skip("The installed wheel receiver targets Linux.")
    pair = {
        "schema": "molsysmt.installed-wheel-pair@1",
        "python": f"{sys.version_info.major}.{sys.version_info.minor}",
        "packages": {},
    }
    owners = {
        "molsysmt": ("molsysmt", "molsysviewer_molsysmt"),
        "molsysviewer": ("molsysviewer",),
    }
    for name, directory_names in owners.items():
        path = receipt.parent / f"{name}-1.0.0-py3-none-any.whl"
        with ZipFile(path, "w") as wheel:
            wheel.write(
                site / f"{name}-1.0.0.dist-info/METADATA",
                f"{name}-1.0.0.dist-info/METADATA",
            )
            for directory in directory_names:
                for module in (site / directory).iterdir():
                    wheel.write(module, module.relative_to(site))
        pair["packages"][name] = {
            "path": str(path),
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "source_sha": "a" * 40,
        }
    receipt.write_text(json.dumps(pair))
    return executable, site, receipt


def _kernel(executable, receipt, commands, *, pythonpath=None):
    body = (
        "import runpy, sys\nfrom pathlib import Path\n"
        f"tools = runpy.run_path({str(Path(inputs.__file__).resolve())!r})\n"
        f"pair = tools['read_pair_receipt'](Path({str(receipt)!r}))\n"
        "checker = tools['InstalledPair'](pair)\n" + dedent(commands)
    )
    env = os.environ.copy()
    if pythonpath is not None:
        env["PYTHONPATH"] = str(pythonpath)
    return subprocess.run(
        [str(executable), "-I", "-c", body],
        cwd=receipt.parent,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )


def _probe(executable, receipt, *, followup="", pythonpath=None):
    return _kernel(
        executable,
        receipt,
        "record = checker.record\n"
        "startup = record(Path('startup.json'))\n"
        "paths_before = list(sys.path)\n"
        "tools['expose_test_fixtures']()\n"
        "import tests.molsysviewer_molsysmt\n"
        "assert paths_before == sys.path\n" + followup,
        pythonpath=pythonpath,
    )


def test_passive_host_checks_required_files_without_loading_addon_or_lazy_helper(
    installed_pair,
):
    executable, site, receipt = installed_pair
    run = _kernel(
        executable,
        receipt,
        """
        import importlib.util
        required = ("molsysmt", "molsysmt._rust", "molsysviewer", "molsysviewer.widget")
        import molsysmt._rust, molsysviewer.widget
        spec = importlib.util.find_spec("molsysmt._optional")
        spec.loader = importlib.util.LazyLoader(spec.loader)
        lazy = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = lazy
        spec.loader.exec_module(lazy)
        before = set(sys.modules)
        assert "molsysviewer_molsysmt" not in before
        checker.record_loaded(Path("host.json"), required_modules=required)
        assert "OPTIONAL" not in object.__getattribute__(lazy, "__dict__")
        assert not any(name.startswith(("molsysmt", "molsysviewer")) for name in set(sys.modules) - before)
    """,
    )
    assert run.returncode == 0, run.stderr
    data = json.loads((receipt.parent / "host.json").read_text())
    assert data["schema"] == "molsysmt.installed-jupyter-loaded@1"
    assert set(data["modules"]) == {
        "molsysmt",
        "molsysmt._rust",
        "molsysviewer",
        "molsysviewer.widget",
    }
    assert "molsysviewer_molsysmt" not in data["loaded_modules"]
    assert data["loaded_modules"]["molsysmt._optional"]["origin"] == str(
        site / "molsysmt/_optional.py"
    )
    assert data["runtime"]["origin"] == str(site / "molsysviewer/viewer.js")


def test_passive_recovery_allows_new_imports_but_cannot_qualify_addon(installed_pair):
    executable, _, receipt = installed_pair
    run = _kernel(
        executable,
        receipt,
        """
        cold = checker.record_loaded(Path("cold.json"))
        assert not cold["loaded_modules"] and cold["runtime"] is None
        import molsysmt
        start = checker.record_loaded(Path("start.json"), baseline=cold)
        assert start["runtime"] is None and "molsysviewer" not in sys.modules
        import molsysmt._rust, molsysviewer.widget, molsysviewer_molsysmt.tools
        checker.record_loaded(Path("end.json"), baseline=start)
        checker.record(Path("full.json"))
    """,
    )
    assert run.returncode == 0, run.stderr
    start, end, full = (
        json.loads((receipt.parent / f"{name}.json").read_text())
        for name in ("start", "end", "full")
    )
    assert end["loaded_modules"] == full["loaded_modules"]
    assert end["runtime"] == full["runtime"]
    assert start["loaded_modules"].keys() < end["loaded_modules"].keys()
    inputs.verify_installed_recovery(start, end, loaded_only=True)
    with pytest.raises(RuntimeError, match="Expected .*inputs@2"):
        inputs.verify_installed_recovery(end, end)
    with pytest.raises(RuntimeError, match="Expected .*loaded@1"):
        inputs.verify_installed_recovery(start, full, loaded_only=True)
    with pytest.raises(RuntimeError, match="Incomplete installed add-on"):
        inputs.verify_installed_recovery(full, dict(full, modules={}))
    with pytest.raises(RuntimeError, match="Inconsistent widget runtime"):
        inputs.verify_installed_recovery(
            start, dict(end, runtime=None), loaded_only=True
        )


@pytest.mark.parametrize(
    ("action", "error"),
    [
        ("del sys.modules['molsysmt._helper']", "identity changed"),
        (
            "molsysmt._helper.__file__ = 'checkout.py'",
            "resolves outside the installed package",
        ),
        (
            "Path(molsysmt._helper.__file__).write_text('changed')",
            "molsysmt._helper does not match",
        ),
        (
            "molsysviewer.widget._VIEWER_JS_PATH.write_text('changed')",
            "molsysviewer does not match",
        ),
        (
            "molsysviewer.widget.MolSysViewerWidget._viewer_js_digest = 'bad'",
            "runtime served by the widget differs",
        ),
        ("start['kernel_pid'] += 1", "identity changed"),
        (
            "start['pair']['packages']['molsysmt']['sha256'] = '0' * 64",
            "identity changed",
        ),
    ],
)
def test_passive_recovery_rejects_changed_evidence(installed_pair, action, error):
    executable, _, receipt = installed_pair
    run = _kernel(
        executable,
        receipt,
        f"""
        import molsysmt, molsysviewer.widget
        start = checker.record_loaded(Path("start.json"))
        {action}
        checker.record_loaded(Path("end.json"), baseline=start)
    """,
    )
    assert run.returncode != 0 and error in run.stderr
    assert (receipt.parent / "start.json").is_file()
    assert not (receipt.parent / "end.json").exists()


def test_passive_observer_refuses_unloaded_requirement_without_importing_it(
    installed_pair,
):
    executable, _, receipt = installed_pair
    run = _kernel(
        executable,
        receipt,
        """
        import molsysmt
        try:
            checker.record_loaded(Path("host.json"), required_modules=("molsysviewer_molsysmt.tools",))
        finally:
            assert "molsysviewer_molsysmt" not in sys.modules
    """,
    )
    assert run.returncode != 0
    assert "molsysviewer_molsysmt.tools is not loaded" in run.stderr
    assert not (receipt.parent / "host.json").exists()


def test_isolated_installed_receiving_records_start_and_recovery(installed_pair):
    executable, site, receipt = installed_pair
    # Even a checkout on PYTHONPATH and in the working directory cannot be used.
    poison = receipt.parent / "molsysmt"
    poison.mkdir()
    (poison / "__init__.py").write_text("raise AssertionError('checkout selected')\n")
    run = _probe(
        executable,
        receipt,
        pythonpath=poison.parent,
        followup=(
            "import molsysmt._optional\n"
            "record(Path('recovered.json'), baseline=startup)\n"
        ),
    )
    assert run.returncode == 0, run.stderr
    start = json.loads((receipt.parent / "startup.json").read_text())
    recovered = json.loads((receipt.parent / "recovered.json").read_text())
    assert recovered["kernel_pid"] == start["kernel_pid"]
    assert "molsysmt._optional" not in start["loaded_modules"]
    assert "molsysmt._optional" in recovered["loaded_modules"]
    assert "molsysmt._helper" in start["loaded_modules"]
    assert start["runtime"]["origin"] == str(site / "molsysviewer/viewer.js")
    assert start["pair"] == json.loads(receipt.read_text())
    assert set(start["modules"]) == set(inputs._MODULE_OWNERS)


@pytest.mark.parametrize("when", ["startup", "recovery"])
def test_changed_loaded_helper_is_rejected(installed_pair, when):
    executable, site, receipt = installed_pair
    helper = site / "molsysmt/_helper.py"
    followup = ""
    if when == "startup":
        helper.write_text("VALUE = 2\n")
    else:
        followup = (
            f"Path({str(helper)!r}).write_text('VALUE = 2\\n')\n"
            "record(Path('recovered.json'), baseline=startup)\n"
        )
    run = _probe(executable, receipt, followup=followup)
    assert run.returncode != 0
    assert "molsysmt._helper does not match its installed" in run.stderr
    assert not (receipt.parent / "recovered.json").exists()
    assert (receipt.parent / "startup.json").exists() == (when == "recovery")


def test_receipt_rejects_wrong_artifact_digest(installed_pair):
    executable, _, receipt = installed_pair
    pair = json.loads(receipt.read_text())
    pair["packages"]["molsysmt"]["sha256"] = "c" * 64
    receipt.write_text(json.dumps(pair))
    run = _probe(executable, receipt)
    assert run.returncode != 0
    expected = (
        "The molsysmt wheel does not match its receipt SHA-256"
        if pair["schema"] == "molsysmt.installed-wheel-pair@1"
        else "Installed molsysmt does not match the exact Conda pair receipt"
    )
    assert expected in run.stderr


@pytest.mark.parametrize(
    ("contamination", "error"),
    [
        ("editable", "molsysmt is an editable installation"),
        ("checkout", "molsysmt resolves outside the installed package"),
        (
            "replaced-module",
            "molsysviewer_molsysmt.tools does not match its installed Conda file hash",
        ),
        (
            "changed-runtime",
            "molsysviewer does not match its installed Conda file hash",
        ),
    ],
)
def test_contamination_is_rejected(installed_prefix, contamination, error):
    executable, site, receipt = installed_prefix
    followup = ""
    if contamination == "editable":
        (site / "molsysmt-1.0.0.dist-info/direct_url.json").write_text(
            json.dumps({"url": receipt.parent.as_uri(), "dir_info": {"editable": True}})
        )
    elif contamination == "checkout":
        checkout = receipt.parent / "checkout"
        package = checkout / "molsysmt"
        package.mkdir(parents=True)
        (package / "__init__.py").write_text(
            "raise AssertionError('checkout selected')\n"
        )
        (site / "checkout.pth").write_text(
            f"import sys; sys.path.insert(0, {str(checkout)!r})\n"
        )
    elif contamination == "replaced-module":
        (site / "molsysviewer_molsysmt/tools.py").write_text("changed = True\n")
    elif contamination == "changed-runtime":
        followup = (
            f"Path({str(site / 'molsysviewer/viewer.js')!r}).write_text('changed')\n"
            "record(Path('recovered.json'), baseline=startup)\n"
        )
    run = _probe(executable, receipt, followup=followup)
    assert run.returncode != 0
    assert error in run.stderr
    assert not (receipt.parent / "recovered.json").exists()
    assert (receipt.parent / "startup.json").exists() == (
        contamination == "changed-runtime"
    )


@pytest.mark.parametrize(
    ("scenario", "recovery_cell", "output_name"),
    [
        ("continuous-session", 4, "kernel-installed-inputs-recovered.json"),
        (
            "prolonged-session",
            3,
            "kernel-installed-inputs-recovered-{_long_cycle}.json",
        ),
    ],
)
def test_launcher_isolates_installed_kernel_and_checks_recovery(
    installed_pair, tmp_path, monkeypatch, scenario, recovery_cell, output_name
):
    from tests.molsysviewer_molsysmt import system_panel_jupyter as launcher

    _, _, receipt = installed_pair
    output = tmp_path / "launcher"
    monkeypatch.syspath_prepend(str(Path(launcher.__file__).parent))
    monkeypatch.setenv("PYTHONPATH", str(tmp_path / "foreign"))
    monkeypatch.delenv("MOLSYSVIEWER_TRACE_JUPYTER_STARTUP", raising=False)
    monkeypatch.setattr(launcher, "_node_version", lambda _: "v24.0.0")
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "receiving",
            "--node",
            sys.executable,
            "--viewer-root",
            str(tmp_path),
            "--output",
            str(output),
            "--scenario",
            scenario,
            "--installed-pair-receipt",
            str(receipt),
        ],
    )

    class InspectedLaunch(Exception):
        pass

    def inspect_server(command, *, env, **_):
        assert command[:4] == [sys.executable, "-I", "-m", "jupyterlab"]
        assert "PYTHONPATH" not in env
        kernel = json.loads((output / "data/kernels/receiving/kernel.json").read_text())
        assert kernel["argv"][:4] == [sys.executable, "-I", "-m", "ipykernel_launcher"]
        assert kernel["env"] == {}
        notebook = json.loads((output / "notebooks/system.ipynb").read_text())
        assert "kernel-installed-inputs.json" in "".join(notebook["cells"][0]["source"])
        recovery = "".join(notebook["cells"][recovery_cell]["source"])
        assert output_name in recovery
        assert "baseline=_installed_baseline" in recovery
        raise InspectedLaunch

    monkeypatch.setattr(launcher.subprocess, "Popen", inspect_server)
    with pytest.raises(InspectedLaunch):
        launcher.main()
    assert not (output / "settings.json").exists()
