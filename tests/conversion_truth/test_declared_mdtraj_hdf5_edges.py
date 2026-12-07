"""Check selected MDTraj HDF5 conversions against the provider input."""

from contextlib import nullcontext
from pathlib import Path

import h5py
import numpy as np
import pytest

import molsysmt as msm
from devtools.scripts.audit_conversion_execution import (
    declared_edges,
    planned_edges,
    read_plan,
)
from tests.conversion_truth.test_declared_native_edges import (
    MDTRAJ_HDF5_FORMS,
    _execute_direct,
)

TARGETS = {"molsysmt.Topology", "molsysmt.Structures", "molsysmt.MolSys", "file:h5msm"}
EDGES = sorted(
    (source, target)
    for source, target in planned_edges(declared_edges(), read_plan())
    if source in MDTRAJ_HDF5_FORMS and target in TARGETS
)


@pytest.fixture
def hdf5_source(tmp_path):
    mdtraj = pytest.importorskip("mdtraj")
    path = tmp_path / "source.h5"
    topology = mdtraj.Topology()
    chain = topology.add_chain(chain_id="A")
    first = topology.add_residue("ALA", chain, resSeq=17)
    second = topology.add_residue("GLY", chain, resSeq=42)
    for name, element, group in (
        ("N", mdtraj.element.nitrogen, first),
        ("CA", mdtraj.element.carbon, first),
        ("N", mdtraj.element.nitrogen, second),
        ("C", mdtraj.element.carbon, second),
    ):
        topology.add_atom(name, element, group)
    topology.add_bond(topology.atom(0), topology.atom(1))
    topology.add_bond(topology.atom(1), topology.atom(3))
    xyz = np.arange(36, dtype=np.float32).reshape(3, 4, 3) / 17
    time = np.array([0.25, 3.5, 9.75], dtype=np.float32)
    lengths = np.array([[3, 4, 5], [4, 5, 6], [5, 6, 7]], dtype=np.float32)
    box = lengths[:, :, None] * np.eye(3)
    with mdtraj.formats.HDF5TrajectoryFile(str(path), "w") as writer:
        writer.topology = topology
        writer.write(
            xyz, time=time, cell_lengths=lengths, cell_angles=np.full((3, 3), 90.0)
        )
    return path, xyz, time, box


@pytest.mark.parametrize(
    "source_form,target", EDGES, ids=[f"{s}->{t}" for s, t in EDGES]
)
@pytest.mark.parametrize("route", ["direct", "public"])
def test_selected_mdtraj_hdf5_edge(source_form, target, route, hdf5_source, tmp_path):
    mdtraj = pytest.importorskip("mdtraj")
    path, xyz, time, box = hdf5_source
    original = path.read_bytes()
    atoms, structures = [1, 3], [2, 0, 2]
    file_output = target == "file:h5msm"
    destination = tmp_path / "selected.h5msm"
    kwargs = {"output_filename": str(destination)} if file_output else {}
    from_file = source_form == "file:h5"
    puw = msm.pyunitwizard
    units = [
        "angstrom" if unit == "nm" else unit
        for unit in puw.configure.get_standard_units()
    ]

    with (
        nullcontext(str(path)) if from_file else mdtraj.open(str(path)) as source,
        puw.context(standard_units=units),
    ):
        assert msm.get_form(source) == source_form
        if not from_file:
            source.seek(1)
        if route == "direct":
            if target != "molsysmt.Topology":
                kwargs["structure_indices"] = structures
            result = _execute_direct(
                source_form, target, source, atom_indices=atoms, **kwargs
            )
        else:
            result = msm.convert(
                source,
                to_form=target,
                selection=atoms,
                structure_indices=structures,
                **kwargs,
            )
        assert msm.get_form(result) == target
        if not from_file:
            assert source.tell() == 1
        if file_output:
            assert Path(result) == destination
            with h5py.File(result) as stored:
                assert stored.attrs["version"] == (
                    "1.0" if route == "public" else "0.4"
                )
            result = msm.convert(result, to_form="molsysmt.MolSys")
    assert path.read_bytes() == original

    if target != "molsysmt.Structures":
        topology = result if target == "molsysmt.Topology" else result.topology
        assert topology.atoms["atom_name"].tolist() == ["CA", "C"]
        assert topology.atoms["group_index"].tolist() == [0, 1]
        assert topology.groups["group_name"].tolist() == ["ALA", "GLY"]
        assert topology.groups["group_id"].tolist() == ["17", "42"]
    if target == "molsysmt.Topology":
        return
    if target != "molsysmt.Structures":
        bonds = result.chemical_states.get_bonds()
        assert bonds[["atom1_index", "atom2_index"]].to_numpy().tolist() == [[0, 1]]
    output = result if target == "molsysmt.Structures" else result.structures
    np.testing.assert_allclose(
        puw.get_value(output.coordinates, to_unit="nm"), xyz[structures][:, atoms]
    )
    np.testing.assert_allclose(
        puw.get_value(output.time, to_unit="ps"), time[structures]
    )
    np.testing.assert_allclose(
        puw.get_value(output.box, to_unit="nm"), box[structures], atol=1e-6
    )
