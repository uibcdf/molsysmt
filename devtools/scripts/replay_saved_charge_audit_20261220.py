"""Replay saved-charge preservation on both sides of MolSysMT #764."""

import hashlib
import json
import os
import platform
import subprocess
import sys
import sysconfig
import tempfile
import zipfile
from collections import Counter
from importlib import import_module
from pathlib import Path

_FIRST = "02d55b6a787960d43cccdaa47d309bf3b93ebb0c"
_BEFORE = "32de0190f5f6f0d4db2ca3c32ffc24edaceb9c6b"
_FIX = "32407d9675885f00957ebbdaa62149778d2c30bf"
_RUST = "298cdaead60a5710551d575cb0e30eb04317b319"
_ROUTES = ("constructor", "property", "set", "set_parameters")
_ORDER = (2, 0, 1)
_EXPECTED = (0.75, -0.50, -0.25)
_COULOMB_PER_E = 1.602176634e-19
_WHEEL = "molsysmt-0.23.0+1132.g600e76ad4-cp311-abi3-linux_x86_64.whl"
_PANEL_MANIFEST = "cf682006e41f620f65c9c85ef645102a74f235fb4ef39b47f758f20b9768a189"
_RETAINED_MANIFEST = "c7b0de5a1d1c3bc808bad75cdc8f2005e3bfe799ac4d9c57789595507117f85e"


def _digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _inspect_archives(repo, site):
    """Inspect the registered H5MSM mechanics headers, without scanning trees."""
    import h5py

    inventories = []
    root = site / "bindingmt/local_data"
    for directory, prefix, expected in (
        (
            "redocking-panel-0.4.0-20261201",
            "redocking-panel-0.4.0-20261201",
            _PANEL_MANIFEST,
        ),
        ("validation-data-2026-12-04", ".", _RETAINED_MANIFEST),
    ):
        manifest = root / directory / "manifest.json"
        assert _digest(manifest) == expected, manifest
        files = json.loads(manifest.read_text())["files"]
        members = [root / prefix / name for name in files if name.endswith(".h5msm")]
        inventories.append((f"bindingmt/{directory}", root, members, expected))

    root = site / "molsysmt/local_data"
    pins = repo / "devtools/data/shared_development_data.sha256"
    members = []
    for line in pins.read_text().splitlines():
        expected, name = line.split("  ", 1)
        manifest = root / name
        assert _digest(manifest) == expected, manifest
        for record in manifest.read_text().splitlines():
            _, member = record.split("  ", 1)
            if member.endswith(".h5msm"):
                members.append(manifest.parent / member)
    inventories.append(("molsysmt/registered-data", root, members, _digest(pins)))
    output = {}
    for dataset, root, members, manifest_sha256 in inventories:
        counts = Counter()
        candidates = []
        for path in sorted(members):
            assert path.resolve().is_relative_to(root.resolve()), path
            with h5py.File(path, "r") as stored:
                group = stored.get("molecular_mechanics")
                schema = (
                    "absent" if group is None else str(group.attrs["schema_version"])
                )
                counts[schema] += 1
                if schema not in ("absent", "1"):
                    candidates.append(path.relative_to(root).as_posix())
        output[dataset] = dict(
            manifest_sha256=manifest_sha256,
            mechanics_headers=dict(counts),
            saved_set_candidates=candidates,
        )
    return output


def _produce(tree, dependencies, artifact_dir, revision):
    sys.path[:0] = [
        tree,
        str(Path(dependencies) / "src"),
        dependencies,
        sysconfig.get_path("platlib"),
    ]
    import numpy as np
    import recorda

    import molsysmt as msm
    from molsysmt.native import MolecularMechanics, MolSys

    assert Path(msm.__file__).is_relative_to(tree)
    rust = import_module("molsysmt._rust")
    assert Path(rust.__file__).is_relative_to(tree)
    artifact_dir = Path(artifact_dir)
    source_values = np.asarray(_EXPECTED)
    original_coulombs = source_values * _COULOMB_PER_E
    charge = msm.pyunitwizard.quantity(original_coulombs, "coulomb")
    output = {}
    for route in _ROUTES:
        mechanics = MolecularMechanics()
        if route == "constructor":
            mechanics = MolecularMechanics(partial_charge=charge)
        elif route == "property":
            mechanics.partial_charge = charge
        elif route == "set":
            msm.set(mechanics, partial_charge=charge)
        elif route == "set_parameters":
            mechanics.set_parameters(partial_charge=charge)

        system = MolSys(n_atoms=3)
        system.molecular_mechanics = mechanics
        msm.set(system, atom_id=["A", "B", "C"], formal_charge=[0, 0, 0])
        journal = artifact_dir / f"{route}.jsonl"
        with recorda.session("saved_charge_audit", path=journal):
            index, saved_call = system.save_mechanical_parameters(return_recorda=True)
            assert index == 0
        reopened_call = recorda.inspect_operation(journal, saved_call.operation_id)
        facts = reopened_call.operations[0]["outputs"]["mechanical_parameter_set"]
        assert facts["status"] == "saved"
        msm.set(system, partial_charge=source_values)
        assert system.save_mechanical_parameters() == 1
        system = msm.permute_atoms(system, list(_ORDER))
        artifact = artifact_dir / f"{route}.h5msm"
        msm.convert(system, to_form=artifact)
        restored = msm.h5msm.read(artifact)
        old, old_binding = restored.get_mechanical_parameters(0, return_report=True)
        control, control_binding = restored.get_mechanical_parameters(
            1, return_report=True
        )
        for binding in (old_binding, control_binding):
            assert (
                binding["status"] == "matched" and binding["chemical_state_index"] == 0
            )
            np.testing.assert_array_equal(binding["source_atom_indices"], _ORDER)
        dropped = revision != _FIX and route in ("constructor", "property")
        observed = np.asarray(old.partial_charge, dtype=np.float64)
        reference = source_values[list(_ORDER)]
        expected = original_coulombs[list(_ORDER)] if dropped else reference
        np.testing.assert_allclose(observed, expected, rtol=1e-14, atol=0)
        np.testing.assert_array_equal(control.partial_charge, reference)
        np.testing.assert_array_equal(msm.get(restored, partial_charge=True), reference)
        charge_sum = float(observed.sum())
        assert abs(charge_sum) <= np.finfo(np.float64).eps * np.abs(observed).sum()
        output[route] = dict(
            charge_unit="elementary_charge",
            original_axis_for_each_saved_atom=np.asarray(
                old_binding["source_atom_indices"]
            ).tolist(),
            observed=observed.tolist(),
            independent_reference=reference.tolist(),
            charge_sum=charge_sum,
            matched=old_binding["status"],
            correct=not dropped,
            binding_sha256=old_binding["binding_sha256"],
            recorda_saved=True,
        )
    print(json.dumps(output, allow_nan=False))


