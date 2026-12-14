"""Inventory native two-step paths and compare selected routes on a common source.

The inventory identifies graph paths only. The optional pilot runs specific
conversions through the public API and checks the results against the source.
"""

import argparse
import json
import sys
from pathlib import Path
from statistics import median
from time import perf_counter_ns

HUBS = (
    "molsysmt.MolSys",
    "molsysmt.Topology",
    "molsysmt.ChemicalStates",
    "molsysmt.Structures",
)


def possible_hubs(graph):
    """Return only non-native, non-identity edges, including those without a path."""
    return {
        (source, target): [
            hub for hub in HUBS if (source, hub) in graph and (hub, target) in graph
        ]
        for source, target in sorted(graph)
        if source != target
        and not source.startswith("molsysmt.")
        and not target.startswith("molsysmt.")
    }


def inventory(graph):
    paths = possible_hubs(graph)
    return dict(
        declared=len(graph),
        external=len(paths),
        with_native_path=sum(bool(v) for v in paths.values()),
        by_hub={hub: sum(hub in v for v in paths.values()) for hub in HUBS},
        routes=[
            dict(source=s, target=t, possible_hubs=h) for (s, t), h in paths.items()
        ],
    )


def _measure(function, repetitions):
    import tracemalloc

    function()
    times = []
    for _ in range(repetitions):
        start = perf_counter_ns()
        result = function()
        times.append((perf_counter_ns() - start) / 1e6)
        del result
    tracemalloc.start()
    try:
        result = function()
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    return result, dict(median_ms=round(median(times), 3), python_peak_bytes=peak)


def _pose_facts(item, source, indices):
    import numpy as np
    from openmm import unit

    positions = np.array(item.positions.value_in_unit(unit.nanometer))
    labels = [(atom.name, atom.residue.name) for atom in item.topology.atoms()]
    expected = [
        (source.topology.atom(i).name, source.topology.atom(i).residue.name)
        for i in indices
    ]
    selected = {index: i for i, index in enumerate(indices)}
    expected_bonds = {
        tuple(sorted((selected[a.index], selected[b.index])))
        for a, b in source.topology.bonds
        if a.index in selected and b.index in selected
    }
    actual_bonds = {tuple(sorted((a.index, b.index))) for a, b in item.topology.bonds()}
    reference = source.xyz[0, indices]
    box = item.topology.getPeriodicBoxVectors()
    basis = source.unitcell_vectors
    cell_matches = (box is None and basis is None) or (
        box is not None
        and basis is not None
        and np.allclose(box.value_in_unit(unit.nanometer), basis[0], rtol=0, atol=1e-6)
    )
    atoms = list(item.topology.atoms())
    atom_ids = [str(a.id) for a in atoms]
    source_ids = [str(source.topology.atom(i).serial) for i in indices]
    return dict(
        atom_ids_match=atom_ids == source_ids
        if all(source.topology.atom(i).serial is not None for i in indices)
        else None,
        chain_ids_match=[a.residue.chain.id for a in atoms]
        == [source.topology.atom(i).residue.chain.chain_id for i in indices],
        labels_match=labels == expected,
        bonds_match=expected_bonds == actual_bonds,
        box_matches=bool(cell_matches),
        coordinates_exact=np.array_equal(reference, positions),
        max_coordinate_error_nm=float(np.max(np.abs(reference - positions)))
        if reference.shape == positions.shape
        else None,
    )


def _verify_xtc_samples(item, serials, xyz, times, boxes):
    """Check atom correspondence and the requested structure order independently."""
    import numpy as np

    actual = [str(a.serial) for a in item.topology.atoms]
    if actual != serials:
        raise ValueError("PDB atom serials changed or were reordered.")
    np.testing.assert_array_equal(item.xyz, xyz)
    np.testing.assert_array_equal(item.time, times)
    np.testing.assert_allclose(item.unitcell_vectors, boxes, atol=1e-6, rtol=0)


