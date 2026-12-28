"""Resolve one AFDB descriptor and its assets within a public query."""

import re
from pathlib import Path
from urllib.parse import urlsplit

from molsysmt._private.query_readers import read_input
from molsysmt._private.smonitor import FormatError
from molsysmt._recorda import captures_outputs, record_conversion_result

from .is_form import _pattern

_HOST = "alphafold.ebi.ac.uk"


def _invalid(reason):
    raise FormatError(reason=reason, caller=__name__)


def _model(item):
    match = _pattern.fullmatch(item.removeprefix("alphafold_id:"))
    if match is None:
        _invalid("Expected an AlphaFold model identifier.")
    return match["model"], match["accession"], match["version"]


def _fetch(item):
    import json
    import time
    from urllib.error import HTTPError
    from urllib.request import Request, urlopen

    model, accession, version = _model(item)
    request = Request(
        f"https://{_HOST}/api/prediction/{accession}",
        headers={"Accept": "application/json"},
    )
    for attempt in range(3):
        try:
            with urlopen(request, timeout=30) as response:
                raw = response.read()
            break
        except HTTPError as exc:
            if exc.code != 500 or attempt == 2:
                raise
            time.sleep(2 ** (attempt + 1))
    try:
        rows = json.loads(raw)
    except (ValueError, UnicodeError) as error:
        raise FormatError(
            reason="Invalid AlphaFold response.", caller=__name__
        ) from error
    if not isinstance(rows, list):
        _invalid("Expected a list of AlphaFold models.")
    matches = []
    for row in rows:
        if not isinstance(row, dict):
            _invalid("Invalid AlphaFold descriptor.")
        identifiers = [row[k] for k in ("modelEntityId", "entryId") if row.get(k)]
        if model not in identifiers:
            continue
        if (
            any(value != model for value in identifiers)
            or row.get("uniprotAccession", accession) != accession
        ):
            _invalid(f"Conflicting AlphaFold identifiers for {model}.")
        advertised = str(row.get("latestVersion", ""))
        if not re.fullmatch("[1-9][0-9]*", advertised):
            _invalid(f"Missing or invalid model version for {model}.")
        if version is None or version == advertised:
            matches.append(row)
    if len(matches) != 1:
        _invalid(
            f"Expected one matching AlphaFold descriptor for {item}, found {len(matches)}."
        )
    row = matches[0]
    facts = {
        "model_id": model,
        "accession": accession,
        "model_version": int(row["latestVersion"]),
        "version_requested": int(version) if version else None,
    }
    if captures_outputs():
        from hashlib import sha256

        facts["metadata_sha256"] = sha256(raw).hexdigest()
    return row, facts


def _asset(row, facts, extension):
    url = row.get(extension + "Url")
    name = f"{facts['model_id']}-model_v{facts['model_version']}.{extension}"
    if not isinstance(url, str):
        _invalid(f"No {extension} resource declared for this AlphaFold model.")
    parts = urlsplit(url)
    if (
        parts.scheme != "https"
        or parts.netloc != _HOST
        or parts.path != "/files/" + name
    ):
        _invalid(f"AlphaFold resource does not identify {name}.")
    return url, name


def _download(row, facts, extension, output_filename):
    from molsysmt._private.download import download_with_retries

    url, name = _asset(row, facts, extension)
    return download_with_retries(
        url=url,
        output_filename=name if output_filename is None else output_filename,
        resource=name,
        provider="AlphaFold DB",
        caller=__name__,
    )


def _evidence(path, extension, facts):
    if not captures_outputs():
        return {}
    from hashlib import file_digest

    with open(path, "rb") as stream:
        return dict(
            facts, format=extension, sha256=file_digest(stream, "sha256").hexdigest()
        )


def download_entry(item, extension, output_filename, atom_indices, structure_indices):
    from .._structure_entry import require_whole_entry

    require_whole_entry(atom_indices, structure_indices, form="string:alphafold_id")
    row, facts = read_input(item, _fetch)
    path = _download(row, facts, extension, output_filename)
    record_conversion_result("alphafold_entry", **_evidence(path, extension, facts))
    return path


def _read_container(item):
    from tempfile import TemporaryDirectory

    from molsysmt.native.bcif_file_handler import BinaryCifFileHandler
    from molsysmt.native.cif_file_handler import CifFileHandler

    row, facts = read_input(item, _fetch)
    if row.get("bcifUrl"):
        extension, reader = "bcif", BinaryCifFileHandler
    else:
        extension, reader = "cif", CifFileHandler
    with TemporaryDirectory() as scratch:
        path = _download(row, facts, extension, Path(scratch) / ("entry." + extension))
        documents = reader(path).read_containers()
        if len(documents) != 1:
            _invalid("Expected one data block for the selected AlphaFold model.")
        document = documents[0]
        entry = document.getObj("entry")
        if (
            entry is None
            or entry.getRowCount() != 1
            or not entry.hasAttribute("id")
            or entry.getValue("id", 0) != facts["model_id"]
        ):
            _invalid(
                "The downloaded model entry does not match the requested AlphaFold identifier."
            )
        return document, _evidence(path, extension, facts)


def container(item):
    document, facts = read_input(item, _read_container)
    record_conversion_result("alphafold_entry", **facts)
    return document


def project(item, atom_indices="all", structure_indices="all", get_missing_bonds=True):
    from ..mmcif_PdbxContainers_DataContainer._model_axis import project_ensemble

    return project_ensemble(
        container(item),
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        get_missing_bonds=get_missing_bonds,
    )


def native(item):
    return read_input(item, project)


def sequence(item):
    """Return the descriptor sequence without inferring group correspondence."""
    row, facts = read_input(item, _fetch)
    text = row.get("sequence") or row.get("uniprotSequence")
    if not isinstance(text, str) or not text.isascii() or not text.isalpha():
        _invalid("Missing or invalid AlphaFold sequence.")
    for prefix, key in (("sequence", "sequence"), ("uniprot", "uniprotSequence")):
        if row.get(key) is not None and row[key] != text:
            _invalid("Conflicting AlphaFold sequence fields.")
        start, end = row.get(prefix + "Start"), row.get(prefix + "End")
        if start is None and end is None:
            continue
        if (
            type(start) is not int
            or type(end) is not int
            or start < 1
            or end - start + 1 != len(text)
        ):
            _invalid("AlphaFold sequence length does not match its declared interval.")
    record_conversion_result(
        "alphafold_entry", **facts, format="sequence", n_positions=len(text)
    )
    return text
