"""Cross-check inter-group reductions against independent source atom pairs."""

from collections import defaultdict

import numpy as np
import pandas as pd
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import ArgumentError, NotImplementedMethodError

contacts = msm.structure.get_group_contacts


@pytest.fixture
def source():
    builder = msm.build.editable()
    for name in ("ALA", "HOH", "ATP"):
        atoms = [builder.add_atom(atom_name=f"O{i}", atom_type="O") for i in (1, 2)]
        builder.add_group(atom_indices=atoms, group_name=name)
    xyz = np.zeros((2, 6, 3))
    xyz[0, :, 0] = [0.0, 0.125, 0.25, 0.375, 0.875, 0.0]
    xyz[1, :, 0] = [0.0, 0.125, 0.5, 0.625, 0.875, 0.9375]
    builder.set_coordinates(puw.quantity(xyz, "nm"))
    m = builder.build()
    m.structures.box = puw.quantity(np.repeat(np.eye(3)[None], 2, axis=0), "nm")
    return m


@pytest.mark.parametrize("threshold", ["0.125 nm", "1.25 angstroms"])
@pytest.mark.parametrize("permuted", [False, True])
@pytest.mark.parametrize("periodic", [False, True])
@pytest.mark.parametrize("directed", [False, True])
def test_contacts_match_explicit_pair_enumeration(
    source, threshold, permuted, periodic, directed
):
    if permuted:
        source = msm.permute_atoms(source, [5, 2, 0, 4, 1, 3])
    a = [2, 1, 4, 0, 5, 3, 2]
    b = [4, 1, 0, 5, 0] if directed else None
    opts = dict(
        selection=a,
        selection_2=b,
        threshold=threshold,
        pbc=periodic,
        structure_indices=[1, 0, 1],
    )
    report = contacts(source, **opts, include_atom_pairs=True)
    pairs, minima = msm.structure.get_neighbors(
        source, **opts, output_type="pairs", output_indices="group"
    )
    assert report["pbc"] is periodic and report["directed"] is directed
    assert report["threshold_nm"] == pytest.approx(0.125)
    assert [r["structure_index"] for r in report["structures"]] == [1, 0, 1]
    xyz = puw.get_value(source.structures.coordinates, to_unit="nm")
    group = source.topology.atoms.group_index.tolist()
    for row, labels, minimum in zip(report["structures"], pairs, minima, strict=True):
        points = xyz[row["structure_index"]]
        direct = defaultdict(list)
        for i in set(a):
            for j in set(b if directed else a):
                if group[i] == group[j] or (not directed and group[i] > group[j]):
                    continue
                diff = points[i] - points[j]
                if periodic:
                    diff -= np.rint(diff)
                d = np.linalg.norm(diff)
                if d <= 0.125:
                    direct[group[i], group[j]].append((d, i, j))
        expected = [list(key) for key in sorted(direct)]
        assert row["group_pairs"].shape == (len(expected), 2)
        assert row["group_pairs"].tolist() == labels == expected
        assert row["counts"].dtype.kind == "i"
        assert row["atom_pair_offsets"].tolist() == [0, *np.cumsum(row["counts"])]
        for k, pair in enumerate(sorted(direct)):
            hits = sorted(direct[pair])
            lo, hi = row["atom_pair_offsets"][k : k + 2]
            assert row["counts"][k] == len(hits)
            assert row["atom_pairs"][lo:hi].tolist() == [list(hit[1:]) for hit in hits]
            d, i, j = hits[0]
            assert row["minimum_atom_pairs"][k].tolist() == [i, j]
            assert puw.get_value(row["minimum_distances"], to_unit="nm")[k] == d
            assert puw.get_value(minimum, to_unit="nm")[k] == d


def test_peptide_counts_preserve_binary_projection():
    m = msm.build.build_peptide("AlaValPro", engine="MolSysMT")
    opts = dict(selection=[0], selection_2=[10, 11, 12], threshold="10 nm", pbc=False)
    binary = msm.structure.get_contacts(
        m, **opts, output_type="sorted pairs", output_indices="group"
    )
    row = contacts(m, **opts)["structures"][0]
    assert binary == [row["group_pairs"].tolist()] == [[[0, 1]]]
    assert row["counts"].tolist() == [3]
    assert "atom_pairs" not in row and "atom_pair_offsets" not in row


def test_trp_cage_minima_match_independent_minimum_distance():
    m = msm.convert(msm.systems["Trp-Cage"]["1l2y.pdb"], get_missing_bonds=True)
    a, b = msm.get(
        m, element="group", selection=[4, 15], atom_index=True, get_missing_bonds=False
    )
    opts = dict(selection=a, selection_2=b, structure_indices=[1, 2, 1], pbc=False)
    _, d = msm.structure.get_minimum_distances(m, **opts)
    pairs, distances = msm.structure.get_neighbors(
        m, **opts, threshold="4 angstroms", output_type="pairs", output_indices="group"
    )
    assert pairs == [[[4, 15]], [], [[4, 15]]]
    assert [puw.get_value(v, to_unit="nm").shape for v in distances] == [
        (1,),
        (0,),
        (1,),
    ]
    reference = puw.get_value(d, to_unit="nm").reshape(-1)
    np.testing.assert_allclose(
        reference, [0.37454534, 0.54195349, 0.37454534], atol=1e-7
    )
    np.testing.assert_allclose(
        [puw.get_value(distances[i], to_unit="nm")[0] for i in (0, 2)],
        reference[[0, 2]],
    )


