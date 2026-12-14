"""Verify correspondence with independent atom, structure and chemical-state axes."""

import numpy as np
import pandas as pd
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import (
    ArgumentError,
    NotCompatibleConversionError,
    StructuralInconsistencyError,
)
from molsysmt.native import Structures

TARGETS = ("openmm.Topology", "openmm.Modeller", "mdtraj.Topology", "mdtraj.Trajectory")


@pytest.fixture
def system():
    builder = msm.MolSysBuilder()
    for name, atom, label in zip(
        ("N0", "C1", "O2"), ("N", "C", "O"), ("11", "22", "33")
    ):
        builder.add_atom(atom_name=name, atom_type=atom, atom_id=label)
    group = builder.add_group([0, 1, 2], group_name="LIG", group_id="07")
    builder.add_chain([group], chain_id="Q")
    builder.add_bond(0, 1, bond_order=2)
    builder.add_bond(1, 2, bond_order=1)
    builder.set_coordinates(puw.quantity(np.arange(18.0).reshape(2, 3, 3), "nm"))
    source = builder.build()
    msm.set(source, formal_charge=[1, None, -1])
    source.chemical_states.append_state()
    msm.set(source, chemical_state=1, formal_charge=[-1, 0, 1])
    msm.set(source, structure_chemical_state_index=[0, 1])
    return source


@pytest.fixture
def series():
    xyz = np.arange(27.0).reshape(3, 3, 3)
    return Structures(
        coordinates=puw.quantity(xyz, "nm"),
        velocities=puw.quantity(xyz + 10, "nm/ps"),
        occupancy=np.arange(9.0).reshape(3, 3) / 10,
        b_factor=puw.quantity(xyz[:, :, 1], "nm**2"),
        time=puw.quantity(np.array([0.0, 2.0, 5.0]), "ps"),
    )


def _check_series(out, series, atoms, structures):
    for name, unit in (
        ("coordinates", "nm"),
        ("velocities", "nm/ps"),
        ("b_factor", "nm**2"),
    ):
        expected = puw.get_value(getattr(series, name), to_unit=unit)[structures][
            :, atoms
        ]
        np.testing.assert_array_equal(
            puw.get_value(getattr(out, name), to_unit=unit), expected
        )
    np.testing.assert_array_equal(out.occupancy, series.occupancy[structures][:, atoms])
    np.testing.assert_array_equal(
        puw.get_value(out.time, to_unit="ps"), np.array([0.0, 2.0, 5.0])[structures]
    )


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("selection", [[2, 0], [1, 2, 0]])
@pytest.mark.parametrize("file_reference", [False, True])
def test_trajectory_follows_reference_inventory_even_after_reopening(
    system, series, selection, reverse, file_reference, tmp_path
):
    ref = msm.extract(system, structure_indices=[0])
    source = (
        msm.convert(ref, to_form=str(tmp_path / "source.h5msm"))
        if file_reference
        else ref
    )
    original = puw.get_value(ref.structures.coordinates).copy()
    items = [series, source] if reverse else [source, series]
    structures = [2, 0, 2]
    retained = sorted(selection)
    result = msm.convert(items, selection=selection, structure_indices=structures)
    path = msm.convert(
        items,
        to_form=str(tmp_path / "out.h5msm"),
        selection=selection,
        structure_indices=structures,
    )
    for current in (result, msm.convert(path)):
        assert current.topology.atoms.atom_id.tolist() == [
            ("11", "22", "33")[i] for i in retained
        ]
        _check_series(current.structures, series, retained, structures)
        assert current.chemical_states.n_chemical_states == 2
        assert pd.isna(current._get_structure_chemical_state_indices()).all()
    np.testing.assert_array_equal(puw.get_value(ref.structures.coordinates), original)
    assert ref._get_structure_chemical_state_indices().tolist() == [0]


def test_coordinate_only_output_literal_axis_and_reference_ownership(system, series):
    ref = msm.extract(system, structure_indices=[0])
    original = puw.get_value(ref.structures.coordinates).copy()
    items = [ref, series]
    out = msm.convert(
        items,
        to_form="molsysmt.Structures",
        selection=[2, 0],
        structure_indices=[2, 0, 2],
    )
    _check_series(out, series, [2, 0], [2, 0, 2])
    composed = msm.convert(items, copy_if_all=False)
    assert composed is not ref
    _check_series(composed.structures, series, [0, 1, 2], [0, 1, 2])
    np.testing.assert_array_equal(puw.get_value(ref.structures.coordinates), original)
    with pytest.raises(ArgumentError):
        msm.convert(items, selection=[2, 0, 2])


