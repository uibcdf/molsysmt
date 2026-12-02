"""Execute one predeclared held-out gap from the MolSysMT 0.24.0 recovery panel."""

import argparse
import hashlib
import json
import platform
import resource
from pathlib import Path
from time import perf_counter

import numpy as np

import molsysmt as msm
from molsysmt import pyunitwizard as puw

SOURCE_DIGESTS = {
    "1vii": "f83178c87d20d4cc97058b0d06a2c6f30578d57053c5762b300f6ffa49994ac8",
    "1atp": "d06e53ec8f5bf0083161ffb60d047ceb047c03a8dc6ac69156853561a014da2c",
}
START_BY_LENGTH = {2: 8, 4: 10, 7: 7, 10: 12}
BACKBONE = ("N", "CA", "C", "O")


def backbone(system, groups):
    atoms = system.topology.atoms
    xyz = puw.get_value(system.structures.coordinates, to_unit="nm")[0]
    indices = []
    for group in groups:
        group_atoms = atoms[atoms.group_index == group]
        for name in BACKBONE:
            (index,) = group_atoms.index[group_atoms.atom_name == name]
            indices.append(index)
    return xyz[indices]


def score(candidate, source, gaps, reference, start, length):
    assembled = msm.build.add_missing_residues(
        source, gaps, candidate["residue_coordinates"], return_report=True
    )
    output, report = assembled["molecular_system"], assembled["report"]
    mapping = report["atom_map"]["source_to_output_atom_indices"]
    assert np.all(mapping >= 0) and len(np.unique(mapping)) == len(mapping)
    inverse = report["atom_map"]["output_to_source_atom_indices"]
    np.testing.assert_array_equal(inverse[mapping], np.arange(len(mapping)))
    np.testing.assert_array_equal(
        puw.get_value(source.structures.coordinates, to_unit="nm"),
        puw.get_value(output.structures.coordinates, to_unit="nm")[:, mapping],
    )
    ref_groups = list(reference.topology.chain_groups[0])
    out_groups = list(output.topology.chain_groups[0])
    np.testing.assert_array_equal(
        reference.topology.groups.group_name.iloc[ref_groups],
        output.topology.groups.group_name.iloc[out_groups],
    )
    positions = [start - 2, start - 1, start + length, start + length + 1]
    ref_fit = backbone(reference, [ref_groups[i] for i in positions])
    fit = backbone(output, [out_groups[i] for i in positions])
    # Proper least-squares rotation on the observed flanks only.
    u, _, vt = np.linalg.svd((fit - fit.mean(0)).T @ (ref_fit - ref_fit.mean(0)))
    u[:, -1] *= np.sign(np.linalg.det(u @ vt))
    ref_target = backbone(reference, ref_groups[start : start + length])
    target = backbone(output, out_groups[start : start + length])
    delta = (target - fit.mean(0)) @ (u @ vt) + ref_fit.mean(0) - ref_target
    return float(np.sqrt(np.mean(np.sum(delta * delta, axis=1)))), len(mapping)


def prepare_case(code, length):
    path = Path(msm.__file__).parent / "data" / "bcif_gz" / f"{code}.bcif.gz"
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != SOURCE_DIGESTS[code]:
        raise ValueError(f"Unexpected source digest for {code}.")
    reference = msm.convert(path, structure_indices=[0])
    start = START_BY_LENGTH[length]
    withheld = list(reference.topology.chain_groups[0][start : start + length])
    backbone(reference, withheld)
    source = msm.extract(
        reference, selection=f"group_index not in {[int(i) for i in withheld]}"
    )
    names = reference.topology.groups.group_name.iloc[withheld].tolist()
    gaps = {(0, start): names}
    return reference, source, gaps, start


def run(code, length, engine):
    reference, source, gaps, start = prepare_case(code, length)
    seed = 0 if engine == "ProMod3" else 711
    started = perf_counter()
    generated = msm.build.model_missing_loop(
        source,
        gaps,
        engine=engine,
        max_attempts=4,
        max_seconds=40,
        random_seed=seed,
        clash_distance="0.18 nm",
    )
    elapsed = perf_counter() - started
    report = generated["report"]
    accepted = report["accepted_candidate_indices"]
    rmsd = retained = None
    if accepted:
        chosen = generated["candidates"][accepted[0]]
        rmsd, retained = score(chosen, source, gaps, reference, start, length)
    return dict(
        source=code,
        source_sha256=SOURCE_DIGESTS[code],
        length=length,
        start=start,
        engine=engine,
        sequence=gaps[(0, start)],
        seed=seed,
        max_attempts=4,
        max_seconds=40,
        elapsed_seconds=elapsed,
        stop_reason=report["stop_reason"],
        attempts=[row["status"] for row in report["attempts"]],
        accepted_indices=accepted,
        selected_candidate=accepted[0] if accepted else None,
        selected_backbone_rmsd_nm=rmsd,
        recovered_within_0_2_nm=rmsd is not None and rmsd <= 0.2,
        retained_atoms_checked=retained,
        software=report["software"],
        python=platform.python_version(),
        process_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        largest_child_peak_rss_kib=resource.getrusage(
            resource.RUSAGE_CHILDREN
        ).ru_maxrss,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", choices=SOURCE_DIGESTS, required=True)
    parser.add_argument("--length", type=int, choices=START_BY_LENGTH, required=True)
    parser.add_argument(
        "--engine", choices=("PDBFixer", "ProMod3", "PATCHR"), required=True
    )
    args = parser.parse_args()
    print(json.dumps(run(args.source, args.length, args.engine), indent=2))