def test_zero_cutoff_no_dense_fallback(source, monkeypatch):
    def reject(*args, **kwargs):
        pytest.fail("Unexpected dense fallback")

    monkeypatch.setattr(msm.structure, "get_distances", reject)
    msm.set(
        source,
        selection=[4],
        structure_indices=[0],
        coordinates=puw.quantity([[[1e-8, 0.0, 0.0]]], "nm"),
    )
    first, second = contacts(source, threshold="0 nm", pbc=False)["structures"]
    assert first["minimum_atom_pairs"].tolist() == [[0, 5]]
    assert first["counts"].tolist() == [1]
    assert second["counts"].size == 0


def test_omissions_ties_and_recorda(source, tmp_path):
    recorda = pytest.importorskip("recorda")
    source.topology.atoms.at[2, "group_index"] = pd.NA
    with recorda.session("group_contacts", path=tmp_path / "group_contacts"):
        report, view = contacts(
            source,
            selection=[2, 5, 4, 5],
            selection_2=[2, 1, 0],
            threshold="1 nm",
            pbc=True,
            return_recorda=True,
        )
    assert {k: v.tolist() for k, v in report["unassigned_atom_indices"].items()} == {
        "A": [2],
        "B": [2],
    }
    first = report["structures"][0]
    assert first["group_pairs"].tolist() == [[2, 0]]
    assert first["counts"].tolist() == [4]
    assert first["minimum_atom_pairs"].tolist() == [[5, 0]]
    outputs = recorda.inspect_operation(
        view.journal_path, view.operation_id
    ).operations[0]["outputs"]
    assert outputs["contact_axes"]["atom_indices"] == [4, 5]
    assert outputs["contact_axes"]["unassigned_b"] == [2]
    assert outputs["group_contacts"]["n_atom_pairs"] == 8
    assert outputs["group_contacts"]["n_group_pairs"] == 2
    assert outputs["group_contacts"]["pbc"]


@pytest.mark.parametrize(
    "opts", [dict(selection=[]), dict(selection_2=[]), dict(selection=[1, 0, 1])]
)
def test_empty_and_same_group_rows(source, opts):
    report = contacts(source, **opts, include_atom_pairs=True)
    assert len(report["structures"]) == 2
    for row in report["structures"]:
        assert (
            row["group_pairs"].shape
            == row["minimum_atom_pairs"].shape
            == row["atom_pairs"].shape
            == (0, 2)
        )
        assert row["atom_pair_offsets"].tolist() == [0]
        assert (
            row["counts"].size == 0
            and puw.get_value(row["minimum_distances"]).size == 0
        )
    assert contacts(source, structure_indices=[])["structures"] == []


def test_minimum_tie_uses_ordered_atom_indices(source):
    opts = dict(
        selection=[1, 0],
        selection_2=[3, 2],
        structure_indices=0,
        threshold="1 nm",
        pbc=False,
    )
    msm.set(
        source,
        selection=[0, 1, 2, 3],
        structure_indices=[0],
        coordinates=puw.quantity(np.zeros((1, 4, 3)), "nm"),
    )
    row = contacts(source, **opts, include_atom_pairs=True)["structures"][0]
    assert row["minimum_atom_pairs"].tolist() == [[0, 2]]
    assert row["atom_pairs"].tolist() == [[0, 2], [0, 3], [1, 2], [1, 3]]


@pytest.mark.parametrize(
    "opts",
    [
        dict(selection=[6]),
        dict(selection_2=[-1]),
        dict(selection_2=[[1, 2]]),
        dict(structure_indices=[2]),
        dict(threshold="1 ps"),
        dict(threshold="-1 nm"),
        dict(threshold="nan nm"),
        dict(include_atom_pairs=1),
    ],
)
def test_invalid_requests(source, opts):
    with pytest.raises(ArgumentError):
        contacts(source, **opts)


@pytest.mark.parametrize(
    "opts",
    [
        dict(n_neighbors=1),
        dict(threshold="1 nm", unique_pairs=True),
        dict(threshold="1 nm", structure_indices_2=1),
        dict(threshold="1 nm", center_of_atoms=True),
    ],
)
def test_unsupported_neighbor_combinations(source, opts):
    with pytest.raises(NotImplementedMethodError):
        msm.structure.get_neighbors(
            source, **opts, output_type="pairs", output_indices="group"
        )


def test_cumulative_retention_budget(source, monkeypatch):
    monkeypatch.setattr(msm.configure, "max_ram_usage", 32768)
    with pytest.raises(msm.MemoryBudgetExceededError):
        contacts(source, selection=[], structure_indices=[1] * 24)


def test_h5msm_selection_and_multiple_units(source, tmp_path):
    path = tmp_path / "groups.h5msm"
    msm.h5msm.write(source, path)
    with puw.context(standard_units=["pm", "ps", "radians"]):
        report = contacts(
            str(path),
            selection="group_index == 2",
            selection_2="group_index == 0",
            structure_indices=[1, 0],
            threshold="0.125 nm",
        )
    assert [r["minimum_atom_pairs"].tolist() for r in report["structures"]] == [
        [[5, 0]],
        [[5, 0]],
    ]
    assert [r["counts"].tolist() for r in report["structures"]] == [[2], [3]]
    np.testing.assert_allclose(
        puw.get_value(report["structures"][0]["minimum_distances"], to_unit="nm"),
        [0.0625],
    )
