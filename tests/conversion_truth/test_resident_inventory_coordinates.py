"""Exercise selected identities against source coordinates independently of the route."""

from itertools import permutations

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt.native import Structures

SELECTIONS = [list(p) for n in (2, 3) for p in permutations(range(3), n)]


def _read(result, target):
    if target == "molsysmt.MolSys":
        return result.topology.atoms.atom_name.tolist(), puw.get_value(
            result.structures.coordinates, to_unit="nm"
        )[0]
    if target == "mdtraj.Trajectory":
        return [a.name for a in result.topology.atoms], result.xyz[0]
    return [a.name for a in result.topology.atoms()], puw.get_value(
        result.positions, to_unit="nm"
    )


@pytest.fixture
def inventory():
    md = pytest.importorskip("mdtraj")
    pytest.importorskip("openmm")
    top = md.Topology()
    group = top.add_residue("GLY", top.add_chain("A"))
    for label, element in zip(
        ("N", "CA", "O"),
        (md.element.nitrogen, md.element.carbon, md.element.oxygen),
        strict=True,
    ):
        top.add_atom(label, element, group)
    return top


def _structures(with_time):
    result = Structures()
    xyz = np.array([[[0.0, 0.2, 0.3], [1.0, 0.5, 0.6], [2.0, 0.8, 0.9]]])
    result.append(
        coordinates=puw.quantity(xyz, "nm"),
        time=puw.quantity([4.0], "ps") if with_time else None,
    )
    return result


@pytest.mark.parametrize(
    "source", ["openmm.Topology", "mdtraj.Topology", "molsysmt.Topology"]
)
@pytest.mark.parametrize(
    "target", ["molsysmt.MolSys", "openmm.Modeller", "mdtraj.Trajectory"]
)
@pytest.mark.parametrize("with_time", [True, False])
def test_every_order_preserves_source_atom_position_pairs(
    inventory, source, target, with_time
):
    topology = msm.convert(inventory, to_form=source)
    structures = _structures(with_time)
    initial = puw.get_value(structures.coordinates, to_unit="nm").copy()
    names = np.array(["N", "CA", "O"])
    for selection in SELECTIONS:
        result, report = msm.convert(
            [topology, structures],
            to_form=target,
            selection=selection,
            strict=True,
            return_report=True,
        )
        labels, xyz = _read(result, target)
        assert labels == names[sorted(selection)].tolist()
        np.testing.assert_allclose(
            xyz,
            initial[0, sorted(selection)],
            atol=1e-7,
            rtol=0,
            err_msg=str((source, target, selection)),
        )
        assert not report.is_exhaustive
    np.testing.assert_array_equal(
        puw.get_value(structures.coordinates, to_unit="nm"), initial
    )


@pytest.mark.parametrize(
    "target", ["openmm.Modeller", "pdbfixer.PDBFixer", "molsysmt.MolSys"]
)
def test_topology_with_full_coordinates_uses_retained_source_axis(inventory, target):
    if target == "pdbfixer.PDBFixer":
        pytest.importorskip("pdbfixer")
    source = inventory.to_openmm()
    xyz = _structures(False).coordinates
    result = msm.convert(source, to_form=target, selection=[2, 0, 2], coordinates=xyz)
    names, positions = _read(result, target)
    assert names == ["N", "O"]
    np.testing.assert_array_equal(positions, puw.get_value(xyz)[0, [0, 2]])
    assert source.getNumAtoms() == 3


@pytest.mark.parametrize("with_time", [False, True])
def test_extra_time_cannot_change_pdbfixer_atom_correspondence(inventory, with_time):
    pytest.importorskip("pdbfixer")
    structures = _structures(with_time)
    initial = puw.get_value(structures.coordinates, to_unit="nm")
    for selection in SELECTIONS:
        result = msm.convert(
            [inventory.to_openmm(), structures],
            to_form="pdbfixer.PDBFixer",
            selection=selection,
        )
        labels, xyz = _read(result, "pdbfixer.PDBFixer")
        assert labels == np.array(["N", "CA", "O"])[sorted(selection)].tolist()
        np.testing.assert_allclose(
            xyz, initial[0, sorted(selection)], atol=1e-7, rtol=0
        )


