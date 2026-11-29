"""Extract MolSysMT's small rotamer table from pinned Top8000 source CSVs."""

import argparse
import csv
import hashlib
import json
import subprocess
from pathlib import Path

SOURCE_PATH = "Top8000/Top8000_rotamer_central_values"
SOURCE_REVISION = "7b0c33dd2885380f44c49ede639d84d5e87abad9"
OUTPUT = (
    Path(__file__).resolve().parents[1] / "databases/side_chain_rotamers/top8000.json"
)


def number(value):
    value = float(value)
    return int(value) if value.is_integer() else value


def read_table(data, residue):
    table = csv.DictReader(data.decode("utf-8").splitlines())
    means = [
        name
        for name in table.fieldnames
        if name.startswith("chi") and name.endswith("_mean")
    ]
    rows = []
    for row in table:
        if row["res_type"] != residue:
            raise ValueError(f"Unexpected amino-acid name in {residue}.csv")
        rows.append(
            [
                row["rotamer"],
                int(row["n"]),
                number(row["frequency%"]),
                [number(row[mean]) for mean in means],
            ]
        )
    return sorted(rows, key=lambda row: (-row[2], row[0]))


def render(clone):
    names = subprocess.check_output(
        [
            "git",
            "-C",
            str(clone),
            "ls-tree",
            "--name-only",
            f"{SOURCE_REVISION}:{SOURCE_PATH}",
        ],
        text=True,
    ).splitlines()
    residues = []
    for name in names:
        if not name.endswith(".csv") or name == "PRO.csv":
            continue
        source = subprocess.check_output(
            ["git", "-C", str(clone), "show", f"{SOURCE_REVISION}:{SOURCE_PATH}/{name}"]
        )
        residue = name.removesuffix(".csv")
        git_blob = hashlib.sha1(f"blob {len(source)}\0".encode() + source).hexdigest()
        rows = read_table(source, residue)
        output_rows = ",\n".join(
            "        " + json.dumps(row, separators=(",", ":")) for row in rows
        )
        residues.append(
            f'    "{residue}": {{\n'
            f'      "source_blob": "{git_blob}",\n'
            f'      "rotamers": [\n{output_rows}\n      ]\n    }}'
        )
    output_residues = ",\n".join(residues)
    return (
        "{\n"
        f'  "source_revision": "{SOURCE_REVISION}",\n'
        f'  "source_path": "{SOURCE_PATH}",\n'
        '  "license": "CC-BY-4.0",\n'
        '  "fields": ["name", "count", "frequency_percent", "chi_means_degrees"],\n'
        f'  "residues": {{\n{output_residues}\n  }}\n'
        "}\n"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference_data_clone", type=Path)
    args = parser.parse_args()
    OUTPUT.write_text(render(args.reference_data_clone), encoding="utf-8")
