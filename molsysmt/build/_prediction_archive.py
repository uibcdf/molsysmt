"""Shared writer and integrity checks for offline single-chain prediction bundles."""

import hashlib
import json
import re
import shutil
from pathlib import Path
from uuid import UUID, uuid4, uuid5
from zipfile import BadZipFile

from molsysmt._private.smonitor import (
    FileContentError,
    FormatError,
    NotCompatibleConversionError,
)

from ._prediction_candidate import _STANDARD, read_candidate, read_object, verify_native

_SCHEMA = "molsysmt.structure_prediction@1"
_PROFILE = "Boltz-2"
_CONVENTIONS = {
    "index_origin": 0,
    "source_rank": "model filename suffix",
    "plddt": "token, 0-1",
    "ptm": "model, 0-1",
    "pae": "angstrom, row alignment token, column evaluated token",
    "site_b_factor": "provider confidence column omitted from native structures",
    "connectivity": "deposited bonds only, completeness unassessed",
}
_ERROR_TYPES = (
    ValueError,
    KeyError,
    IndexError,
    TypeError,
    OSError,
    RuntimeError,
    AttributeError,
    OverflowError,
    BadZipFile,
    EOFError,
    FormatError,
    NotCompatibleConversionError,
    FileContentError,
)


def _sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _files(record_id, rank):
    if not isinstance(record_id, str) or not re.fullmatch(
        r"[A-Za-z0-9_-][A-Za-z0-9_.-]*", record_id
    ):
        raise ValueError("invalid_record_id")
    stem = f"{record_id}_model_{rank}"
    return {
        "mmcif": stem + ".cif",
        "plddt": f"plddt_{stem}.npz",
        "pae": f"pae_{stem}.npz",
        "confidence": f"confidence_{stem}.json",
        "h5msm": stem + ".h5msm",
    }


def _digest(payload):
    encoded = json.dumps(
        payload, sort_keys=True, allow_nan=False, separators=(",", ":")
    )
    return hashlib.sha256(encoded.encode()).hexdigest()


def _target(raw):
    lines = raw.decode("utf-8").strip().splitlines()
    fasta = bool(lines and lines[0].startswith(">"))
    if fasta:
        lines = lines[1:]
    letters = "".join(line.strip() for line in lines)
    if (
        not letters
        or not letters.isascii()
        or set(letters.upper()).difference(_STANDARD)
    ):
        raise ValueError("expected_one_standard_protein")
    return {
        "input_sha256": hashlib.sha256(raw).hexdigest(),
        "input_format": "FASTA" if fasta else "letters",
        "case_normalized": letters != letters.upper(),
        "sequence_sha256": hashlib.sha256(letters.upper().encode("ascii")).hexdigest(),
        "length": len(letters),
    }


def _reference(path):
    return {"path": path.name, "sha256": _sha(path)}


def _failure_reason(exc):
    # Only publish controlled diagnostics, never raw source data or file paths.
    if type(exc) is ValueError and re.fullmatch(r"[a-z_]{3,64}", str(exc)):
        return str(exc)
    return "unreadable_candidate"