@pytest.mark.parametrize(
    "target",
    ["openmm.Modeller", "mdtraj.Trajectory", "pdbfixer.PDBFixer", "molsysmt.MolSys"],
)
def test_repeated_selection_keeps_unique_inventory_and_all_coordinate_columns(
    inventory, target
):
    if target == "pdbfixer.PDBFixer":
        pytest.importorskip("pdbfixer")
    import mdtraj

    xyz = np.arange(18, dtype=np.float32).reshape(2, 3, 3) / 10
    traj = mdtraj.Trajectory(xyz.copy(), inventory)
    traj.unitcell_vectors = np.stack([np.eye(3), 2 * np.eye(3)])
    model = msm.convert(
        traj, to_form=target, selection=[2, 0, 2], structure_indices=[1]
    )
    names, positions = _read(model, target)
    assert names == ["N", "O"]
    np.testing.assert_allclose(positions, xyz[1, [0, 2]], atol=1e-7, rtol=0)
    if target in {"openmm.Modeller", "pdbfixer.PDBFixer"}:
        from openmm import unit

        np.testing.assert_allclose(
            model.topology.getPeriodicBoxVectors().value_in_unit(unit.nanometer),
            2 * np.eye(3),
            atol=1e-6,
        )
    np.testing.assert_array_equal(traj.xyz, xyz)


@pytest.mark.parametrize("provider", ["openmm", "mdtraj"])
def test_recorda_exposes_the_axis_used_by_the_resident_inventory(
    inventory, provider, tmp_path, monkeypatch
):
    pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    if provider == "openmm":
        source = inventory.to_openmm()
        kwargs = {"coordinates": _structures(False).coordinates}
    else:
        import mdtraj

        source = mdtraj.Trajectory(
            puw.get_value(_structures(False).coordinates), inventory
        )
        kwargs = {}
    _, view = msm.convert(
        source,
        to_form="openmm.Modeller",
        selection=[2, 0, 2],
        return_recorda=True,
        **kwargs,
    )
    leg = view.operations[0]["outputs"]["conversion_path"][-1]
    assert leg[provider + "_inventory"]["source_atom_indices"] == [0, 2]
    assert leg[provider + "_inventory"]["n_atoms"] == 2


def test_modeller_refuses_mismatched_geometry(inventory):
    from molsysmt._private.smonitor import ArgumentError

    with pytest.raises(
        ArgumentError, match="one position per source atom or per retained atom"
    ):
        msm.convert(
            inventory.to_openmm(),
            to_form="openmm.Modeller",
            selection=[0, 2],
            coordinates=puw.quantity(np.zeros((1, 1, 3)), "nm"),
        )


@pytest.mark.parametrize("periodic", [False, True])
def test_openmm_native_inventory_accepts_empty_structure_axis(inventory, periodic):
    from openmm import Vec3, unit

    inventory.add_bond(inventory.atom(0), inventory.atom(1))
    top = inventory.to_openmm()
    if periodic:
        top.setPeriodicBoxVectors(
            (Vec3(2, 0, 0), Vec3(0, 2, 0), Vec3(0, 0, 2)) * unit.nanometer
        )
    structures = _structures(False)
    initial = puw.get_value(structures.coordinates, to_unit="nm").copy()
    combined = [top, structures]
    native = msm.convert(combined, selection=[1, 0], structure_indices=[])
    assert msm.get(native, n_atoms=True, n_bonds=True, n_structures=True) == [2, 1, 0]
    assert native.topology.atoms.atom_name.tolist() == ["N", "CA"]
    assert native.structures.box is None
    assert native.structures.coordinates is None
    component_ids, component_names = msm.get(
        combined, element="component", component_index=True, component_name=True
    )
    assert list(component_ids) == [0, 1]
    assert len(component_names) == 2
    np.testing.assert_array_equal(
        puw.get_value(structures.coordinates, to_unit="nm"), initial
    )
    assert (top.getPeriodicBoxVectors() is not None) == periodic


def test_empty_native_axis_still_checks_atoms_and_pose_requirements(inventory):
    from molsysmt._private.smonitor import ArgumentError

    top = inventory.to_openmm()
    with pytest.raises(ArgumentError, match="one position per source atom"):
        msm.convert(
            top,
            to_form="molsysmt.MolSys",
            coordinates=puw.quantity(np.empty((0, 2, 3)), "nm"),
        )
    with pytest.raises(ArgumentError, match="Supply a coordinate structure"):
        msm.convert(
            top,
            to_form="openmm.Modeller",
            coordinates=puw.quantity(np.empty((0, 3, 3)), "nm"),
        )
