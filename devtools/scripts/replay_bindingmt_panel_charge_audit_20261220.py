"""Audit stored charges against the original inputs of BindingMT's 0.4.0 panel."""

import argparse
import base64
import json
import os
import platform
import sys
from hashlib import file_digest, sha256
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

import molsysmt as msm

_PANEL = "redocking-panel-0.4.0-20261201"
_RETAINED = "validation-data-2026-12-04"
_PANEL_SHA256 = "cf682006e41f620f65c9c85ef645102a74f235fb4ef39b47f758f20b9768a189"
_RETAINED_SHA256 = "c7b0de5a1d1c3bc808bad75cdc8f2005e3bfe799ac4d9c57789595507117f85e"
_PRECISE = 1e-12


def _file_digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def _values_digest(values):
    return sha256(np.asarray(values, dtype="<f8").tobytes()).hexdigest()


class Inventory:
    def __init__(self, root, manifest, expected):
        self.root = root.resolve()
        path = self.root / manifest
        assert _file_digest(path) == expected, path
        self.files = json.loads(path.read_text())["files"]
        self.checked = set()

    def check(self, relative, expected=None):
        key = Path(relative).as_posix()
        path = (self.root / key).resolve()
        assert path.is_relative_to(self.root)
        record = self.files[key]
        assert expected is None or record["sha256"] == expected, key
        if key not in self.checked:
            assert path.stat().st_size == record["bytes"], key
            assert _file_digest(path) == record["sha256"], key
            self.checked.add(key)
        return path

    def read(self, relative, expected=None):
        return json.loads(self.check(relative, expected).read_text())


def _registered_input(panel, artifact):
    # The original record contains a checkout path. Resolve its registered
    # parent and filename in the shared copy and verify the original hash.
    path = Path(artifact["path"])
    return panel.check(
        Path("inputs") / path.parent.name / path.name, artifact["sha256"]
    )


def _coordinates_nm(system):
    return np.asarray(
        msm.pyunitwizard.get_value(msm.get(system, coordinates=True), to_unit="nm")
    )


def _raw_charges(expanded, assignment, journal):
    import recorda
    from rdkit.Chem import rdPartialCharges

    assert expanded.chemical_states.n_chemical_states == 1
    assert assignment["chemical_state_index"] == 0
    assert assignment["charge_unit"] == "elementary_charge"
    assert assignment["method"] == "gasteiger_marsili"
    assert assignment["n_atoms"] == expanded.topology.n_atoms
    np.testing.assert_array_equal(
        assignment["atom_indices"], np.arange(assignment["n_atoms"])
    )
    detached = msm.copy(expanded)
    msm.set(detached, partial_charge=None)
    with recorda.session("panel_charge_audit", path=journal):
        molecule, view = msm.convert(detached, to_form="rdkit.Mol", return_recorda=True)
    assert recorda.inspect_operation(journal, view.operation_id) == view
    np.testing.assert_allclose(
        molecule.GetConformer().GetPositions() / 10,
        _coordinates_nm(expanded)[0],
        rtol=0,
        atol=_PRECISE,
    )
    assert all(
        not (atom.GetNumImplicitHs() or atom.GetNumExplicitHs())
        for atom in molecule.GetAtoms()
    )
    rdPartialCharges.ComputeGasteigerCharges(
        molecule,
        nIter=assignment["parameters"]["iterations"],
        throwOnParamFailure=assignment["parameters"]["throw_on_parameter_failure"],
    )
    values = np.asarray(
        [atom.GetDoubleProp("_GasteigerCharge") for atom in molecule.GetAtoms()]
    )
    assert np.isfinite(values).all()
    assert _values_digest(values) == assignment["values_digest"]
    return molecule, values


