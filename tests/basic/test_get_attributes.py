"""Check attribute availability on original and converted systems."""

from io import BytesIO
from pathlib import Path

import pytest

import molsysmt as msm
from molsysmt import systems


@pytest.fixture
def entry_181l(monkeypatch):
    import molsysmt._private.download as provider

    def respond(request, timeout):
        assert request.full_url == "https://models.rcsb.org/181l.bcif.gz"
        return BytesIO(Path(systems["T4 lysozyme L99A"]["181l.bcif.gz"]).read_bytes())

    monkeypatch.setattr(provider, "urlopen", respond)
    return "181L"


def test_get_attributes_string_pdb(entry_181l):
    molsys = entry_181l
    attributes = msm.get_attributes(molsys, output_type="dictionary")
    assert attributes["group_name"]
    assert attributes["entity_name"]
    assert attributes["box"]


def test_get_attributes_molsysmt_MolSys():
    molsys = msm.convert(systems["T4 lysozyme L99A"]["181l.h5msm"])
    attributes = msm.get_attributes(molsys, output_type="dictionary")
    assert attributes["group_name"]
    assert attributes["entity_name"]
    assert attributes["box"]


def test_get_attributes_openmm_Topology():
    molsys = msm.convert(
        systems["T4 lysozyme L99A"]["181l.h5msm"], to_form="openmm.Topology"
    )
    attributes = msm.get_attributes(molsys, output_type="dictionary")
    assert attributes["group_name"]
    assert not attributes["entity_name"]
    assert attributes["box"]


def test_get_attributes_string_amino_acids_1():
    molsys = msm.convert(
        systems["T4 lysozyme L99A"]["181l.h5msm"],
        to_form="string:amino_acids_1",
        selection='molecule_type=="protein"',
    )
    attributes = msm.get_attributes(molsys, output_type="dictionary")
    assert attributes["group_name"]
    assert not attributes["entity_name"]
    assert not attributes["box"]


def test_get_attributes_default_list(entry_181l):
    molsys = entry_181l
    attributes = msm.get_attributes(molsys)
    assert isinstance(attributes, list)
    assert "group_name" in attributes
    assert "box" in attributes
