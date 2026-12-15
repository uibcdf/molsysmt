"""Compare selected labels and coordinates with the deposited source rows."""

from pathlib import Path

import numpy as np

import molsysmt as msm


def _check(path, labels, coordinates):
    native = msm.convert(path, to_form="molsysmt.MolSys")
    for item in (path, native):
        for rows in ([7, 0, 7], []):
            result = msm.get(
                item,
                element="atom",
                selection=rows,
                structure_indices=[0, 0],
                atom_id=True,
                atom_name=True,
                group_id=True,
                chain_id=True,
                coordinates=True,
                output_type="dictionary",
            )
            xyz = msm.pyunitwizard.get_value(result.pop("coordinates"), to_unit="nm")
            assert result == {
                key: [values[i] for i in rows] for key, values in labels.items()
            }
            np.testing.assert_allclose(
                xyz,
                np.repeat(coordinates[None, rows], 2, axis=0) / 10,
                rtol=1e-6,
                atol=1e-7,
            )


def test_pdb_queries_follow_deposited_rows():
    path = msm.systems["T4 lysozyme L99A"]["181l.pdb"]
    records = [
        row for row in Path(path).read_text().splitlines() if row.startswith("ATOM  ")
    ][:8]
    labels = {
        "atom_id": [r[6:11].strip() for r in records],
        "atom_name": [r[12:16].strip() for r in records],
        "chain_id": [r[21].strip() for r in records],
        "group_id": [r[22:26].strip() for r in records],
    }
    xyz = np.asarray(
        [[r[i : i + 8] for i in (30, 38, 46)] for r in records], dtype=float
    )
    _check(path, labels, xyz)


def test_cif_queries_follow_deposited_rows(hp35_cif_file):
    from mmcif.io import IoAdapter

    (entry,) = IoAdapter().readFile(hp35_cif_file)
    sites = entry.getObj("atom_site")

    def column(key):
        return [sites.getValue(key, i) for i in range(8)]

    labels = {
        "atom_id": column("id"),
        "atom_name": column("auth_atom_id"),
        "group_id": column("auth_seq_id"),
        "chain_id": column("auth_asym_id"),
    }
    xyz = np.asarray([column("Cartn_" + axis) for axis in "xyz"], dtype=float).T
    _check(hp35_cif_file, labels, xyz)
