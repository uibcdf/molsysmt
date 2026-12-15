"""Export a complete paired loop replay to stdout without loading the engines.

Run python devtools/scripts/paired_loop_table.py RESULTS > endpoints.csv.
Use the full JSON summary to inspect a run with missing candidates.
"""

import argparse
import csv
import json
import sys
from pathlib import Path


def _rows(folder, case):
    if not case["proposals"]:
        raise ValueError(
            f"No candidate for {case['input_file']}. Inspect summary.json."
        )
    root = folder / Path(case["input_file"]).stem
    for proposal in case["proposals"]:
        index = proposal["candidate_index"]
        detail = json.loads((root / f"candidate-{index}.json").read_text())
        endpoints = detail["endpoints"]
        if (
            detail["candidate_index"] != index
            or detail["refinement_of_candidate_index"]
            != proposal["refinement_of_candidate_index"]
            or detail["model_identity"] != proposal["model_identity"]
            or set(endpoints) != {"initial", "L-BFGS", "FIRE"}
        ):
            raise ValueError(f"Unpaired candidate {index} in {root}")
        for method, point in endpoints.items():
            geom = point["geometry"]
            row = {k: case[k] for k in ("source", "length", "engine", "seed")}
            row.update(
                candidate=index,
                parent=detail["refinement_of_candidate_index"],
                method=method,
                fixed=len(detail["source_to_prepared_atom_indices"]),
                mobile=len(detail["mobile_atom_indices"]),
                geometry=geom["passes_geometry_screen"],
                clashes=geom["n_clashes"],
                non_l=sum(
                    s not in ("l_like", "achiral_glycine") for s in geom["ca_status"]
                ),
                rmsd_nm=geom["held_out_backbone_rmsd_nm"],
                energy_kj_mol=point["energy_kj_mol"],
                force_rms_kj_mol_nm=point["mobile_rms_kj_mol_nm"],
                converged=point["within_force_tolerance"],
                recovered=point["recovered"],
                steps=point["optimizer"].get("iterations"),
                stop=point["optimizer"].get("stop_reason"),
                hbonds=len(point["mobile_hbonds"]),
            )
            for name in ("vdw", "protor"):
                graph = point["sterics"]["graph3"][name]
                model = point["sterics"]["model"][name]
                ordinary = {
                    tuple(hit["atom_indices"])
                    for hit in model["hits"]
                    if not hit["modified"]
                }
                if ordinary != {tuple(hit["atom_indices"]) for hit in graph["hits"]}:
                    raise ValueError(f"Different ordinary pairs for {name} in {root}")
                row[name + "_ordinary"] = graph["n_hits"]
                row[name + "_modified"] = model["n_modified"]
                row[name + "_ordinary_hbond"] = graph["n_hbond"]
            row.update(
                input_sha256=case["input_sha256"],
                initial_sha256=endpoints["initial"]["coordinates_nm_sha256"],
                output_sha256=point["coordinates_nm_sha256"],
            )
            yield row


def export_table(folder, output):
    """Check the full panel before emitting any rows."""
    report = json.loads((folder / "summary.json").read_text())
    if report["schema"] != "molsysmt.paired_loop_minimization@1" or not report["cases"]:
        raise ValueError("Expected a nonempty paired loop replay")
    rows = [row for case in report["cases"] for row in _rows(folder, case)]
    writer = csv.DictWriter(output, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path)
    export_table(parser.parse_args().results, sys.stdout)
