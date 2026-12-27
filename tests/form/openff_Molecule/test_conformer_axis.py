"""Compare resident conformer inventories with the single OpenFF topology pose."""

import numpy as np
import pytest

import molsysmt as msm

Molecule = pytest.importorskip("openff.toolkit").Molecule
unit = pytest.importorskip("openff.units").unit
FF, FFT, RD = "openff.Molecule", "openff.Topology", "rdkit.Mol"
NATIVE, STRUCT = "molsysmt.MolSys", "molsysmt.Structures"


def _item(form, n):
    pytest.importorskip("rdkit.Chem")
    mol = Molecule.from_smiles("O")
    for i in range(n):
        mol.add_conformer((np.eye(3) + i) * unit.nanometer)
    if form == FFT:
        return mol.to_topology()
    if form == RD:
        return mol.to_rdkit()
    return mol


@pytest.mark.parametrize("form,count", [(RD, 2), (FF, 2), (FFT, 1)])
@pytest.mark.parametrize("n", [0, 2])
def test_count_without_coordinates_or_projection(monkeypatch, form, count, n):
    import importlib

    from molsysmt.form import _dict_modules

    item = _item(form, n)
    if n == 0:
        count = 0

    def forbidden(*args, **kwargs):
        pytest.fail("Reading coordinates to count conformers")

    module = _dict_modules[form]
    monkeypatch.setattr(module, "to_molsysmt_Structures", forbidden, raising=False)
    provider = importlib.import_module(module.__name__ + ".to_molsysmt_Structures")
    monkeypatch.setattr(provider, "to_molsysmt_Structures", forbidden)
    if form == FFT:
        monkeypatch.setattr(type(item), "get_positions", forbidden)
    elif form == FF:
        monkeypatch.setattr(type(item), "conformers", property(forbidden))
    else:
        monkeypatch.setattr(type(item), "GetConformers", forbidden)
    assert msm.get(item, n_structures=True) == count
    assert msm.get(item, n_structures=True, structure_indices=[]) == 0
    if count:
        assert (
            msm.get(item, n_structures=True, structure_indices=[count - 1, 0, 0]) == 3
        )
    with pytest.raises(msm.ArgumentError, match="structure_indices"):
        msm.get(item, n_structures=True, structure_indices=[count])


@pytest.mark.parametrize("form", [RD, FF, FFT])
@pytest.mark.parametrize("target", [RD, FF, NATIVE, STRUCT])
def test_absent_conformers_reject_positive_request(form, target):
    item = _item(form, 0)
    for function in (msm.get_conversion_report, msm.convert):
        with pytest.raises(msm.ArgumentError, match="structure_indices"):
            function(item, to_form=target, structure_indices=[0])


@pytest.mark.parametrize("form", [RD, FF, FFT])
@pytest.mark.parametrize("target", [RD, FF, NATIVE, STRUCT])
def test_no_structure_request_keeps_graph_and_leaves_source_unchanged(form, target):
    item = _item(form, 2)
    result = msm.convert(item, to_form=target, structure_indices=None)
    if target == RD:
        assert result.GetNumConformers() == 0 and result.GetNumAtoms() == 3
    elif target == FF:
        assert result.n_conformers == 0 and result.n_atoms == 3
    else:
        if target == NATIVE:
            assert result.topology.n_atoms == 3
            result = result.structures
        assert result.n_structures == 0 and result.coordinates is None
    assert msm.get(item, n_structures=True) == (1 if form == FFT else 2)


def test_opted_in_first_conformers_define_one_position_set():
    source = _item(FF, 2).to_topology()
    source.add_molecule(_item(FF, 2))
    assert msm.get(source, n_structures=True) == 0
    options = dict(to_form=STRUCT, structure_indices=[0, 0])
    with pytest.raises(msm.ArgumentError, match="structure_indices"):
        msm.convert(source, **options)
    result, report = msm.convert(
        source, **options, use_first_conformers=True, return_report=True
    )
    expected = np.vstack((np.eye(3), np.eye(3)))
    np.testing.assert_allclose(
        msm.pyunitwizard.get_value(result.coordinates, to_unit="nm"),
        [expected, expected],
    )
    assert {i.attribute for i in report.issues} >= {"coordinates"}
    assert msm.get(source, n_structures=True) == 0