def _project_charges(prepared, molecule, full):
    metadata = prepared["metadata"]
    projection = metadata["molecular_projection"]
    assignment = metadata["partial_charge_assignment"]
    assert projection["source_chemical_digest"] == assignment["chemical_digest"]
    assert projection["n_source_atoms"] == len(full)
    assert (
        projection["chemical_state_index"] == 0
        and projection["charge_unit"] == "elementary_charge"
    )
    assert _values_digest(full) == assignment["values_digest"]
    retained = np.asarray(projection["output_to_source_atom_indices"], dtype=int)
    np.testing.assert_array_equal(retained, metadata["retained_atom_indices"])
    assert retained.shape == (prepared["n_atoms"],)
    assert np.unique(retained).size == retained.size
    assert np.all((retained >= 0) & (retained < len(full)))
    forward = np.full(len(full), -1, dtype=int)
    forward[retained] = np.arange(len(retained))
    np.testing.assert_array_equal(forward, projection["source_to_output_atom_indices"])
    pairs = np.asarray(projection["merged_source_atom_pairs"], dtype=int)
    np.testing.assert_array_equal(np.sort(pairs[:, 0]), np.flatnonzero(forward < 0))
    np.testing.assert_array_equal(full[pairs[:, 0]], projection["charge_transfers"])
    values = full[retained].copy()
    for source, parent in pairs:
        atom = molecule.GetAtomWithIdx(int(source))
        (neighbor,) = atom.GetNeighbors()
        assert (
            atom.GetSymbol() == "H"
            and neighbor.GetIdx() == parent
            and forward[parent] >= 0
        )
        values[forward[parent]] += full[source]
    np.testing.assert_array_equal(values, prepared["charges"])
    assert (
        _values_digest(prepared["charges"])
        == metadata["projected_partial_charge_assignment"]["values_digest"]
    )
    return retained, values, len(pairs)


def _writer_evidence(panel, pdbqt, map_path, values, coordinates, names):
    writer = panel.read(map_path)
    order = np.asarray(writer["output_to_source_atom_indices"], dtype=int)
    np.testing.assert_array_equal(np.sort(order), np.arange(len(values)))
    np.testing.assert_array_equal(
        np.argsort(order), writer["source_to_output_atom_indices"]
    )
    assert writer["charge_unit"] == "elementary_charge"
    panel.check(pdbqt, writer["payload_sha256"])
    np.testing.assert_allclose(
        values[order], writer["partial_charge_before_rounding"], atol=_PRECISE, rtol=0
    )
    lines = [
        line
        for line in panel.check(pdbqt).read_text().splitlines()
        if line.startswith(("ATOM  ", "HETATM"))
    ]
    np.testing.assert_array_equal(
        [line[12:16].strip() for line in lines], np.asarray(names)[order]
    )
    xyz = (
        np.asarray([[float(line[i : i + 8]) for i in (30, 38, 46)] for line in lines])
        / 10
    )
    np.testing.assert_allclose(xyz, coordinates[order], atol=5e-5 + _PRECISE, rtol=0)
    written = np.asarray([float(line[70:76]) for line in lines])
    np.testing.assert_array_equal(written, writer["written_partial_charge"])
    tolerance = 0.5 * 10 ** (-writer["charge_decimal_places"]) + _PRECISE
    np.testing.assert_allclose(written, values[order], atol=tolerance, rtol=0)
    return order, float(np.max(np.abs(written - values[order])))


