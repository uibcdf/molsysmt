"""Replay the first bounded historical charge audit for MolSysMT #764."""

import argparse
import json
import os
import subprocess
import warnings
from hashlib import file_digest, sha256
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory
from types import ModuleType

import numpy as np

import molsysmt as msm

_MODULE = "molsysmt/native/molecular_mechanics.py"
_TAGS = ("0.20.0", "0.21.0", "0.22.4", "0.23.0", "0.24.0")
_FIX = "32407d9675885f00957ebbdaa62149778d2c30bf"
_INTRODUCTION = "8eb1ec4ce80a02cfd14ca643f28e85bbaa31fafc"
_DATASET = Path("validation-data-2026-12-04")
_CASE = _DATASET / "retained-runs/site-interface-9442a721.wtoSuH/mapped-t1"
_PRECISE = 1e-12
_ROUNDED = 0.0005 + _PRECISE


def _digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def _historical_writes():
    charges = msm.pyunitwizard.quantity([1.602176634e-19, -1.602176634e-19], "coulomb")
    findings = []
    for ref in (
        "0.19.0",
        f"{_INTRODUCTION}^",
        _INTRODUCTION,
        *_TAGS,
        "32de0190f",
        _FIX,
    ):
        commit = subprocess.check_output(
            ["git", "rev-parse", f"{ref}^{{commit}}"], text=True
        ).strip()
        blob = subprocess.check_output(["git", "show", f"{commit}:{_MODULE}"])
        module = ModuleType("molsysmt.native._historical_charge_audit")
        module.__package__ = "molsysmt.native"
        exec(compile(blob, f"{commit}:{_MODULE}", "exec"), vars(module))
        with warnings.catch_warnings(record=True) as captured:
            warnings.simplefilter("always")
            constructed = module.MolecularMechanics(partial_charge=charges)
            assigned = module.MolecularMechanics()
            assigned.partial_charge = charges
        unit_preserved = ref in ("0.19.0", f"{_INTRODUCTION}^")
        status = (
            "unit_preserved"
            if unit_preserved
            else ("normalized" if commit == _FIX else "unit_lost")
        )
        expected = (
            [1.0, -1.0]
            if status != "unit_lost"
            else [1.602176634e-19, -1.602176634e-19]
        )
        values = {}
        for route, model in (("constructor", constructed), ("property", assigned)):
            observed = model.partial_charge
            if unit_preserved:
                observed = msm.pyunitwizard.get_value(
                    observed, to_unit="elementary_charge"
                )
            else:
                assert not msm.pyunitwizard.is_quantity(observed)
            values[route] = np.asarray(observed, dtype=float).tolist()
            np.testing.assert_allclose(values[route], expected, atol=0, rtol=1e-14)
        findings.append(
            dict(
                ref=ref,
                commit=commit,
                module_sha256=sha256(blob).hexdigest(),
                status=status,
                compared_values_e=values,
                warnings=sorted({item.category.__name__ for item in captured}),
            )
        )
    return findings


def _verified_inputs(root):
    manifest_path = root / _DATASET / "manifest.json"
    manifest = json.loads(manifest_path.read_text())["files"]
    files = {}
    for name in (
        "2pk4-t1-assigned.h5msm",
        "2pk4-t1-receptor.h5msm",
        "2pk4-t1-receptor.pdbqt",
    ):
        relative = (_CASE / name).as_posix()
        path = root / relative
        observed = dict(sha256=_digest(path), bytes=path.stat().st_size)
        if any(manifest[relative][key] != value for key, value in observed.items()):
            raise ValueError(f"The owner manifest does not match {relative}")
        files[name] = dict(relative_path=relative, **observed)
    return dict(manifest_sha256=_digest(manifest_path), files=files)


def _angstrom(molsys):
    coordinates = msm.get(molsys, coordinates=True)
    return msm.pyunitwizard.get_value(coordinates, to_unit="angstrom")[0]


def _working_charge(molsys, method):
    domain = molsys.molecular_mechanics
    report = domain.partial_charge_assignment
    n = molsys.topology.n_atoms
    assert (
        molsys.chemical_states.n_chemical_states == 1 and domain.n_parameter_sets == 0
    )
    assert report["chemical_state_index"] == 0
    assert report["method"] == method and report["charge_unit"] == "elementary_charge"
    np.testing.assert_array_equal(report["atom_indices"], np.arange(n))
    values = np.asarray(domain.partial_charge, dtype="<f8")
    assert values.shape == (n,) and np.isfinite(values).all()
    assert sha256(values.tobytes()).hexdigest() == report["values_digest"]
    return values, report


