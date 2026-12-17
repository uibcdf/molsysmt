"""Exercise the OpenFF topology position set separately from the molecular graphs."""

from importlib.util import find_spec

import numpy as np
import pytest

if find_spec("openff") is None or find_spec("openff.toolkit") is None:
    pytest.skip("openff-toolkit is not installed", allow_module_level=True)

from openff.toolkit import Molecule, Topology
from openff.units import unit

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import ArgumentError, NotCompatibleConversionError


def _water(offset=0, *, count=1):
    molecule = Molecule.from_smiles("O")
    for i in range(count):
        molecule.add_conformer(
            (np.arange(9, dtype=float).reshape(3, 3) + offset + 10 * i) * unit.angstrom
        )
    molecule.partial_charges = np.array([-0.8, 0.4, 0.4]) * unit.elementary_charge
    return molecule


def _nm(value):
    return puw.get_value(value, to_unit="nm")


@pytest.mark.parametrize("length,time", [("nm", "ps"), ("pm", "fs")])
def test_one_position_set_units_repetition_and_selected_inventory(length, time):
    source = Topology.from_molecules([_water()])
    box = np.array([[20.0, 0, 0], [1.0, 21.0, 0], [-2.0, 1.0, 22.0]])
    source.box_vectors = box * unit.angstrom
    initial = source.get_positions().m_as("nanometer").copy()
    expected = np.arange(9).reshape(3, 3) / 10
    assert msm.has_attribute(source, "coordinates")
    assert msm.has_attribute(source, "box")
    assert msm.get(source, n_structures=True) == 1
    with puw.context(standard_units=[length, time, "radians", "elementary_charge"]):
        values = msm.get(
            source,
            element="atom",
            selection=[2, 0, 2],
            coordinates=True,
            formal_charge=True,
            partial_charge=True,
            output_type="dictionary",
        )
        assert values["formal_charge"] == [0, 0, 0]
        np.testing.assert_allclose(
            puw.get_value(values["partial_charge"], to_unit="elementary_charge"),
            [0.4, -0.8, 0.4],
        )
        np.testing.assert_allclose(
            _nm(values["coordinates"]), expected[None, [2, 0, 2]]
        )
        np.testing.assert_allclose(_nm(msm.get(source, box=True)), box[None] / 10)
        indices, positions = msm.get(
            source, structure_index=True, coordinates=True, structure_indices=[0, 0]
        )
        assert indices == [0, 0]
        np.testing.assert_allclose(_nm(positions), np.stack([expected, expected]))
        for target in ["molsysmt.MolSys", "molsysmt.Structures"]:
            result = msm.convert(
                source, to_form=target, selection=[2, 0, 2], structure_indices=[0, 0]
            )
            if target == "molsysmt.MolSys":
                assert msm.get(result, element="atom", atom_id=True) == ["0", "2"]
                np.testing.assert_allclose(
                    np.asarray(result.molecular_mechanics.partial_charge, dtype=float),
                    [-0.8, 0.4],
                )
                result = result.structures
                atoms = [0, 2]
            else:
                atoms = [2, 0, 2]
            np.testing.assert_allclose(
                _nm(result.coordinates), np.stack([expected[atoms]] * 2)
            )
            np.testing.assert_allclose(_nm(result.box), np.stack([box / 10] * 2))
            assert not np.shares_memory(
                puw.get_value(result.coordinates), source.molecule(0).conformers[0].m
            )
            assert not np.shares_memory(puw.get_value(result.box), source.box_vectors.m)
    np.testing.assert_array_equal(source.get_positions().m_as("nanometer"), initial)
    np.testing.assert_allclose(source.box_vectors.m_as("angstrom"), box)


def test_unrelated_ensembles_keep_chemistry_and_report_omitted_conformers(monkeypatch):
    source = Topology.from_molecules([_water(count=2), _water(30)])

    def unread(*args):
        pytest.fail("Chemical queries must not read positions")

    with monkeypatch.context() as patch:
        patch.setattr(Topology, "get_positions", unread)
        assert msm.get(source, element="bond", bond_order=True) == [1] * 4
        assert msm.get(source, element="bond", bond_evidence=True) == ["explicit"] * 4
        assert msm.get(source, element="atom", atom_id=True, formal_charge=True) == [
            ["0", "1", "2"] * 2,
            [0] * 6,
        ]
        assert msm.get(source, n_structures=True) == 0
        native, report = msm.convert(
            source, to_form="molsysmt.MolSys", return_report=True
        )
        assert native.structures.coordinates is None
        assert [(i.attribute, i.scope) for i in report.issues] == [
            ("coordinates", "structures")
        ]
        assert "use_first_conformers" in report.issues[0].reason
        with pytest.raises(NotCompatibleConversionError):
            msm.convert(source, to_form="molsysmt.MolSys", strict=True)
    native, report = msm.convert(
        source, to_form="molsysmt.MolSys", use_first_conformers=True, return_report=True
    )
    assert "first conformer" in report.issues[0].reason
    np.testing.assert_allclose(
        _nm(native.structures.coordinates),
        np.r_[np.arange(9), 30 + np.arange(9)].reshape(1, 6, 3) / 10,
    )
    assert [mol.n_conformers for mol in source.molecules] == [2, 1]


