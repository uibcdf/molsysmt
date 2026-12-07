"""Write the 0.24 H5MSM exchange controls and replay them in an independent reader."""

import argparse
import hashlib
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import h5py
import numpy as np

import molsysmt as msm


def write(directory):
    import pandas as pd

    from molsysmt.native import MolSys, Structures

    system = MolSys(n_atoms=3, n_groups=2, n_chains=1)
    system.topology.atoms["atom_id"] = ["010", "011", "012"]
    system.topology.atoms["group_index"] = pd.array([0, 1, 1], dtype="Int64")
    system.topology.atoms["chain_index"] = pd.array([0, 0, 0], dtype="Int64")
    system.chemical_states.add_bonds([[0, 1]])
    system.chemical_states.append_state()
    system.chemical_states.add_bonds([[1, 2]], chemical_state=1)
    xyz = np.arange(18).reshape(2, 3, 3) / 10
    system.structures = Structures(coordinates=msm.pyunitwizard.quantity(xyz, "nm"))
    msm.set(system, structure_chemical_state_index=[1, 0])
    system.interactions = {
        "pair": msm.Interactions.from_records(
            [
                {
                    "structure_index": 0,
                    "interaction_type": "control",
                    "participants": [
                        {"role": "first", "atom_indices": [2]},
                        {"role": "second", "atom_indices": [0]},
                    ],
                }
            ],
            n_atoms=3,
            n_structures=2,
            evaluated_structure_indices=[0, 1],
            method="exchange_control",
        )
    }

    if directory.exists():
        raise FileExistsError(directory)
    with TemporaryDirectory(dir=directory.parent) as temporary:
        staged = Path(temporary) / "files"
        staged.mkdir()
        msm.convert(system, to_form=staged / "default.h5msm")
        msm.convert(system, to_form=staged / "standard-05.h5msm", format_version="0.5")
        system.topology.set_chain_groups([[1, 0]])
        msm.convert(
            system, to_form=staged / "ordered-groups-05.h5msm", format_version="0.5"
        )
        staged.rename(directory)


def read(directory, *, published):
    from molsysmt._private.smonitor import FormatError

    if published and msm.__version__ != "0.23.0":
        raise ValueError(f"Expected installed 0.23.0, imported {msm.__version__}")
    results = {}
    for name, root, layer in (
        ("default.h5msm", "1.0", 1),
        ("standard-05.h5msm", "0.5", 1),
        ("ordered-groups-05.h5msm", "0.5", 2),
    ):
        path = directory / name
        with h5py.File(path) as file:
            assert file.attrs["version"] == root
            assert file["topology"].attrs["schema_version"] == layer
            assert file["interactions"].attrs["schema_version"] == 1
            assert file["interactions/0"].attrs["schema_version"] == 2
        record = {
            "root": root,
            "topology_layer": layer,
            "interaction_result_schema": 2,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        }
        if published and (root == "1.0" or layer == 2):
            error, reason = (
                (FormatError, "Unsupported H5MSM version '1.0'")
                if root == "1.0"
                else (ValueError, "Unsupported H5MSM 0.5 topology layer schema")
            )
            try:
                msm.convert(path)
            except error as exc:
                if reason not in str(exc):
                    raise
            else:
                raise AssertionError(f"Expected the published reader to refuse {name}")
            record.update(outcome="rejected", error=error.__name__, reason=reason)
        else:
            system = msm.convert(path)
            assert msm.get(system, element="atom", atom_id=True) == [
                "010",
                "011",
                "012",
            ]
            np.testing.assert_array_equal(
                msm.get(system, structure_chemical_state_index=True), [1, 0]
            )
            for state, expected in enumerate(([[0, 1]], [[1, 2]])):
                bonds = system.chemical_states.get_bonds(chemical_state=state)
                np.testing.assert_array_equal(
                    bonds[["atom1_index", "atom2_index"]].values, expected
                )
            xyz = msm.pyunitwizard.get_value(
                msm.get(system, coordinates=True), to_unit="nm"
            )
            np.testing.assert_allclose(
                xyz, np.arange(18).reshape(2, 3, 3) / 10, atol=1e-6, rtol=0
            )
            analysis = system.interactions["pair"]
            np.testing.assert_array_equal(analysis.participant_atoms, [2, 0])
            np.testing.assert_array_equal(analysis.evaluated_structure_indices, [0, 1])
            assert analysis.query(structure_indices=[0]).n_interactions == 1
            assert analysis.query(structure_indices=[1]).n_interactions == 0
            if layer == 2:
                assert system.topology.chain_groups == ((1, 0),)
            record["outcome"] = "all checked fields matched"
        results[name] = record
    return {
        "version": msm.__version__,
        "python": sys.version.split()[0],
        "module": msm.__file__,
        "files": results,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("write", "read", "read-023"))
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    if args.operation == "write":
        write(args.directory)
    else:
        print(
            json.dumps(
                read(args.directory, published=args.operation == "read-023"), indent=2
            )
        )
