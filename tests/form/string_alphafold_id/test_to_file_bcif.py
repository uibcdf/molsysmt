"""Tests for string_alphafold_id -> file:bcif conversion."""

import json
from io import BytesIO
from pathlib import Path


def test_to_file_bcif_uses_bcif_url_and_default_filename(monkeypatch, tmp_path):
    from molsysmt.form.string_alphafold_id.to_file_bcif import to_file_bcif

    name = "AF-P52789-F1-model_v4.bcif"
    bcif_url = "https://alphafold.ebi.ac.uk/files/" + name
    row = {"entryId": "AF-P52789-F1", "latestVersion": 4, "bcifUrl": bcif_url}

    def metadata(request, **kwargs):
        assert request.full_url == "https://alphafold.ebi.ac.uk/api/prediction/P52789"
        return BytesIO(json.dumps([row]).encode())

    def asset(request, **kwargs):
        assert request.full_url == bcif_url
        return BytesIO(b"BCIF")

    monkeypatch.setattr("urllib.request.urlopen", metadata)
    monkeypatch.setattr("molsysmt._private.download.urlopen", asset)
    monkeypatch.chdir(tmp_path)

    output = to_file_bcif("AF-P52789-F1", skip_digestion=True)
    assert output == name
    assert Path(output).read_bytes() == b"BCIF"
