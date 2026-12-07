"""Write, verify and compare selected 1U19 trajectories from installed environments."""

import argparse
import hashlib
import json
from importlib.resources import files
from pathlib import Path
from tempfile import TemporaryDirectory

import mdtraj as md
import numpy as np

import molsysmt as msm

# Measured on the bundled 1U19 files in the published 0.23.0 Conda package.
REFERENCE_SHA256 = {
    "md_1u19.pdb": "e449c380b9eb7921910922eaa97495a1a300a4e1d4a5cdaecedba7a1843740d0",
    "md_1u19.xtc": "8279bc6723a4b2e70d6ef3e83fbbcaeb3f981d80546ef4195b7b1d7ba5815af1",
}


def reference_files():
    return {
        "md_1u19.pdb": files("molsysmt.data.pdb").joinpath("md_1u19.pdb"),
        "md_1u19.xtc": files("molsysmt.data.xtc").joinpath("md_1u19.xtc"),
    }


def fixture_hashes(data):
    hashes = {}
    for name, expected in REFERENCE_SHA256.items():
        with Path(data[name]).open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        if digest != expected:
            raise ValueError(f"The installed {name} differs from the 1U19 reference")
        hashes[name] = digest
    return hashes


def write(directory):
    if directory.exists():
        raise FileExistsError(directory)
    data = reference_files()
    hashes = fixture_hashes(data)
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
        (staged / "source_sha256.json").write_text(json.dumps(hashes, indent=2) + "\n")
        staged.rename(directory)


def check_values(actual, expected):
    for field in ("source_atom_indices", "atom_ids", "group_ids", "steps", "times_ps"):
        np.testing.assert_array_equal(actual[field], expected[field], err_msg=field)
    for field in ("coordinates_nm", "boxes_nm"):
        np.testing.assert_allclose(
            actual[field],
            expected[field],
            atol=1e-6,
            rtol=0,
            equal_nan=False,
            err_msg=field,
        )


def verify(directory, *, require_hashes=False):
    data = reference_files()
    hashes = fixture_hashes(data)
    manifest = directory / "source_sha256.json"
    if require_hashes or manifest.exists():
        if json.loads(manifest.read_text()) != hashes:
            raise ValueError(f"Source SHA-256 mismatch in {manifest}")
    topology = md.load_topology(str(data["md_1u19.pdb"]))
    atoms = [atom for atom in topology.atoms if atom.name == "CA"]
    np.testing.assert_equal(len(atoms), 348)
    source_indices = [atom.index for atom in atoms]
    with md.open(str(data["md_1u19.xtc"])) as trajectory:
        xyz, times, steps, boxes = trajectory.read(n_frames=3)
    order = [2, 0, 2]
    np.testing.assert_array_equal(steps[order], [20000, 0, 20000])
    np.testing.assert_array_equal(times[order], [40, 0, 40])
    expected = {
        "source_atom_indices": source_indices,
        "atom_ids": [str(atom.serial) for atom in atoms],
        "group_ids": [str(atom.residue.resSeq) for atom in atoms],
        "steps": steps[order].astype(str),
        "times_ps": times[order],
        "coordinates_nm": xyz[order][:, source_indices],
        "boxes_nm": boxes[order],
    }
    molsys = msm.convert(directory / "selected.h5msm")
    get_value = msm.pyunitwizard.get_value
    actual = {
        "source_atom_indices": np.loadtxt(
            directory / "source_atom_indices.txt", dtype=int
        ),
        "atom_ids": msm.get(molsys, element="atom", atom_id=True),
        "group_ids": msm.get(molsys, element="atom", group_id=True),
        "steps": msm.get(molsys, structure_id=True),
        "times_ps": get_value(msm.get(molsys, time=True), to_unit="ps"),
        "coordinates_nm": get_value(msm.get(molsys, coordinates=True), to_unit="nm"),
        "boxes_nm": get_value(msm.get(molsys, box=True), to_unit="nm"),
    }
    check_values(actual, expected)
    return actual


def compare(first, second):
    if first.samefile(second):
        raise ValueError("Comparison requires two distinct sample directories")
    first_values = verify(first, require_hashes=True)
    second_values = verify(second, require_hashes=True)
    check_values(first_values, second_values)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="operation", required=True)
    for operation in ("write", "verify"):
        commands.add_parser(operation).add_argument("directory", type=Path)
    paired = commands.add_parser("compare")
    paired.add_argument("first", type=Path)
    paired.add_argument("second", type=Path)
    args = parser.parse_args()
    if args.operation == "write":
        write(args.directory)
    elif args.operation == "verify":
        verify(args.directory)
        print("Verified 348 atoms, three structures, XTC steps, times and box vectors.")
    else:
        compare(args.first, args.second)
        print("Both 1U19 samples match the reference and each other.")
