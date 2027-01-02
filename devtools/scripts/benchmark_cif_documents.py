"""Compare CIF and BinaryCIF transport in independent, sequential processes.

Run from the checkout as a module. Each input must be one molecular block.
Table comparisons include every category and cell. Structures comparisons
time the public convert call on both paths, selecting block zero explicitly
for the native reader. They use ordered positions, structure IDs, box, occupancy,
B, alternate sites and assembly operations. The inventory
stage adds the five stable tables and ordered chemical states with optional
bond inference disabled. It compares decoded data, not unrelated extensions
or the chemical correctness of the deposited parameters.
Timings include file I/O with an uncontrolled OS cache. Hashing is outside
the timed intervals.
With --compare-projections, run a third worker using the same native file
decoder and Python atom-site projection. Require both Rust functions in
the installed extension before comparing the two projection engines.
"""

import argparse
import hashlib
import json
import platform
import subprocess
import sys
from importlib.metadata import version
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter_ns

import numpy as np

import molsysmt as msm
from devtools.scripts.benchmark_native_copy import _rss
from molsysmt import _rust
from molsysmt.native.bcif_file_handler import BinaryCifFileHandler
from molsysmt.native.cif_file_handler import CifFileHandler

_SITE_FUNCTIONS = ("_cif_model_axis", "_cif_site_observations")


def _digest(result, stage):
    digest = hashlib.sha256()

    def record(value):
        digest.update(json.dumps(value, ensure_ascii=False, allow_nan=False).encode())
        digest.update(b"\n")

    def numeric(field, value, unit=None):
        if value is None:
            record([field, None])
            return
        if unit:
            value = msm.pyunitwizard.get_value(value, to_unit=unit)
        array = np.ascontiguousarray(value, dtype="<f8")
        record([field, unit, array.shape])
        digest.update(array.tobytes())

    def table(label, data):
        record([label, list(data.columns), data.dtypes.astype(str).tolist(), len(data)])
        for column in data.columns:
            values = data[column]
            if values.dtype.kind == "f":
                numeric(column, values.to_numpy(dtype=float, na_value=np.nan))
            else:
                # Preserve nulls, strings and integers as distinct values.
                digest.update(
                    values.to_json(orient="values", force_ascii=False).encode()
                )
                digest.update(b"\n")

    if stage == "inventory":
        for name in ("atoms", "groups", "molecules", "chains", "entities"):
            table(name, getattr(result.topology, name))
        domain = result.chemical_states
        record([domain.n_chemical_states, domain.reference_chemical_state_index])
        numeric(
            "structure_chemical_state_indices",
            result._get_structure_chemical_state_indices(),
        )
        for state in domain._states:
            record(
                [
                    state.state_id,
                    state._connectivity_completeness,
                    state._component_completeness,
                    state._component_evidence,
                ]
            )
            table("state_atoms", state.atom_attributes)
            table("bonds", state.bonds)
            table("components", state.components)
            table("component_indices", state.component_indices.to_frame(name="index"))
        result = result.structures

    if stage == "tables":
        (block,) = result
        record(block.getName())
        for name in block.getObjNameList():
            table = block.getObj(name)
            record([name, table.getAttributeList(), len(table.data)])
            for row in table.data:
                record(row)
    else:
        record(None if result.structure_id is None else result.structure_id.tolist())
        for field, unit in (
            ("coordinates", "nm"),
            ("box", "nm"),
            ("b_factor", "nm**2"),
            ("occupancy", None),
        ):
            numeric(field, getattr(result, field), unit)
        alternates = result.alternate_location
        record(["alternate_location", None if alternates is None else len(alternates)])
        if alternates is not None:
            for sites in alternates:
                record(sorted(int(i) for i in sites))
                for index in sorted(sites):
                    site = sites[index]
                    record([site["location_id"].tolist(), site["atom_id"].tolist()])
                    numeric("occupancy", site["occupancy"])
                    numeric("coordinates", site["coordinates"], "nm")
                    numeric("b_factor", site["b_factor"], "nm**2")
        assembly = result.bioassembly
        record(["bioassembly", None if assembly is None else len(assembly)])
        if assembly is not None:
            for label, operations in assembly.items():
                record([label, operations["chain_indices"]])
                numeric("rotations", operations["rotations"])
                for vector in operations["translations"]:
                    numeric("translation", vector, "nm")
    return digest.hexdigest()


