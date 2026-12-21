"""Measure blockwise TRR to H5MSM transfer at the same coordinate precision."""

import argparse
import json
from pathlib import Path
from time import perf_counter

import numpy as np


def main():
    import molsysmt as msm
    from molsysmt._private.h5msm_storage.trajectory import TrajectoryWriter
    from molsysmt.native import Structures
    from molsysmt.native.trr_file_handler import TrrFileHandler

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tpr", type=Path)
    parser.add_argument("trr", type=Path)
    parser.add_argument("workdir", type=Path)
    parser.add_argument("--block-size", type=int, default=4)
    args = parser.parse_args()
    if args.block_size < 1:
        parser.error("--block-size must be positive")
    args.workdir.mkdir()
    puw = msm.pyunitwizard
    fields = ("structure_id", "time", "coordinates", "box")
    model = msm.convert(args.tpr, to_form="molsysmt.MolSys")
    with TrrFileHandler(args.trr) as reader:
        count = len(reader)
        assert count > 0 and reader.n_atoms == model.topology.n_atoms
        blocks = [
            list(range(start, min(start + args.block_size, count)))
            for start in range(0, count, args.block_size)
        ]
        report = {
            "n_structures": count,
            "n_atoms": reader.n_atoms,
            "block_size": args.block_size,
            "trr_bytes": args.trr.stat().st_size,
            "h5msm": [],
        }
        for compression in ("lzf", "gzip", None):
            target = args.workdir / f"trajectory-{compression or 'uncompressed'}.h5msm"
            start = perf_counter()
            writer = TrajectoryWriter(
                target,
                n_atoms=reader.n_atoms,
                fields=fields,
                topology=model.topology,
                chemical_states=model.chemical_states,
                compression=compression,
            )
            initialization = perf_counter() - start
            decoding = writing = 0.0
            try:
                for block in blocks:
                    start = perf_counter()
                    data = reader.read(block, include_forces=False)
                    assert np.all(data["precision_bytes"] == 8)
                    assert data["coordinates"] is not None and data["box"] is not None
                    decoding += perf_counter() - start
                    start = perf_counter()
                    writer.append(
                        Structures(
                            structure_id=data["steps"],
                            time=puw.quantity(data["time"], "ps"),
                            coordinates=puw.quantity(data["coordinates"], "nm"),
                            box=puw.quantity(data["box"], "nm"),
                        )
                    )
                    writing += perf_counter() - start
            finally:
                writer.close()
            reopened_topology = msm.convert(target, to_form="molsysmt.Topology")
            for column in ("atom_name", "group_index"):
                np.testing.assert_array_equal(
                    reopened_topology.atoms[column], model.topology.atoms[column]
                )
            np.testing.assert_array_equal(
                reopened_topology.groups.group_name, model.topology.groups.group_name
            )
            reading = 0.0
            for block in blocks:
                expected = reader.read(block, include_forces=False)
                start = perf_counter()
                actual = msm.convert(
                    target,
                    to_form="molsysmt.Structures",
                    structure_indices=block,
                )
                reading += perf_counter() - start
                np.testing.assert_array_equal(actual.structure_id, expected["steps"])
                for field, unit in (
                    ("coordinates", "nm"),
                    ("box", "nm"),
                    ("time", "ps"),
                ):
                    np.testing.assert_array_equal(
                        puw.get_value(getattr(actual, field), to_unit=unit),
                        expected[field],
                    )
            report["h5msm"].append(
                {
                    "compression": compression,
                    "bytes": target.stat().st_size,
                    "initialization_s": initialization,
                    "trr_decoding_s": decoding,
                    "append_s": writing,
                    "public_h5msm_read_s": reading,
                }
            )
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