def _assignment(assigned, stored, report):
    import recorda
    from rdkit.Chem import rdPartialCharges

    source = msm.copy(assigned)
    msm.set(source, partial_charge=None)
    with TemporaryDirectory(prefix="molsysmt-charge-audit-") as directory:
        journal = Path(directory) / "audit.jsonl"
        with recorda.session("historical_charge_audit", path=journal):
            molecule, record = msm.convert(
                source, to_form="rdkit.Mol", return_recorda=True
            )
        assert recorda.inspect_operation(journal, record.operation_id) == record
        operation = record.operations[0]["name"]
    np.testing.assert_allclose(
        molecule.GetConformer().GetPositions(), _angstrom(source), atol=_PRECISE, rtol=0
    )
    assert all(
        not (atom.GetNumImplicitHs() or atom.GetNumExplicitHs())
        for atom in molecule.GetAtoms()
    )
    rdPartialCharges.ComputeGasteigerCharges(
        molecule, nIter=report["parameters"]["iterations"], throwOnParamFailure=True
    )
    values = np.asarray(
        [atom.GetDoubleProp("_GasteigerCharge") for atom in molecule.GetAtoms()]
    )
    np.testing.assert_allclose(values, stored, atol=_PRECISE, rtol=0)
    replay = msm.build.assign_partial_charges(
        source, method=report["method"], chemical_state=0
    )
    calculated = replay.molecular_mechanics.partial_charge_assignment
    assert calculated["chemical_digest"] == report["chemical_digest"]
    return molecule, values, operation


def _aggregate(assigned, receptor, molecule, original, report):
    retained = np.asarray(report["atom_source_indices"])
    assert retained.shape == (receptor.topology.n_atoms,)
    assert np.unique(retained).size == retained.size
    assert np.all((retained >= 0) & (retained < assigned.topology.n_atoms))
    removed = np.setdiff1d(np.arange(len(original)), retained)
    assert np.all(np.asarray(assigned.molecular_mechanics.atom_ff_type)[removed] == "H")
    ids = np.asarray(msm.get(assigned, element="atom", atom_id=True))
    np.testing.assert_array_equal(
        ids[retained], msm.get(receptor, element="atom", atom_id=True)
    )
    np.testing.assert_array_equal(_angstrom(assigned)[retained], _angstrom(receptor))
    expected = original[retained].copy()
    destination = {int(atom): i for i, atom in enumerate(retained)}
    for atom_index in removed:
        atom = molecule.GetAtomWithIdx(int(atom_index))
        (parent,) = atom.GetNeighbors()
        assert atom.GetSymbol() == "H" and parent.GetSymbol() == "C"
        expected[destination[parent.GetIdx()]] += original[atom_index]
    return expected, len(removed)


def _audit_mapped_receptor(root):
    evidence = _verified_inputs(root)
    assigned = msm.h5msm.read(root / _CASE / "2pk4-t1-assigned.h5msm")
    receptor = msm.h5msm.read(root / _CASE / "2pk4-t1-receptor.h5msm")
    stored, full = _working_charge(assigned, "gasteiger_marsili")
    np.testing.assert_array_equal(full["atom_source_indices"], full["atom_indices"])
    derived, projection = _working_charge(
        receptor, "nonpolar_hydrogen_charge_aggregation"
    )
    assert projection["source_assignment"]["values_digest"] == full["values_digest"]
    molecule, raw, operation = _assignment(assigned, stored, full)
    expected, n_removed = _aggregate(assigned, receptor, molecule, raw, projection)
    np.testing.assert_allclose(derived, expected, atol=_PRECISE, rtol=0)
    pdbqt = root / _CASE / "2pk4-t1-receptor.pdbqt"
    lines = [
        line
        for line in pdbqt.read_text().splitlines()
        if line.startswith(("ATOM  ", "HETATM"))
    ]
    coords = np.asarray(
        [[float(line[i : i + 8]) for i in (30, 38, 46)] for line in lines]
    )
    np.testing.assert_allclose(coords, _angstrom(receptor), atol=_ROUNDED, rtol=0)
    names = [line[12:16].strip() for line in lines]
    np.testing.assert_array_equal(
        names, msm.get(receptor, element="atom", atom_name=True)
    )
    values = np.asarray([float(line[70:76]) for line in lines])
    np.testing.assert_allclose(values, expected, atol=_ROUNDED, rtol=0)
    evidence.update(
        chemical_state_index=0,
        reopened_recorda_operation=operation,
        source_software=full["software"],
        assignment_sha256=full["values_digest"],
        projection_sha256=projection["values_digest"],
        assignment_atom_count=len(stored),
        projection_atom_count=len(derived),
        hydrogens_transferred=n_removed,
        saved_set_count=0,
        max_assignment_error_e=float(np.max(np.abs(stored - raw))),
        max_projection_error_e=float(np.max(np.abs(derived - expected))),
        max_pdbqt_rounding_error_e=float(np.max(np.abs(values - expected))),
        max_pdbqt_coordinate_error_angstrom=float(
            np.max(np.abs(coords - _angstrom(receptor)))
        ),
    )
    return evidence


def main():
    if not __debug__:
        raise SystemExit("Run the audit with assertions enabled.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--versions-only",
        action="store_true",
        help="Check the tagged source paths without accessing the archived data.",
    )
    args = parser.parse_args()
    result = dict(
        runtime={name: version(name) for name in ("numpy", "pandas", "pyunitwizard")},
        historical_write_paths=_historical_writes(),
    )
    if not args.versions_only:
        from rdkit import rdBase

        result["runtime"]["rdkit"] = rdBase.rdkitVersion
        root = Path(os.environ.get("MOLI_DATA_ROOT", "/fast_data_2/MolI"))
        result["mapped_2pk4_t1"] = _audit_mapped_receptor(root / "bindingmt/local_data")
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
