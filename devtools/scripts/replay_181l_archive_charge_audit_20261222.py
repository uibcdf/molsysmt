"""Audit the working charges in BindingMT's six original 181L H5BDM carriers."""

import base64
import json
import os
import platform
import subprocess
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import numpy as np

import molsysmt as msm
from devtools.scripts.replay_bindingmt_panel_charge_audit_20261220 import (
    Inventory,
    _coordinates_nm,
    _file_digest,
    _project_charges,
    _raw_charges,
    _values_digest,
)

_RETAINED_MANIFEST = "c7b0de5a1d1c3bc808bad75cdc8f2005e3bfe799ac4d9c57789595507117f85e"
_ENSEMBLE_MANIFEST = "419649e70bbd602d36d0757943da7375a647bf722cbcdb768bf642927aa66ffb"
_ENSEMBLE = "181l-site-ensemble-0.1"
_UNIT = "elementary_charge"


def _read_json(payload, digest):
    assert sha256(payload).hexdigest() == digest
    return json.loads(payload)


def _receptor_sources(archive, scratch):
    root = Path(_ENSEMBLE)
    table = json.loads(archive.read(str(root / "ensemble.json")))
    sources = {}
    for member in table["members"]:
        path = root / member["directory"]
        occurrence = _read_json(
            archive.read(str(path / "occurrence.json")), member["sha256"]
        )
        assert occurrence["structure_index"] == occurrence["chemical_state_index"] == 0
        payload = archive.read(str(path / "receptor.h5msm"))
        digest = occurrence["files"]["receptor.h5msm"]
        assert sha256(payload).hexdigest() == digest
        target = scratch / f"{member['directory']}.h5msm"
        target.write_bytes(payload)
        key = occurrence["occurrence_id"]
        assert key == member["id"] and key not in sources
        sources[key] = (target, digest)
    assert len(sources) == 4
    return sources


def _reference_receptor(prepared, source, journal):
    path, source_digest = source
    system = msm.h5msm.read(path)
    assert system.molecular_mechanics.partial_charge is None
    projection = prepared["metadata"]["molecular_projection"]
    names, ids, elements = msm.get(
        system, element="atom", atom_name=True, atom_id=True, atom_type=True
    )
    np.testing.assert_array_equal(ids, projection["source_atom_ids"])
    expected_names = projection["source_atom_names"]
    rename = [
        i
        for i, (old, new) in enumerate(zip(names, expected_names, strict=True))
        if old != new
    ]
    assert all(
        elements[i] == "H" and len(names[i]) > 4 and expected_names[i] == f"H{i:03X}"
        for i in rename
    )
    if rename:
        msm.set(
            system,
            element="atom",
            selection=rename,
            atom_name=[expected_names[i] for i in rename],
        )

    assignment = prepared["metadata"]["partial_charge_assignment"]
    molecule, full = _raw_charges(system, assignment, journal / f"{path.stem}.jsonl")
    retained, values, transfers = _project_charges(prepared, molecule, full)
    np.testing.assert_array_equal(
        np.asarray(ids)[retained], projection["output_atom_ids"]
    )
    np.testing.assert_array_equal(
        np.asarray(expected_names)[retained], prepared["atom_names"]
    )
    facts = dict(
        source_sha256=source_digest,
        expanded_atoms=len(full),
        source_charge_sha256=_values_digest(full),
        projected_charge_sha256=_values_digest(values),
        transfers=transfers,
        prepared_atoms=len(retained),
        rdkit_producer=assignment["software"]["rdkit"],
    )
    return _coordinates_nm(system)[0, retained], facts