def _participant(panel, case, role, arms, journal):
    expanded_path = _registered_input(panel, case[f"expanded_{role}"])
    expanded = msm.h5msm.read(expanded_path)
    summaries = json.loads(
        _registered_input(panel, case[f"{role}_summary"]).read_text()
    )["preparation"]
    relative = expanded_path.parent.relative_to(panel.root)
    audited = {}
    molecule, full = None, None
    for arm in arms:
        summary = summaries[arm]
        prepared = panel.read(
            relative / f"{arm}-preparation.json", summary["preparation_sha256"]
        )
        assignment = prepared["metadata"]["partial_charge_assignment"]
        if full is None:
            molecule, full = _raw_charges(expanded, assignment, journal)
        retained, values, transferred = _project_charges(prepared, molecule, full)
        coords = _coordinates_nm(expanded)[0, retained]
        names = prepared["atom_names"]
        order, rounding_error = _writer_evidence(
            panel,
            relative / f"{arm}.pdbqt",
            relative / f"{arm}-writer-map.json",
            values,
            coords,
            names,
        )
        assert (
            panel.files[(relative / f"{arm}-writer-map.json").as_posix()]["sha256"]
            == summary["writer_map_sha256"]
        )
        audited[arm] = dict(
            charges=np.asarray(prepared["charges"]),
            coordinates_nm=coords,
            names=names,
            order=order,
            state_id=prepared["state_id"],
            pdbqt=(relative / f"{arm}.pdbqt").as_posix(),
            evidence=dict(
                source_atoms=len(full),
                prepared_atoms=len(values),
                transferred_hydrogens=transferred,
                source_values_sha256=_values_digest(full),
                max_projection_error_e=float(
                    np.max(np.abs(values - prepared["charges"]))
                ),
                max_pdbqt_error_e=rounding_error,
                rdkit_producer=assignment["software"]["rdkit"],
            ),
        )
    return audited


def _retained_carriers(inventory):
    paths = {}
    for key in inventory.files:
        path = Path(key)
        if (
            "bindingmt-panel-040.xVerSV" not in path.parts
            or path.name != "complex.h5msm"
        ):
            continue
        row = next(part for part in path.parts if part.startswith("row-"))
        index = int(row.split("-")[1])
        assert index not in paths
        paths[index] = key
    assert set(paths) == set(range(24))
    return paths


def _audit_row(panel, retained, carrier_key, index, row, prepared):
    import bindingmt as bmt

    role = Path("rows") / f"{index:03}"
    packing = panel.read(role / "packing.json")
    result = panel.read(role / "result.json", packing["canonical_result"]["sha256"])
    snapshot = panel.check(role / "docking.h5bdm", packing["relocated_h5bdm"]["sha256"])
    retained.check(carrier_key, packing["carrier"]["sha256"])
    with bmt.h5bdm.read(snapshot) as archive:
        contents = archive.manifest
        molsys = archive.read_molecular_system("complex")
        with TemporaryDirectory(prefix="molsysmt-panel-asset-") as tmpdir:
            embedded = archive.extract_asset(
                "docking_result", Path(tmpdir) / "result.json"
            )
            assert _file_digest(embedded) == packing["canonical_result"]["sha256"]
    assert contents["assets"]["complex"]["sha256"] == packing["carrier"]["sha256"]
    assert (
        contents["assets"]["docking_result"]["sha256"]
        == packing["canonical_result"]["sha256"]
    )
    assert contents["bindings"]["poses"] == packing["bindings"]

    receptor, ligand = (
        prepared[row["case"]][role] for role in ("receptor", row["arm"])
    )
    working = molsys.molecular_mechanics
    assert working.n_parameter_sets == 0 and working.partial_charge_assignment is None
    expected = np.r_[receptor["charges"], ligand["charges"]]
    np.testing.assert_array_equal(working.partial_charge, expected)
    np.testing.assert_array_equal(
        msm.get(molsys, element="atom", atom_name=True),
        receptor["names"] + ligand["names"],
    )
    for identifier, participant in (("receptor", receptor), ("partner", ligand)):
        record = result["provenance"]["backend_artifacts"][identifier]
        text = panel.check(participant["pdbqt"], record["sha256"]).read_bytes()
        assert base64.b64decode(record["content_base64"], validate=True) == text

    coordinates = _coordinates_nm(molsys)
    states = msm.get(molsys, structure_chemical_state_index=True)
    offset = len(receptor["charges"])
    order = ligand["order"]
    poses = result["poses"]
    assert len(states) == len(coordinates) == len(poses)
    for pose_position, (binding, pose) in enumerate(
        zip(packing["bindings"], poses, strict=True)
    ):
        frame = binding["structure_index"]
        assert binding["pose_index"] == frame == pose_position
        assert binding["pose_id"] == pose["pose_id"]
        assert int(states[frame]) == binding["chemical_state_index"] == 0
        assert pose["receptor_state_id"] == receptor["state_id"]
        assert pose["partner_state_id"] == ligand["state_id"]
        np.testing.assert_array_equal(pose["metadata"]["prepared_atom_indices"], order)
        np.testing.assert_array_equal(binding["atom_indices"], offset + order)
        np.testing.assert_array_equal(
            coordinates[frame, :offset], receptor["coordinates_nm"]
        )
        values = pose["coordinates"]
        expected_xyz = msm.pyunitwizard.get_value(
            msm.pyunitwizard.quantity(values["value"], values["unit"]), to_unit="nm"
        )
        np.testing.assert_array_equal(coordinates[frame, offset + order], expected_xyz)
    return dict(
        row=index,
        case=row["case"],
        arm=row["arm"],
        atoms=len(expected),
        poses=len(poses),
        charge_sha256=_values_digest(expected),
        carrier_sha256=packing["carrier"]["sha256"],
        archive_sha256=packing["relocated_h5bdm"]["sha256"],
        working_charges="exact",
        saved_parameter_sets=0,
    )


