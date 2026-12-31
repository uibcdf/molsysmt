"""Reference statistics on nonconsecutive, weighted and periodic observations."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import ArgumentError, MemoryBudgetExceededError


def systems(*, missing=False, inverted=False):
    from molsysmt.native import MolSys

    m = MolSys(n_atoms=3)
    coords = np.zeros((4, 3, 3))
    coords[:, 1, :] = [[10, 0, 0], [0, 30, 0], [0, 0, 10], [0, 0, 0]]
    if missing:
        coords[0, 1] = np.nan
    if inverted:
        coords[1, 1] = [-1, 0, 0]
    coords[:, 2, 0] = [0, 0, 0, 5]
    m.structures.append(
        coordinates=puw.quantity(coords, "angstrom"),
        box=puw.quantity(np.broadcast_to(np.eye(3) * 4, (4, 3, 3)).copy(), "nm"),
    )
    return m


@pytest.mark.parametrize("chunk", [1, 2, 10])
def test_population_with_repeats_and_units(chunk):
    m = systems()
    result = msm.structure.get_distance_statistics(
        m,
        [[0, 1], [1, 0], [1, 0]],
        pairs=True,
        structure_indices=[1, 0, 1],
        chunk=chunk,
        pbc=False,
    )
    assert result["atom_pairs"].tolist() == [[0, 1], [1, 0], [1, 0]]
    assert result["structure_indices"].tolist() == [1, 0, 1]
    assert result["counts"].tolist() == [3, 3, 3]
    np.testing.assert_allclose(puw.get_value(result["mean"], to_unit="nm"), 7 / 3)
    np.testing.assert_allclose(
        puw.get_value(result["variance"], to_unit="nm**2"), 8 / 9
    )
    image = msm.structure.get_distance_statistics(
        m, [1, 2], [0, 1], structure_indices=[1, 0], chunk=chunk, pbc=True
    )
    assert image["atom_pairs"].tolist() == [[1, 0], [1, 1], [2, 0], [2, 1]]
    np.testing.assert_allclose(puw.get_value(image["mean"], to_unit="nm"), [1, 0, 0, 1])
    np.testing.assert_allclose(
        puw.get_value(image["variance"], to_unit="nm**2"), 0, atol=1e-12
    )


def test_empty_missing_and_singleton():
    m = systems(missing=True)
    result = msm.structure.get_distance_statistics(
        m, [[0, 1], [0, 2]], pairs=True, structure_indices=[0, 3], pbc=False
    )
    assert result["counts"].tolist() == [1, 2]
    np.testing.assert_allclose(
        puw.get_value(result["variance"], to_unit="nm**2"), [0, 0.0625]
    )
    empty = msm.structure.get_distance_statistics(
        m, [[0, 1]], pairs=True, structure_indices=[]
    )
    assert empty["counts"].tolist() == [0]
    assert np.isnan(puw.get_value(empty["mean"])).all()
    assert msm.structure.get_distance_statistics(m, [], pairs=True)[
        "atom_pairs"
    ].shape == (0, 2)


@pytest.mark.parametrize("chunk", [1, 2, 5])
def test_orientational_tensor_and_weighted_support(chunk):
    m = systems()
    order = msm.structure.get_orientational_order
    r = order(m, [[0, 1], [2, 2]], aligned=True, pbc=False, chunk=chunk)
    assert r["counts"].tolist() == [3, 0]
    np.testing.assert_allclose(r["second_moment"][0], np.eye(3) / 3)
    assert r["order"][0] == pytest.approx(0, abs=1e-12)
    assert np.isnan(r["order"][1])
    weighted = order(
        m,
        [[0, 1]],
        structure_indices=[1, 0, 1, 3],
        aligned=True,
        pbc=True,
        weights=[1, 0, 3, 5],
        chunk=chunk,
    )
    assert weighted["counts"].tolist() == [2]
    assert weighted["weight_sums"].tolist() == [4]
    assert weighted["order"].tolist() == pytest.approx([1])
    m = systems(inverted=True)
    assert order(m, [[0, 1]], structure_indices=[0, 1], aligned=True, pbc=False)[
        "order"
    ][0] == pytest.approx(1)


def test_reject_invalid_budget_weights_and_alignment(monkeypatch):
    m = systems()
    for opts in (
        dict(weights=[0]),
        dict(weights=[1, 0, 0, -1]),
        dict(aligned=False),
        dict(chunk=0),
    ):
        with pytest.raises(ArgumentError):
            msm.structure.get_orientational_order(
                m, [[0, 1]], **{"aligned": True, "pbc": False, **opts}
            )
    monkeypatch.setattr(msm.configure, "max_ram_usage", 32)
    with pytest.raises(MemoryBudgetExceededError):
        msm.structure.get_distance_statistics(m, selection="all")


def test_h5msm_streamed_order_and_journal(tmp_path, monkeypatch):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    m = systems()
    path = tmp_path / "data.h5msm"
    msm.convert(m, to_form=path)
    for fn, opts in [
        (msm.structure.get_distance_statistics, dict(pairs=True)),
        (msm.structure.get_orientational_order, dict(aligned=True)),
    ]:
        result, op = fn(
            path,
            [[0, 1]],
            structure_indices=[1, 0, 1],
            pbc=False,
            chunk=1,
            return_recorda=True,
            **opts,
        )
        assert result["counts"].tolist() == [3]
        assert op.operations[0]["outputs"]["ensemble"]["blocks"] == 3
        assert recorda.inspect_operation(op.journal_path, op.operation_id) == op


def test_rotation_repeated_weights_and_attribution():
    from molsysmt.native import MolSys

    ackredit = pytest.importorskip("ackredit")
    m = systems()
    q = np.array([[0.6, -0.8, 0], [0.8, 0.6, 0], [0, 0, 1]])
    r = MolSys(n_atoms=3)
    r.structures.append(
        coordinates=puw.quantity(
            puw.get_value(m.structures.coordinates, to_unit="nm") @ q, "nm"
        )
    )

    def measure(source):
        return msm.structure.get_orientational_order(
            source, [[0, 1]], aligned=True, pbc=False, weights=[1, 3, 2, 0]
        )

    with ackredit.session("order"), ackredit.capture("method") as captured:
        a = measure(m)
    b = measure(r)
    assert any(
        use["item_id"] == "doi:10.1021/ja00381a009"
        for use in captured.attribution.to_dict()["uses"]
    )
    np.testing.assert_allclose(b["second_moment"][0], q.T @ np.diag([1, 3, 2]) @ q / 6)
    np.testing.assert_allclose(a["order"], b["order"])
    assert a["order"][0] == pytest.approx(1 / 12)


@pytest.mark.parametrize("bad", [[[0, True]], [[1.0, 0.0]], [[0, 1, 2]], [[0, -1]]])
def test_bad_pair_axes_are_not_cast_to_indices(bad):
    with pytest.raises(ArgumentError):
        msm.structure.get_distance_statistics(systems(), bad, pairs=True)


def test_weight_zero_and_block_shape_controls(monkeypatch):
    import importlib

    module = importlib.import_module("molsysmt.structure._ensemble_moments")
    original = module.evaluate_endpoint_vectors
    sizes = []

    def observe(first, *args, **kwargs):
        sizes.append(len(first))
        return original(first, *args, **kwargs)

    monkeypatch.setattr(module, "evaluate_endpoint_vectors", observe)
    r = msm.structure.get_orientational_order(
        systems(), [[0, 1]], aligned=True, pbc=False, weights=[0] * 4, chunk=2
    )
    assert sizes == [2, 2]
    assert r["counts"].tolist() == [0] and np.isnan(r["order"]).all()
    monkeypatch.setattr(msm.configure, "max_ram_usage", 20000)
    with pytest.raises(MemoryBudgetExceededError):
        msm.structure.get_distance_statistics(systems(), [0] * 10000, [1] * 10000)
    assert sizes == [2, 2]


def test_angstrom_presentation_and_missing_reordered_sites():
    source = systems(missing=True)
    with puw.context(standard_units=["angstrom", "ps"]):
        r = msm.structure.get_distance_statistics(
            source, [0], [1], structure_indices=[1, 2], pbc=False
        )
        assert puw.has_unit(r["mean"], "angstrom")
        np.testing.assert_allclose(puw.get_value(r["mean"]), 20)
        np.testing.assert_allclose(
            puw.get_value(r["variance"], to_unit="angstrom**2"), 100
        )
        order = msm.structure.get_orientational_order
        a = order(source, [[1, 0], [2, 0]], aligned=True, pbc=False, chunk=1)
        b = order(
            source,
            [[2, 0], [1, 0]],
            aligned=True,
            pbc=False,
            chunk=3,
            structure_indices=[3, 2, 1, 0],
        )
    assert a["counts"].tolist() == [2, 1]
    np.testing.assert_allclose(a["order"], [0.25, 1])
    np.testing.assert_allclose(a["second_moment"], b["second_moment"][::-1])
