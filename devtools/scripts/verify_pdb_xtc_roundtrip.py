"""Write and independently verify the selected 1U19 trajectory from an installed environment."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import mdtraj as md
import numpy as np

import molsysmt as msm


def write(directory):
    if directory.exists():
        raise FileExistsError(directory)
    data = msm.systems["nglview"]
    pdb, xtc = data["md_1u19.pdb"], data["md_1u19.xtc"]
    source_indices = msm.select(pdb, selection='atom_name=="CA"')
    molsys = msm.convert(
        [pdb, xtc], selection='atom_name=="CA"', structure_indices=[2, 0, 2]
    )
    with TemporaryDirectory(dir=directory.parent) as temporary:
        staged = Path(temporary) / "sample"
        staged.mkdir()
        msm.convert(molsys, to_form=staged / "selected.h5msm")
        np.savetxt(staged / "source_atom_indices.txt", source_indices, fmt="%d")
        staged.rename(directory)


def verify(directory):
    data = msm.systems["nglview"]
    topology = md.load_topology(str(data["md_1u19.pdb"]))
    atoms = [atom for atom in topology.atoms if atom.name == "CA"]
    assert len(atoms) == 348
    source_indices = [atom.index for atom in atoms]
    np.testing.assert_array_equal(
        np.loadtxt(directory / "source_atom_indices.txt", dtype=int), source_indices
    )
    with md.open(str(data["md_1u19.xtc"])) as trajectory:
        xyz, times, steps, boxes = trajectory.read(n_frames=3)
    order = [2, 0, 2]
    molsys = msm.convert(directory / "selected.h5msm")
    get_value = msm.pyunitwizard.get_value
    assert msm.get(molsys, element="atom", atom_id=True) == [
        str(atom.serial) for atom in atoms
    ]
    assert msm.get(molsys, element="atom", group_id=True) == [
        str(atom.residue.resSeq) for atom in atoms
    ]
    np.testing.assert_allclose(
        get_value(msm.get(molsys, coordinates=True), to_unit="nm"),
        xyz[order][:, source_indices],
        atol=1e-6,
        rtol=0,
    )
    np.testing.assert_array_equal(steps[order], [20000, 0, 20000])
    np.testing.assert_array_equal(
        msm.get(molsys, structure_id=True), steps[order].astype(str)
    )
    np.testing.assert_array_equal(times[order], [40, 0, 40])
    np.testing.assert_allclose(
        get_value(msm.get(molsys, time=True), to_unit="ps"), times[order]
    )
    np.testing.assert_allclose(
        get_value(msm.get(molsys, box=True), to_unit="nm"),
        boxes[order],
        atol=1e-6,
        rtol=0,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("write", "verify"))
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    if args.operation == "write":
        write(args.directory)
    else:
        verify(args.directory)
        print("Verified 348 atoms, three structures, XTC steps, times and box vectors.")
