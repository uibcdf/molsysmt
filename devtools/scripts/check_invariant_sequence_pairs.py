"""Check TIMs sequence correspondence for #736 offline using pinned inputs."""

import argparse
import json
import tarfile
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

import molsysmt as msm
from molsysmt.topology._sequence import global_sequence_aligner, sequence_with_groups

_ARCHIVE = "b7ef8f33bc3a5c20d3fba4188c06c4cfad5f066bdc6cf88386fe019ea696b0d4"
_TEMPLATES = {
    "1TPD": (
        "P04789.h5msm",
        "1840874b24c1c5d7c43f374b35a3a3e50d1b551e3e88a6dedddf1bdf1b1cd8a8",
    ),
    "1TCD": (
        "P52270.h5msm",
        "40af13f83cd32034e99d52219513ae8def863a03fc7e82621c3d9edba79be9dd",
    ),
    "2JK2": (
        "P60174.h5msm",
        "8ebf59b81abbe82c93f88d52401a5ce0edd8729de679ae238a1ef4fd1fa66d6e",
    ),
}
# Input digest -> accession and (provider optima, invariant identities) per chain.
_CASES = {
    "5f33a9bc769eed6f07d4e775431d714137fbc7f5a0d1bfcf1609c79683d66c41": (
        "P52270",
        {"1TPD": (729, 182), "2JK2": (21415919616, 134)},
    ),
    "0d50717983c0d99f7e9e38b8823547301b4c3cdb84e1e680f98c925470021ac6": (
        "E0SA87",
        {"1TPD": (7219445760, 97), "1TCD": (82915522560, 93), "2JK2": (16957440, 109)},
    ),
    "9107913673c964e5ee447394d9aeac35110dfd807eb8a11b6bded6b066423997": (
        "A0A1I7VC25",
        {"1TPD": (233280, 130), "1TCD": (1714176, 124), "2JK2": (13608, 155)},
    ),
}


def _verify(data, digest):
    if sha256(data).hexdigest() != digest:
        raise ValueError(f"Expected SHA-256 {digest}.")


def _heavy(path):
    native = msm.convert(str(path), to_form="molsysmt.MolSys")
    return msm.extract(native, selection='atom_type != "H"')


def _exhaustive(query, reference, selection, report):
    q, q_axis = sequence_with_groups(query, "all", "MolSysMT", caller=__name__)
    r, r_axis = sequence_with_groups(reference, selection, "MolSysMT", caller=__name__)
    options = [set() for _ in q]
    count = 0
    paths = global_sequence_aligner().align(r, q)
    assert len(paths) == 729
    for alignment in paths:
        count += 1
        for i, j in zip(*alignment.indices, strict=True):
            if j >= 0:
                options[j].add(int(i))
    assert count == 729
    assert (
        list(q_axis) == report["query_indices"]
        and list(r_axis) == report["selected_reference_indices"]
    )
    for j, indices in enumerate(options):
        assert report["gap_possible"][j] == (-1 in indices)
        assert report["reference_candidate_count"][j] == len(indices - {-1})
        target = None
        if len(indices) > 1:
            status = "ambiguous"
        elif -1 in indices:
            status = "gap"
        else:
            i = next(iter(indices))
            target = r_axis[i]
            status = "identical" if q[j] == r[i] else "substitution"
        assert (report["pair_status"][j], report["reference_indices"][j]) == (
            status,
            target,
        )


def _check(query, reference, accession, template, n_optima, n_identities):
    labels = list(msm.get(reference, element="chain", chain_id=True))
    for label in ("A", "B"):
        selection = f"chain_index == {labels.index(label)}"
        find = msm.topology.get_invariant_sequence_pairs
        report = find(query, reference, reference_selection=selection)
        assert report["status"] == "evaluated"
        assert len(report["identical_group_pairs"]) == n_identities
        assert (
            report["optimal_alignment_count"] == n_optima
            and report["examined_alignments"] == 0
        )
        reverse = find(reference, query, selection=selection)
        assert reverse["status"] == "evaluated"
        for key in ("identical_group_pairs", "substitution_group_pairs"):
            assert report[key] == [[j, i] for i, j in reverse[key]]
        if accession == "P52270" and template == "1TPD":
            _exhaustive(query, reference, selection, report)
        print(
            json.dumps(
                dict(
                    accession=accession,
                    template=template,
                    chain=label,
                    query_groups=len(report["query_indices"]),
                    reference_groups=len(report["selected_reference_indices"]),
                    optimal_alignments=n_optima,
                    counts=report["counts"],
                    identical_pairs_sha256=sha256(
                        json.dumps(
                            report["identical_group_pairs"], separators=(",", ":")
                        ).encode()
                    ).hexdigest(),
                )
            )
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("monomer", type=Path)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    if not __debug__:
        parser.error("Run without Python optimization to enable the checks.")
    digest = sha256(args.monomer.read_bytes()).hexdigest()
    if digest not in _CASES:
        parser.error("Unrecognized monomer SHA-256.")
    accession, cases = _CASES[digest]
    _verify(args.archive.read_bytes(), _ARCHIVE)
    query = _heavy(args.monomer)
    with TemporaryDirectory() as work, tarfile.open(args.archive) as archive:
        for template, (n_optima, n_identities) in cases.items():
            name, digest = _TEMPLATES[template]
            with archive.extractfile(f"panel/originales/{name}") as stream:
                data = stream.read()
            _verify(data, digest)
            path = Path(work) / name
            path.write_bytes(data)
            _check(query, _heavy(path), accession, template, n_optima, n_identities)


if __name__ == "__main__":
    main()