def pdb_xtc_pilot(repetitions):
    """Measure selected rhodopsin samples against the original PDB and XTC axes."""
    import platform

    import mdtraj as md
    import numpy as np

    import molsysmt as msm

    files = msm.systems["rhodopsin"]
    pdb, xtc = (str(files[key]) for key in ("md_1u19.pdb", "md_1u19.xtc"))
    top = md.load_topology(pdb)
    indices = np.arange(0, top.n_atoms, 2)
    order = [2, 0, 2]
    options = dict(selection=indices[::-1].tolist(), structure_indices=order)
    serials = [str(top.atom(int(i)).serial) for i in indices]
    with md.open(xtc) as reader:
        xyz, times, _, boxes = reader.read(n_frames=max(order) + 1)
    target = "mdtraj.Trajectory"

    def public():
        return msm.convert([pdb, xtc], to_form=target, **options)

    def staged():
        return msm.convert(msm.convert([pdb, xtc], **options), to_form=target)

    def mdtraj_load_all():
        return md.load_xtc(xtc, top=pdb, atom_indices=indices)[order]

    routes = {}
    for route in (public, staged, mdtraj_load_all):
        result, cost = _measure(route, repetitions)
        _verify_xtc_samples(
            result, serials, xyz[order][:, indices], times[order], boxes[order]
        )
        routes[route.__name__] = cost
    return dict(
        python=platform.python_version(),
        mdtraj=md.__version__,
        repetitions=repetitions,
        n_atoms=top.n_atoms,
        n_retained=len(indices),
        structure_indices=order,
        routes=routes,
    )


def pilot(repetitions):
    import platform

    import mdtraj
    import openmm

    import molsysmt as msm

    source = msm.convert(
        msm.systems["pentalanine"]["traj_pentalanine.h5msm"],
        to_form="mdtraj.Trajectory",
        structure_indices=[0],
    )
    # Deliberately distinguish atom identifiers from positions. A missing or
    # repeated serial cannot witness whether a route regenerated identifiers.
    for atom in source.topology.atoms:
        atom.serial = 901 + 3 * atom.index
    for chain in source.topology.chains:
        chain.chain_id = chr(ord("K") + chain.index)
    expected = source.xyz.copy()
    selection = list(reversed(range(source.n_atoms)))
    targets = {
        "openmm.Modeller": None,
        "pdbfixer.PDBFixer": None,
        "string:amino_acids_1": "AAAAA",
        "string:amino_acids_3": "AceAlaAlaAlaAlaAlaNme",
        "biopython.Seq": "AAAAA",
        "biopython.SeqRecord": "AAAAA",
    }
    rows = []
    for target, sequence in targets.items():
        hubs = [None, "molsysmt.MolSys"]
        if sequence is not None:
            hubs.append("molsysmt.Topology")
        for hub in hubs:

            def run(hub=hub, target=target):
                if hub is None:
                    return msm.convert(source, to_form=target, selection=selection)
                return msm.convert(
                    msm.convert(source, to_form=hub, selection=selection),
                    to_form=target,
                )

            try:
                result, metrics = _measure(run, repetitions)
                facts = (
                    _pose_facts(result, source, sorted(selection))
                    if sequence is None
                    else dict(
                        sequence_matches=str(getattr(result, "seq", result)) == sequence
                    )
                )
                rows.append(dict(target=target, via=hub, **metrics, **facts))
            except Exception as error:
                rows.append(
                    dict(
                        target=target,
                        via=hub,
                        error=type(error).__name__,
                        detail=str(error)[:300],
                    )
                )
            if (
                not (source.xyz == expected).all()
                or any(
                    atom.serial != 901 + 3 * atom.index
                    for atom in source.topology.atoms
                )
                or any(
                    chain.chain_id != chr(ord("K") + chain.index)
                    for chain in source.topology.chains
                )
            ):
                raise RuntimeError(
                    "Conversion modified the trajectory used for subsequent routes."
                )
    return dict(
        source="mdtraj.Trajectory",
        fixture="traj_pentalanine.h5msm",
        structure_index=0,
        selection="all atoms reversed",
        identifiers="synthetic atom serials 901 + 3*i and chain labels from K",
        atoms=source.n_atoms,
        repetitions=repetitions,
        python=platform.python_version(),
        mdtraj=mdtraj.__version__,
        openmm=openmm.__version__,
        rows=rows,
    )