def main():
    if not __debug__:
        raise SystemExit("Run the audit with assertions enabled.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--row", type=int, action="append", help="Audit only these zero-based rows."
    )
    args = parser.parse_args()
    from rdkit import rdBase

    base = (
        Path(os.environ.get("MOLI_DATA_ROOT", "/fast_data_2/MolI"))
        / "bindingmt/local_data"
    )
    panel = Inventory(base / _PANEL, "manifest.json", _PANEL_SHA256)
    retained = Inventory(base, Path(_RETAINED) / "manifest.json", _RETAINED_SHA256)
    carriers = _retained_carriers(retained)
    registration = panel.read("records/registration_2026-11-30.json")
    assert len(registration["rows"]) == 24
    indices = list(range(24)) if args.row is None else sorted(set(args.row))
    if not all(index in carriers for index in indices):
        parser.error("Rows must be in the range 0 through 23.")
    with TemporaryDirectory(prefix="molsysmt-panel-charge-audit-") as tmpdir:
        journals = Path(tmpdir)
        prepared = {
            case: {
                **_participant(
                    panel,
                    source,
                    "receptor",
                    ("receptor",),
                    journals / f"{case}-receptor.jsonl",
                ),
                **_participant(
                    panel,
                    source,
                    "ligand",
                    ("rigid", "cut"),
                    journals / f"{case}-ligand.jsonl",
                ),
            }
            for case, source in registration["cases"].items()
        }
        rows = [
            _audit_row(
                panel,
                retained,
                carriers[index],
                index,
                registration["rows"][index],
                prepared,
            )
            for index in indices
        ]
    assert not any(name == "vina" or name.startswith("vina.") for name in sys.modules)
    print(
        json.dumps(
            dict(
                rdkit=rdBase.rdkitVersion,
                bindingmt=version("bindingmt"),
                python=platform.python_version(),
                platform=f"{platform.system()} {platform.machine()}",
                replay_sha256=_file_digest(Path(__file__)),
                panel_manifest_sha256=_PANEL_SHA256,
                retained_manifest_sha256=_RETAINED_SHA256,
                checked_panel_files=len(panel.checked),
                checked_retained_files=len(retained.checked),
                preparations={
                    case: {role: value["evidence"] for role, value in parts.items()}
                    for case, parts in prepared.items()
                },
                rows=rows,
                atoms=sum(row["atoms"] for row in rows),
                poses=sum(row["poses"] for row in rows),
            ),
            indent=2,
            allow_nan=False,
        )
    )


if __name__ == "__main__":
    main()
