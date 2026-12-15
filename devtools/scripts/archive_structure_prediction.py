"""Archive previously supplied single-protein Boltz-2 output without running it."""

import argparse
from pathlib import Path

from molsysmt.build._prediction_archive import archive_outputs
from molsysmt.build._prediction_candidate import read_object


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "sequence", type=Path, help="Local file of letters or a single FASTA record."
    )
    parser.add_argument(
        "predictions", type=Path, help="Directory of rank-suffixed prediction files."
    )
    parser.add_argument("destination", type=Path, help="New archive directory.")
    parser.add_argument("--record-id", required=True)
    parser.add_argument("--n-candidates", type=int, required=True)
    parser.add_argument(
        "--provenance", type=Path, help="Optional local JSON of declared run details."
    )
    args = parser.parse_args()
    path = archive_outputs(
        args.predictions,
        args.destination,
        sequence_bytes=args.sequence.read_bytes(),
        record_id=args.record_id,
        n_candidates=args.n_candidates,
        provenance=read_object(args.provenance.read_bytes())
        if args.provenance
        else None,
    )
    print(path)


if __name__ == "__main__":
    main()