def trajectory_metadata_pilot(repetitions):
    """Compare path and borrowed-reader queries and count actual provider rows."""
    from unittest.mock import MagicMock

    import mdtraj as md
    import numpy as np

    import molsysmt as msm
    from molsysmt import pyunitwizard as puw
    from molsysmt._private.backend_output import silence_backend_stdout

    paths = {
        "xtc": msm.systems["rhodopsin"]["md_1u19.xtc"],
        "dcd": Path(msm.__file__).parent
        / "data/dcd/traj_chicken_villin_HP35_solvated.dcd",
    }
    result = {}
    rows = [2, 0, 2]
    for fmt, path in paths.items():
        fields = {"box": True}
        if fmt == "xtc":
            fields.update(time=True, structure_id=True)

        def query(item, fields=fields):
            return msm.get(
                item, structure_indices=rows, output_type="dictionary", **fields
            )

        with silence_backend_stdout(), md.open(str(path)) as handle:
            original = handle.read(n_frames=3)
            handle.seek(1)
            entry = result[fmt] = dict(
                source_structures=len(handle), source_atoms=original[0].shape[1]
            )
            for label, item in (("reader", handle), ("path", str(path))):
                actual, entry[label] = _measure(
                    lambda item=item: query(item), repetitions
                )
                if handle.tell() != 1:
                    raise ValueError("The metadata query moved the reader.")
                box = puw.get_value(actual["box"], to_unit="nm")
                if fmt == "xtc":
                    np.testing.assert_allclose(box, original[3][rows], atol=1e-6)
                    np.testing.assert_allclose(
                        puw.get_value(actual["time"], to_unit="ps"), original[1][rows]
                    )
                    np.testing.assert_array_equal(
                        actual["structure_id"], original[2][rows].astype(str)
                    )
                else:
                    values = md.utils.box_vectors_to_lengths_and_angles(
                        *box.transpose(1, 0, 2)
                    )
                    lengths = np.column_stack(values[:3])
                    angles = np.column_stack(values[3:])
                    np.testing.assert_allclose(
                        lengths * 10, original[1][rows], atol=2e-5
                    )
                    np.testing.assert_allclose(angles, original[2][rows], atol=3e-5)

            # Use the original Cython reader for timing. In a separate call,
            # count what read() delivers across the provider boundary.
            reads = []

            def observed(*args, reads=reads, **kwargs):
                start = handle.tell()
                block = handle.read(*args, **kwargs)
                reads.append((start, len(block[0]), block[0].nbytes))
                return block

            proxy = MagicMock(spec=type(handle), wraps=handle)
            proxy.__len__.return_value = len(handle)
            proxy.read.side_effect = observed
            query(proxy)
            if not reads or handle.tell() != 1:
                raise ValueError("Expected a fresh read with cursor restoration.")
            entry["reader"].update(
                source_intervals=[[start, count] for start, count, _ in reads],
                structures_returned=sum(count for _, count, _ in reads),
                coordinate_bytes_returned=sum(size for _, _, size in reads),
            )
    return result


def main():
    if __package__ in (None, ""):
        sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from devtools.scripts.audit_conversion_execution import declared_edges

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--routes",
        action="store_true",
        help="Include every external edge in the inventory.",
    )
    parser.add_argument(
        "--pilot",
        action="store_true",
        help="Measure selected public routes on pentalanine.",
    )
    parser.add_argument(
        "--pdb-xtc",
        action="store_true",
        help="Check and time PDB plus XTC conversion on rhodopsin.",
    )
    parser.add_argument(
        "--trajectory-metadata",
        action="store_true",
        help="Check XTC and DCD metadata and measure selected provider reads.",
    )
    parser.add_argument("--repetitions", type=int, default=3)
    args = parser.parse_args()
    if args.repetitions < 1:
        parser.error("Specify a positive number of repetitions.")
    result = inventory(declared_edges())
    if not args.routes:
        result.pop("routes")
    if args.pilot:
        result["pilot"] = pilot(args.repetitions)
    if args.pdb_xtc:
        result["pdb_xtc"] = pdb_xtc_pilot(args.repetitions)
    if args.trajectory_metadata:
        result["trajectory_metadata"] = trajectory_metadata_pilot(args.repetitions)
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