def test_explicit_placement_records_effective_axes(tmp_path, monkeypatch):
    recorda = pytest.importorskip("recorda")
    if not hasattr(recorda, "call"):
        pytest.skip("The Recorda development API is required.")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    source = Topology.from_molecules([_water(), _water(30)])
    (native, report), view = msm.convert(
        source,
        to_form="molsysmt.MolSys",
        selection=[4, 0, 4],
        structure_indices=[0, 0],
        use_first_conformers=True,
        return_report=True,
        return_recorda=True,
        strict=True,
    )
    assert not report.is_lossy
    np.testing.assert_allclose(
        _nm(native.structures.coordinates),
        np.array([[[0.0, 1.0, 2.0], [33.0, 34.0, 35.0]]] * 2) / 10,
    )
    leg = view.operations[0]["outputs"]["conversion_path"][-1]
    assert leg["openff_inventory"]["source_atom_indices"] == [0, 4]
    assert leg["openff_geometry"] == dict(
        n_molecules=2,
        position_source="get_positions",
        n_structures=2,
        use_first_conformers=True,
        periodic_box=False,
        n_omitted_conformers=0,
        source_atom_indices=[0, 4],
        source_structure_indices=[0, 0],
    )
    assert recorda.inspect_operation(view.journal_path, view.operation_id) == view


@pytest.mark.parametrize("target", ["molsysmt.MolSys", "molsysmt.Structures"])
def test_absent_box_only_and_empty_axes(target):
    def convert(source, **options):
        value = msm.convert(source, to_form=target, **options)
        return getattr(value, "structures", value)

    for source in [Topology(), Topology.from_molecules([_water(count=0)])]:
        assert not msm.has_attribute(source, "coordinates")
        assert msm.has_attribute(source, "coordinates", include_none=True)
        assert convert(source).n_structures == 0
        source.box_vectors = np.diag([2.0, 3.0, 4.0]) * unit.nanometer
        result = convert(source)
        assert result.n_structures == 1 and result.coordinates is None
        np.testing.assert_allclose(_nm(result.box), np.diag([2.0, 3.0, 4.0])[None])
        np.testing.assert_allclose(
            _nm(msm.get(source, box_lengths=True)), [[2.0, 3.0, 4.0]]
        )
    source = Topology.from_molecules([_water()])
    assert convert(source, selection=[]).coordinates.shape == (1, 0, 3)
    assert convert(source, structure_indices=[]).coordinates.shape == (0, 3, 3)
    for kwargs in [
        {"selection": [3]},
        {"structure_indices": [1]},
        {"use_first_conformers": "yes"},
    ]:
        with pytest.raises(ArgumentError):
            convert(source, **kwargs)
    np.testing.assert_allclose(
        source.get_positions().m_as("angstrom"), np.arange(9).reshape(3, 3)
    )


def test_incomplete_position_set_cannot_be_opted_in():
    source = Topology.from_molecules([_water(), _water(count=0)])
    result, report = msm.convert(
        source, to_form="molsysmt.MolSys", use_first_conformers=True, return_report=True
    )
    assert result.structures.coordinates is None
    assert "no conformer" in report.issues[0].reason
    assert not msm.has_attribute(source, "fractional_bond_order")
    assert not msm.has_attribute(source, "atom_stereochemistry")
    assert msm.has_attribute(source, "fractional_bond_order", include_none=True)


def test_static_exports_separate_assigned_charges_from_positions(monkeypatch):
    source = Topology.from_molecules([_water()])
    source.box_vectors = 2 * np.eye(3) * unit.nanometer
    targets = ["molsysmt.TopologyDict", "molsysmt.MolecularMechanics"]
    with monkeypatch.context() as patch:

        def unread(*args):
            pytest.fail("Preflight must not copy positions")

        patch.setattr(Topology, "get_positions", unread)
        topology, mechanics = msm.get_conversion_report(source, to_form=targets)
    assert {i.attribute for i in topology.issues} >= {
        "box",
        "coordinates",
        "partial_charge",
    }
    assert {i.attribute for i in mechanics.issues if i.scope == "structures"} == {
        "box",
        "coordinates",
    }
    assert all(i.attribute != "partial_charge" for i in mechanics.issues)
    result, actual = msm.convert(
        source, to_form=targets[1], atom_indices=[1, 2], return_report=True
    )
    assert actual == msm.get_conversion_report(
        source, to_form=targets[1], selection=[1, 2]
    )
    np.testing.assert_allclose(
        np.asarray(result.partial_charge, dtype=float), [0.4, 0.4]
    )
    empty = msm.get_conversion_report(source, to_form=targets[0], structure_indices=[])
    assert all(i.scope != "structures" for i in empty.issues)


def test_composed_pdb_path_receives_retained_atoms_in_source_order(tmp_path):
    molecule = _water(30)
    for atom, name in zip(molecule.atoms, ["O", "H1", "H2"], strict=True):
        atom.name = name
        atom.metadata.update(residue_name="HOH", residue_number=2, chain_id="A")
    path = tmp_path / "selected.pdb"
    molecule.properties["atom_map"] = {0: 11}
    source = molecule.to_topology()
    written, report = msm.convert(
        source, to_form=path, atom_indices=[2, 1], return_report=True
    )
    assert str(written) == str(path)
    assert report == msm.get_conversion_report(source, to_form=path, selection=[2, 1])
    assert not any(i.attribute == "atom_map" for i in report.issues)
    assert any(i.attribute == "partial_charge" for i in report.issues)
    records = [
        line
        for line in path.read_text().splitlines()
        if line.startswith(("ATOM  ", "HETATM"))
    ]
    assert [line[12:16].strip() for line in records] == ["H1", "H2"]
    np.testing.assert_allclose(
        [[float(line[i : i + 8]) for i in [30, 38, 46]] for line in records],
        np.arange(33, 39).reshape(2, 3),
    )
