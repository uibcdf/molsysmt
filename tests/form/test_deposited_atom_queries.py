"""Compare selected labels and coordinates with the deposited source rows."""

from pathlib import Path

import numpy as np
import pytest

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


@pytest.mark.parametrize(
    "fixture", ["hp35_cif_file", "hp35_bcif_file", "hp35_bcif_gz_file"]
)
def test_cif_queries_follow_deposited_rows(fixture, request):
    from mmcif.io import IoAdapter
    from mmcif.io.BinaryCifReader import BinaryCifReader

    path = request.getfixturevalue(fixture)
    (entry,) = (
        BinaryCifReader().deserialize(str(path))
        if ".bcif" in Path(path).suffixes
        else IoAdapter().readFile(path)
    )
    sites = entry.getObj("atom_site")

    def column(key):
        return [str(sites.getValue(key, i)) for i in range(8)]

    labels = {
        "atom_id": column("id"),
        "atom_name": column("auth_atom_id"),
        "group_id": column("auth_seq_id"),
        "chain_id": column("label_asym_id"),
    }
    xyz = np.asarray([column("Cartn_" + axis) for axis in "xyz"], dtype=float).T
    _check(path, labels, xyz)


def test_model_local_alternates_and_occupancy_follow_format_policy(
    tmp_path, monkeypatch
):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    from tests.conversion_truth.test_pdb_fidelity import _pdb_atom_line
    from tests.form.mmcif_PdbxContainers_DataContainer.test_primary_occupancy import (
        _as_file,
        _container,
    )

    occupancies = [[0.3, 0.7, 0.8], [0.9, 0.1, 0.6]]
    src = _container(occupancies, alternatives=True)
    pdb = tmp_path / "two.pdb"
    lines = []
    for model, occ in enumerate(occupancies, start=1):
        lines.append(f"MODEL     {model:4d}\n")
        for j, (name, alt) in enumerate((("C1", "A"), ("C1", "B"), ("O1", " "))):
            row = _pdb_atom_line(
                j + 1, name, "LIG", "A", 1, (10 * model + j, 0, 0), name[0]
            )
            lines.append(
                "HETATM"
                + row[6:16]
                + alt
                + row[17:54]
                + f"{occ[j]:6.2f}{20 + j:6.2f}"
                + row[66:]
            )
        lines.append("ENDMDL\n")
    pdb.write_text("".join(lines) + "END\n")
    cif = _as_file(src, tmp_path, "cif")
    order = [1, 0, 1]
    for path, primary, first_id, policy in (
        (pdb, 0, "1", "first_deposited"),
        (cif, 1, "2", "highest_known_occupancy_then_A_then_source_order"),
    ):
        original = path.read_bytes()
        native, view = msm.convert(path, to_form="molsysmt.MolSys", return_recorda=True)
        reopened = recorda.inspect_operation(view.journal_path, view.operation_id)
        legs = reopened.operations[0]["outputs"]["conversion_path"]
        (facts,) = [leg["alternate_sites"] for leg in legs if "alternate_sites" in leg]
        assert facts["primary_policy"] == policy
        assert facts["nonfirst_primary_count"] == primary
        assert (facts["site_count"], facts["variant_count"]) == (2, 4)
        for item in (path, native):
            for rows in ([1, 0, 1], []):
                result = msm.get(
                    item,
                    element="atom",
                    selection=rows,
                    structure_indices=order,
                    atom_id=True,
                    atom_name=True,
                    coordinates=True,
                    b_factor=True,
                    occupancy=True,
                    alternate_location=True,
                    output_type="dictionary",
                )
                assert result["atom_id"] == [[first_id, "3"][i] for i in rows]
                assert result["atom_name"] == [["C1", "O1"][i] for i in rows]
                xyz = msm.pyunitwizard.get_value(
                    result["coordinates"], to_unit="angstrom"
                )
                bf = msm.pyunitwizard.get_value(
                    result["b_factor"], to_unit="angstrom**2"
                )
                assert xyz.shape == (3, len(rows), 3)
                np.testing.assert_allclose(
                    xyz[:, :, 0],
                    np.array([[10 + primary, 12], [20, 22]])[order][:, rows],
                )
                np.testing.assert_allclose(
                    bf, np.array([[20 + primary, 22], [20, 22]])[order][:, rows]
                )
                np.testing.assert_allclose(
                    result["occupancy"],
                    np.array([[occupancies[0][primary], 0.8], [0.9, 0.6]])[order][
                        :, rows
                    ],
                )
                for model, sites in zip(
                    order, result["alternate_location"], strict=True
                ):
                    assert list(sites) == ([0] if rows else [])
                    if rows:
                        assert sites[0]["location_id"].tolist() == ["A", "B"]
                        np.testing.assert_allclose(
                            sites[0]["occupancy"], occupancies[model][:2]
                        )
                        expected = np.array([10, 11]) + 10 * model
                        np.testing.assert_allclose(
                            msm.pyunitwizard.get_value(
                                sites[0]["coordinates"], to_unit="angstrom"
                            )[:, 0],
                            expected,
                        )
        assert path.read_bytes() == original