def _pdbqt_charges(prepared, artifact, receptor_coordinates):
    record = base64.b64decode(artifact["content_base64"], validate=True)
    assert artifact["format"] == "pdbqt"
    assert sha256(record).hexdigest() == artifact["sha256"]
    lines = record.decode("utf-8").splitlines()
    charge_trace = [
        json.loads(line.removeprefix("REMARK MOLSYSMT_PARTIAL_CHARGES "))
        for line in lines
        if line.startswith("REMARK MOLSYSMT_PARTIAL_CHARGES ")
    ]
    (trace,) = charge_trace
    assert trace["charge_unit"] == _UNIT and trace["decimal_places"] == 3
    assert trace["chemical_state_index"] == 0
    atom_lines = [line for line in lines if line.startswith(("ATOM  ", "HETATM"))]
    n_atoms = prepared["n_atoms"]
    assert len(atom_lines) == trace["n_written_atoms"] == n_atoms
    order = np.asarray(
        prepared.get("pdbqt_atom_indices", np.arange(n_atoms)), dtype=int
    )
    np.testing.assert_array_equal(np.sort(order), np.arange(n_atoms))
    np.testing.assert_array_equal(
        [line[12:16].strip() for line in atom_lines],
        np.asarray(prepared["atom_names"])[order],
    )
    np.testing.assert_array_equal(
        [line[77:].strip() for line in atom_lines],
        np.asarray(prepared["atom_types"])[order],
    )
    if receptor_coordinates is not None:
        written_coordinates = (
            np.asarray(
                [[float(line[i : i + 8]) for i in (30, 38, 46)] for line in atom_lines]
            )
            * 0.1
        )
        np.testing.assert_allclose(
            written_coordinates, receptor_coordinates[order], rtol=0, atol=5e-5 + 1e-12
        )
    values = np.asarray(prepared["charges"])
    assignment = prepared["metadata"]["projected_partial_charge_assignment"]
    assert assignment["charge_unit"] == _UNIT
    assert assignment["chemical_state_index"] == 0
    assert values.shape == (n_atoms,) and np.isfinite(values).all()
    digest = _values_digest(values)
    assert digest == assignment["values_digest"]
    assert digest == prepared["metadata"]["charge_projection"]["prepared_values_sha256"]
    written = np.asarray([float(line[70:76]) for line in atom_lines])
    difference = np.abs(written - values[order])
    assert np.all(difference <= 0.0005 + 1e-12)
    return dict(
        charge_sha256=digest,
        pdbqt_sha256=artifact["sha256"],
        max_rounding_e=float(difference.max()),
    )


def _compare_result(result, references, sources, journal):
    problem = result["problem_info"]
    receptor = problem["receptor"]["value"]
    partner = problem["partner"]["value"]
    occurrence = receptor["state_id"]
    assert occurrence == problem["metadata"]["occurrence_id"]
    if occurrence not in references:
        references[occurrence] = _reference_receptor(
            receptor, sources[occurrence], journal
        )
    coordinates, facts = references[occurrence]
    assert _values_digest(receptor["charges"]) == facts["projected_charge_sha256"]
    captures = result["provenance"]["backend_artifacts"]
    return dict(
        receptor_state_id=occurrence,
        partner_state_id=partner["state_id"],
        receptor=_pdbqt_charges(receptor, captures["receptor"], coordinates),
        partner=_pdbqt_charges(partner, captures["partner"], None),
    )


def _verify_carrier(study, entry, result, references):
    bindings = study.verify_pose_bindings(entry=entry)
    carrier = study.read_molecular_system(entry=entry)
    parameters = carrier.molecular_mechanics
    assert parameters.n_parameter_sets == 0
    receptor = result["problem_info"]["receptor"]["value"]
    partner = result["problem_info"]["partner"]["value"]
    first = bindings[0]
    ligand_axis = np.asarray(first["atom_indices"], dtype=int)
    receptor_axis = np.setdiff1d(np.arange(carrier.topology.n_atoms), ligand_axis)
    assert len(receptor_axis) == receptor["n_atoms"]
    assert carrier.chemical_states.n_chemical_states == 1
    names, ids = msm.get(carrier, element="atom", atom_name=True, atom_id=True)
    coordinates = _coordinates_nm(carrier)
    reference_receptor = references[receptor["state_id"]][0]
    np.testing.assert_array_equal(
        coordinates[:, receptor_axis],
        np.broadcast_to(
            reference_receptor, (coordinates.shape[0], *reference_receptor.shape)
        ),
    )
    local_partner = np.asarray(
        result["poses"][first["pose_index"]]["metadata"]["prepared_atom_indices"],
        dtype=int,
    )
    assert len(local_partner) == len(ligand_axis)
    assert len(np.unique(local_partner)) == len(ligand_axis)
    assert np.all((local_partner >= 0) & (local_partner < partner["n_atoms"]))
    for binding in bindings:
        assert binding["chemical_state_index"] == 0
        assert binding["receptor_state_id"] == receptor["state_id"]
        assert binding["partner_state_id"] == partner["state_id"]
        np.testing.assert_array_equal(binding["atom_indices"], ligand_axis)
        np.testing.assert_array_equal(
            result["poses"][binding["pose_index"]]["metadata"]["prepared_atom_indices"],
            local_partner,
        )
    for prepared, source_axis, stored_axis in (
        (receptor, np.arange(receptor["n_atoms"]), receptor_axis),
        (partner, local_partner, ligand_axis),
    ):
        projection = prepared["metadata"]["molecular_projection"]
        np.testing.assert_array_equal(
            np.asarray(names)[stored_axis],
            np.asarray(prepared["atom_names"])[source_axis],
        )
        np.testing.assert_array_equal(
            np.asarray(ids)[stored_axis],
            np.asarray(projection["output_atom_ids"])[source_axis],
        )
        np.testing.assert_array_equal(
            parameters.partial_charge[stored_axis],
            np.asarray(prepared["charges"])[source_axis],
        )
    return dict(
        mapped_poses=len(bindings),
        checked_working_charges=len(parameters.partial_charge),
        working_charge_sha256=_values_digest(parameters.partial_charge),
        saved_parameter_sets=parameters.n_parameter_sets,
    )