def _chemistry(item, target):
    top = getattr(item, "topology", item)
    if target.startswith("openmm"):
        atoms = list(top.atoms())
        charges = [a.formalCharge for a in atoms]
        bonds = list(top.bonds())
    else:
        atoms = list(top.atoms)
        charges = [a.formal_charge for a in atoms]
        bonds = list(top.bonds)
    assert [a.name for a in atoms] == ["N0", "C1"]
    return charges, [(b[0].index, b[1].index, b.order) for b in bonds]


@pytest.mark.parametrize("target", TARGETS)
@pytest.mark.parametrize(
    "options, state",
    [({}, 0), ({"chemical_state": 1}, 1), ({"chemical_state": "structure"}, 1)],
)
def test_selected_state_supplies_both_bonds_and_charges(system, target, options, state):
    pytest.importorskip(target.split(".")[0])
    output, report = msm.convert(
        system,
        to_form=target,
        selection=[1, 0],
        structure_indices=[1],
        return_report=True,
        **options,
    )
    assert report.chemical_state_index == state
    assert any(i.kind == "state_collapse" for i in report.issues)
    assert not {"formal_charge", "bond_order"} & {i.attribute for i in report.issues}
    assert _chemistry(output, target) == (
        ([1, None], [(0, 1, 2)]) if state == 0 else ([-1, 0], [])
    )
    assert system.chemical_states.reference_chemical_state_index == 0
    if state == 1:
        with pytest.raises(NotCompatibleConversionError):
            msm.convert(
                system, to_form=target, structure_indices=[1], strict=True, **options
            )


@pytest.mark.parametrize("target", TARGETS)
def test_one_topology_cannot_use_multiple_or_unknown_states(system, series, target):
    pytest.importorskip(target.split(".")[0])
    options = dict(to_form=target, chemical_state="structure")
    with pytest.raises(StructuralInconsistencyError, match="multiple chemical states"):
        msm.convert(system, **options)
    ref = msm.extract(system, structure_indices=[0])
    with pytest.raises(
        StructuralInconsistencyError, match="no chemical-state association"
    ):
        msm.convert([ref, series], structure_indices=[2], return_report=True, **options)
    with pytest.raises((StructuralInconsistencyError, ArgumentError)):
        msm.convert(system, structure_indices=[], **options)


@pytest.mark.parametrize("target", TARGETS)
def test_external_projection_matches_native_axes_and_records_both_steps(
    system, series, target, tmp_path, monkeypatch
):
    pytest.importorskip(target.split(".")[0])
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "journal"))
    ref = msm.extract(system, structure_indices=[0])
    for items in ([ref, series], [series, ref]):
        (output, report), view = msm.convert(
            items,
            to_form=target,
            selection=[1, 0],
            structure_indices=[2, 0, 2],
            chemical_state=1,
            return_report=True,
            return_recorda=True,
        )
        assert report.from_form == tuple(msm.get_form(item) for item in items)
        assert report.chemical_state_index == 1
        assert _chemistry(output, target) == ([-1, 0], [])
        expected = puw.get_value(series.coordinates, to_unit="nm")[[2, 0, 2], :2]
        if target == "openmm.Modeller":
            from openmm import unit

            np.testing.assert_array_equal(
                output.positions.value_in_unit(unit.nanometer), expected[0]
            )
        elif target == "mdtraj.Trajectory":
            np.testing.assert_array_equal(output.xyz, expected)
            np.testing.assert_array_equal(output.time, [5, 0, 5])
        path = recorda.inspect_operation(
            view.journal_path, view.operation_id
        ).operations[0]["outputs"]["conversion_path"]
        assert path[0]["reference_projection"] == dict(
            inventory_form="molsysmt.MolSys",
            source_atom_indices=[0, 1],
            trajectory_structure_indices=[2, 0, 2],
            reference_structure_count=1,
            chemical_state_association="unknown",
        )
        assert path[-1]["chemical_state_projection"] == dict(
            requested=1, chemical_state_index=1, n_chemical_states=2
        )