def _handler(path):
    return (
        BinaryCifFileHandler
        if path.name.lower().endswith((".bcif", ".bcif.gz"))
        else CifFileHandler
    )(path)


def verify_round_trip(path):
    """Read native output with both providers and compare it with the input."""
    path = Path(path)
    source = _handler(path)
    tables = _digest(source.read_containers(), "tables")
    structures = _digest(msm.convert(path, to_form="molsysmt.Structures"), "structures")
    with TemporaryDirectory(prefix="cif-check-") as directory:
        output = Path(directory) / path.name
        handler = _handler(output)
        handler.write_document(source.read_document())
        for read in (handler.read_containers, handler.read_native_containers):
            if _digest(read(), "tables") != tables:
                raise ValueError(f"{path.name} tables changed with {read.__name__}.")
        for block in (None, 0):
            result = msm.convert(
                output, to_form="molsysmt.Structures", cif_block_index=block
            )
            if _digest(result, "structures") != structures:
                raise ValueError(f"{path.name} structures changed with block {block}.")
    return {"source": path.name, "tables": tables, "structures": structures}


def _measure(path, stage, reader, repeats):
    handler = _handler(path)
    if stage == "tables":
        run = (
            handler.read_containers
            if reader == "reference"
            else handler.read_native_containers
        )
    else:

        def run():
            block = None if reader == "reference" else 0
            if stage == "inventory":
                return msm.convert(
                    path,
                    to_form="molsysmt.MolSys",
                    cif_block_index=block,
                    get_missing_bonds=False,
                )
            return msm.convert(
                path, to_form="molsysmt.Structures", cif_block_index=block
            )

    initial = _rss()
    samples = []
    for iteration in range(repeats + 1):
        start = perf_counter_ns()
        result = run()
        samples.append((perf_counter_ns() - start) / 1e6)
        if iteration < repeats:
            del result
    peak = _rss("VmHWM")
    return dict(
        first_ms=samples[0],
        warm_ms=samples[1:],
        median_ms=median(samples[1:]),
        rss_before_bytes=initial,
        peak_before_digest_bytes=peak,
        digest=_digest(result, stage),
        source_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        extension_sha256=hashlib.sha256(Path(_rust.__file__).read_bytes()).hexdigest(),
        profile=_rust._build_profile,
    )


def _prepare_projection_worker(reader):
    """Disable only the two site functions in the disposable Python worker."""
    if not all(callable(getattr(_rust, name, None)) for name in _SITE_FUNCTIONS):
        raise ValueError("The installed extension lacks the Rust atom-site projection.")
    if reader == "native_python":
        for name in _SITE_FUNCTIONS:
            delattr(_rust, name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument(
        "--stage", choices=("tables", "structures", "inventory"), required=True
    )
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument(
        "--compare-projections",
        action="store_true",
        help="Compare Rust and Python site projection on the same native transport.",
    )
    parser.add_argument(
        "--worker",
        choices=("reference", "native", "native_python"),
        help=argparse.SUPPRESS,
    )
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("at least one repeat is required")
    if args.compare_projections and args.stage == "tables":
        parser.error("Atom-site projections require the structures or inventory stage.")
    if args.worker == "native_python" and not args.compare_projections:
        parser.error("The Python projection worker requires --compare-projections.")
    path = args.source.resolve(strict=True)
    if args.worker:
        if args.compare_projections and args.worker != "reference":
            _prepare_projection_worker(args.worker)
        print(json.dumps(_measure(path, args.stage, args.worker, args.repeats)))
        return
    report = dict(
        source=path.name,
        stage=args.stage,
        python=platform.python_version(),
        mmcif=version("mmcif"),
    )
    readers = ["reference", "native"]
    if args.compare_projections:
        _prepare_projection_worker("native")
        readers.append("native_python")
    for reader in readers:
        command = [
            sys.executable,
            "-B",
            "-m",
            "devtools.scripts.benchmark_cif_documents",
            str(path),
            "--stage",
            args.stage,
            "--worker",
            reader,
            "--repeats",
            str(args.repeats),
        ]
        if args.compare_projections:
            command.append("--compare-projections")
        report[reader] = json.loads(subprocess.check_output(command, text=True))
        for key in ("digest", "source_sha256", "extension_sha256", "profile"):
            if report["reference"][key] != report[reader][key]:
                raise ValueError(f"{path.name} {args.stage} {reader} differs in {key}.")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