def _native_results(study, scratch):
    path = scratch / "native-runs.zip"
    study.extract_asset("native_runs", path)
    ledger = scratch / "ledger.json"
    study.extract_asset("ledger", ledger)
    index = json.loads(ledger.read_text())
    assert len(index["jobs"]) == 28
    evidence = {}
    with ZipFile(path) as archive:
        assert set(archive.namelist()) == {
            f"jobs/{item['job']['id']}.json" for item in index["jobs"]
        }
        for item in index["jobs"]:
            job_id = item["job"]["id"]
            entry = _read_json(
                archive.read(f"jobs/{job_id}.json"), item["source_sha256"]
            )
            assert entry["job"] == item["job"]
            evidence[job_id] = entry["result"]
    return evidence, index["named_entries"]


def main():
    if not __debug__:
        raise SystemExit("Run with assertions enabled.")
    import bindingmt as bmt

    site = Path(os.environ.get("MOLI_DATA_ROOT", "/fast_data_2/MolI"))
    root = site / "bindingmt/local_data"
    original = Inventory(
        root, "validation-data-2026-12-04/manifest.json", _RETAINED_MANIFEST
    )
    source = Inventory(
        root / "site-ensemble-181l-0.1", "manifest.json", _ENSEMBLE_MANIFEST
    )
    source_zip = source.check(f"bindingmt-{_ENSEMBLE}.zip")
    references, run_evidence, archives = {}, {}, {}
    with TemporaryDirectory(prefix="molsysmt-181l-charge-audit-") as temporary:
        scratch = Path(temporary)
        journal = scratch / "recorda"
        journal.mkdir()
        with ZipFile(source_zip) as archive:
            sources = _receptor_sources(archive, scratch)
        for filename in ("181l-comparison.h5bdm", "181l-paired.h5bdm"):
            path = original.check(
                f"validation-data-2026-12-04/saved-results/{filename}"
            )
            checks = {}
            with bmt.h5bdm.read(path) as study:
                native, names = {}, {}
                if filename == "181l-comparison.h5bdm":
                    native, names = _native_results(study, scratch)
                    for job_id, result in native.items():
                        run_evidence[job_id] = _compare_result(
                            result, references, sources, journal
                        )
                for name in study.entry_names:
                    result = study.read_docking_result(entry=name).to_dict()
                    if native:
                        job_id = names[name]["job_id"]
                        assert result == native[job_id]
                        evidence = run_evidence[job_id]
                    else:
                        evidence = _compare_result(result, references, sources, journal)
                    checks[name] = dict(
                        evidence, **_verify_carrier(study, name, result, references)
                    )
            archives[filename] = dict(sha256=_file_digest(path), carriers=checks)
        assert set(references) == set(sources)
    evidence = dict(
        issue="MolI/molsysmt#764",
        source_head=subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True
        ).strip(),
        python=platform.python_version(),
        bindingmt=bmt.__version__,
        rdkit=version("rdkit"),
        recorda=version("recorda"),
        recorda_conversions_reopened=len(references),
        owner_manifests=dict(
            retained=_RETAINED_MANIFEST,
            ensemble=_ENSEMBLE_MANIFEST,
        ),
        receptors={key: facts for key, (_, facts) in references.items()},
        native_comparison_runs=run_evidence,
        archives=archives,
    )
    print(json.dumps(evidence, allow_nan=False, indent=2))


if __name__ == "__main__":
    main()