def archive_outputs(
    predictions,
    destination,
    *,
    sequence_bytes,
    record_id,
    n_candidates,
    provenance=None,
):
    """Package an existing provider directory without guessing invocation settings."""
    import molsysmt as msm

    root, source = Path(destination), Path(predictions)
    if type(n_candidates) is not int or n_candidates < 1 or not source.is_dir():
        raise ValueError("expected_predictions_directory_and_positive_count")
    _files(record_id, 0)
    # Never silently drop a requested record's extra or ambiguous ranks.
    prefix = re.escape(record_id) + "_model_"
    for file in source.iterdir():
        match = re.fullmatch(
            rf"(?:plddt_|pae_|confidence_)?{prefix}([0-9]+)\.(?:cif|npz|json)",
            file.name,
        )
        if match:
            number = int(match[1])
            if match[1] != str(number) or number >= n_candidates:
                raise ValueError("unexpected_provider_rank")
    run = uuid4()
    data = {
        "schema": _SCHEMA,
        "engine": _PROFILE,
        "record_id": record_id,
        "run_id": str(run),
        **_target(sequence_bytes),
        "n_candidates": n_candidates,
        "conventions": _CONVENTIONS,
        "provenance": provenance,
        "candidates": [],
    }
    _check_provenance(provenance)
    root.mkdir()
    valid = 0
    for rank in range(n_candidates):
        row = {
            "requested_rank": rank,
            "source_rank": None,
            "output_index": None,
            "candidate_id": str(uuid5(run, str(rank))),
            "status": "missing",
            "reasons": ["missing_mmcif"],
            "artifacts": {},
        }
        data["candidates"].append(row)
        names = _files(record_id, rank)
        files = {}
        for key, name in names.items():
            if key == "h5msm":
                continue
            origin = source / name
            if origin.is_symlink():
                raise ValueError("symlinked_artifact")
            if origin.is_file():
                shutil.copyfile(origin, root / name)
                files[key] = root / name
                row["artifacts"][key] = _reference(files[key])
        if "mmcif" not in files:
            continue
        row["source_rank"] = rank
        try:
            molsys, _, mapping = read_candidate(
                files, data["length"], data["sequence_sha256"]
            )
        except _ERROR_TYPES as exc:
            row.update(status="invalid", reasons=[_failure_reason(exc)])
            continue
        native = root / names["h5msm"]
        msm.convert(molsys, to_form=str(native))
        verify_native(molsys, msm.convert(str(native), to_form="molsysmt.MolSys"))
        row["artifacts"]["h5msm"] = _reference(native)
        row.update(status="valid", reasons=[], output_index=valid, **mapping)
        valid += 1
    data["evidence_sha256"] = _digest(data)
    manifest = root / "manifest.json"
    manifest.write_text(
        json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    return manifest


def _check_provenance(details):
    if details is None:
        return
    if not isinstance(details, dict) or set(details) - {
        "engine_version",
        "weights_sha256",
        "msa_sha256",
        "seed",
        "max_seconds",
        "requested_parameters",
        "effective_parameters",
    }:
        raise ValueError("invalid_provenance")
    for key in ("weights_sha256", "msa_sha256"):
        if key in details and (
            not isinstance(details[key], str)
            or not re.fullmatch("[a-f0-9]{64}", details[key])
        ):
            raise ValueError("invalid_provenance_digest")
    if "engine_version" in details and not isinstance(details["engine_version"], str):
        raise ValueError("invalid_engine_version")
    if "seed" in details and type(details["seed"]) is not int:
        raise ValueError("invalid_seed")
    if "max_seconds" in details and (
        type(details["max_seconds"]) not in (int, float) or details["max_seconds"] <= 0
    ):
        raise ValueError("invalid_deadline")
    for key in ("requested_parameters", "effective_parameters"):
        if key in details and not isinstance(details[key], dict):
            raise ValueError("invalid_parameters")
    _digest(details)


def _validate(data):
    if (
        data["input_format"] not in ("FASTA", "letters")
        or type(data["case_normalized"]) is not bool
        or data["schema"] != _SCHEMA
        or data["engine"] != _PROFILE
        or data["conventions"] != _CONVENTIONS
    ):
        raise ValueError("unsupported_prediction_profile")
    _check_provenance(data["provenance"])
    for key in ("input_sha256", "sequence_sha256"):
        if not isinstance(data[key], str) or not re.fullmatch(
            "[0-9a-f]{64}", data[key]
        ):
            raise ValueError("invalid_source_digest")
    run = UUID(data["run_id"])
    rows = data["candidates"]
    count = data["n_candidates"]
    if (
        type(count) is not int
        or count < 1
        or type(data["length"]) is not int
        or data["length"] < 1
        or not isinstance(rows, list)
        or len(rows) != count
    ):
        raise ValueError("invalid_prediction_axes")
    ordered = sorted(rows, key=lambda r: r["requested_rank"])
    valid_count = 0
    for rank, row in enumerate(ordered):
        if (
            type(row["requested_rank"]) is not int
            or row["requested_rank"] != rank
            or row["candidate_id"] != str(uuid5(run, str(rank)))
        ):
            raise ValueError("inconsistent_candidate_id_or_rank")
        status = row["status"]
        if status not in ("valid", "invalid", "failed", "missing"):
            raise ValueError("invalid_status")
        reasons = row["reasons"]
        if (
            not isinstance(reasons, list)
            or bool(reasons) != (status != "valid")
            or not all(
                isinstance(r, str) and re.fullmatch("[a-z0-9_]{1,64}", r)
                for r in reasons
            )
        ):
            raise ValueError("invalid_reasons")
        artifacts = row["artifacts"]
        if not isinstance(artifacts, dict):
            raise ValueError("invalid_artifacts")
        if status in ("valid", "invalid"):
            if (
                type(row["source_rank"]) is not int
                or row["source_rank"] != rank
                or "mmcif" not in artifacts
            ):
                raise ValueError("invalid_source_rank")
        elif row["source_rank"] is not None or "mmcif" in artifacts:
            raise ValueError("unexpected_source_rank")
        if status == "valid":
            if type(row["output_index"]) is not int or "h5msm" not in artifacts:
                raise ValueError("invalid_output")
            valid_count += 1
        elif row["output_index"] is not None or "h5msm" in artifacts:
            raise ValueError("unexpected_output")
    indices = sorted(row["output_index"] for row in rows if row["status"] == "valid")
    if indices != list(range(valid_count)):
        raise ValueError("invalid_output_indices")
    payload = {k: v for k, v in data.items() if k != "evidence_sha256"}
    if _digest({**payload, "candidates": ordered}) != data["evidence_sha256"]:
        raise ValueError("changed_prediction_evidence")
    return valid_count


def reopen(manifest, expected_digest):
    import molsysmt as msm

    path = Path(manifest)
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if expected_digest is not None and expected_digest != digest:
        raise ValueError("manifest_sha256_mismatch")
    data = read_object(raw)
    count = _validate(data)
    candidates, values = [None] * count, [None] * count
    for row in data["candidates"]:
        names = _files(data["record_id"], row["requested_rank"])
        files = {}
        for key, ref in row["artifacts"].items():
            if key not in names or ref["path"] != names[key]:
                raise ValueError("unexpected_artifact_path")
            artifact = path.parent / names[key]
            if (
                artifact.is_symlink()
                or not artifact.is_file()
                or _sha(artifact) != ref["sha256"]
            ):
                raise ValueError(f"changed_or_missing_{key}")
            files[key] = artifact
        if row["status"] != "valid":
            continue
        molsys, scores, mapping = read_candidate(
            files, data["length"], data["sequence_sha256"]
        )
        if _digest(mapping) != _digest({key: row[key] for key in mapping}):
            raise ValueError("inconsistent_candidate_mapping")
        index = row["output_index"]
        restored = msm.convert(str(files["h5msm"]), to_form="molsysmt.MolSys")
        verify_native(molsys, restored)
        candidates[index] = restored
        values[index] = scores
    return {
        "manifest": str(path),
        "manifest_sha256": digest,
        "candidates": candidates,
        "confidence": values,
        "report": data,
    }