def _reopen_on_current(artifacts, findings):
    import numpy as np

    import molsysmt as msm

    for route, result in findings.items():
        path = artifacts / f"{route}.h5msm"
        before = _digest(path)
        current = msm.h5msm.read(path)
        saved, report = current.get_mechanical_parameters(0, return_report=True)
        assert report["status"] == "matched"
        assert report["binding_sha256"] == result["binding_sha256"]
        np.testing.assert_array_equal(saved.partial_charge, result["observed"])
        np.testing.assert_array_equal(
            msm.get(current, partial_charge=True), result["independent_reference"]
        )
        assert before == _digest(path)
        result["current_reader_preserved_original"] = True


def main():
    if not __debug__:
        raise SystemExit("Run the replay with assertions enabled.")
    if len(sys.argv) == 6 and sys.argv[1] == "--producer":
        _produce(*sys.argv[2:])
        return
    if len(sys.argv) != 1:
        raise SystemExit("Run from the MolSysMT repository root without arguments.")
    from devtools.scripts.replay_mechanics_20261216 import export, sources

    repo = Path.cwd()
    site = Path(os.environ.get("MOLI_DATA_ROOT", "/fast_data_2/MolI"))
    wheel = (
        site
        / "molsysmt/local_data/qualification/0.24/installed-pair-600e76ad4"
        / _WHEEL
    )
    assert (
        _digest(wheel)
        == "04ba05b4182d1e94125e7196df0dfd1adf1c30a5f41bebb18423bc9d26ac3e6d"
    )
    findings = {}
    with tempfile.TemporaryDirectory(prefix="molsysmt-saved-charge-audit-") as scratch:
        root = Path(scratch)
        dependencies = root / "dependencies"
        dependencies.mkdir()
        pins = {
            name: entry for name, entry in sources.items() if name != "pytest-receptor"
        }
        for name, (commit, package) in pins.items():
            export(repo.parent / name, commit, dependencies, [package])
        member = "molsysmt/_rust.abi3.so"
        with zipfile.ZipFile(wheel) as bundled:
            native = bundled.read(member)
        native_digest = hashlib.sha256(native).hexdigest()
        assert (
            native_digest
            == "92075d18e0037f8f8e9ebc929d0c2afb7c68912f8c5c4c46834ad8f44cba89d9"
        )
        env = dict(os.environ, TMPDIR=scratch, XDG_CACHE_HOME=str(root / "cache"))
        for revision in (_FIRST, _BEFORE, _FIX):
            rust = subprocess.check_output(
                ["git", "rev-parse", revision + ":rust"], text=True
            )
            assert rust.strip() == _RUST
            tree = root / revision
            tree.mkdir()
            export(repo, revision, tree, ["molsysmt"])
            (tree / member).write_bytes(native)
            artifacts = tree / "artifacts"
            artifacts.mkdir()
            producer = subprocess.run(
                [
                    sys.executable,
                    "-IBS",
                    __file__,
                    "--producer",
                    str(tree),
                    str(dependencies),
                    str(artifacts),
                    revision,
                ],
                env=env,
                check=True,
                stdout=subprocess.PIPE,
                text=True,
                timeout=60,
            )
            findings[revision] = json.loads(producer.stdout)
            _reopen_on_current(artifacts, findings[revision])
    print(
        json.dumps(
            dict(
                python=platform.python_version(),
                platform=f"{platform.system()} {platform.machine()}",
                dependency_revisions={name: entry[0] for name, entry in pins.items()},
                native_sha256=native_digest,
                audit_sha256=_digest(Path(__file__)),
                original_coulombs=[value * _COULOMB_PER_E for value in _EXPECTED],
                producer_results=findings,
                archived_h5msm_headers=_inspect_archives(repo, site),
            ),
            indent=2,
            allow_nan=False,
        )
    )


if __name__ == "__main__":
    main()
