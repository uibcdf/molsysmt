"""Validate every potential occluder before invoking either SASA implementation."""

import re

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from tests.physchem.get_sasa.test_get_sasa_units import carbon_system

ENGINES = [("MDTraj", "auto"), ("MolSysMT", False), ("MolSysMT", True)]


@pytest.mark.parametrize("engine,cell", ENGINES)
def test_181l_includes_occluders_outside_the_returned_groups(engine, cell):
    if engine == "MDTraj":
        pytest.importorskip("mdtraj")
    source = msm.convert(
        msm.systems["T4 lysozyme L99A"]["181l.h5msm"], structure_indices=[0]
    )
    options = dict(
        element="group",
        selection=[4, 9],
        structure_indices=[0],
        engine=engine,
        pbc=False,
        probe_radius="1.4 angstroms",
        n_sphere_points=240,
        use_cell_list=cell,
    )
    finite = puw.get_value(msm.physchem.get_sasa(source, **options), to_unit="nm**2")
    assert finite[0, 0] > 0
    if engine == "MDTraj":
        assert finite[0, 1] == 0
    for atom in (42, 1440):
        partial = msm.copy(source)
        msm.set(
            partial,
            selection=[atom],
            coordinates=puw.quantity(np.full((1, 1, 3), np.nan), "nm"),
        )
        with pytest.raises(
            msm.StructuralInconsistencyError,
            match=f"structure index 0, atom index {atom}",
        ):
            msm.physchem.get_sasa(partial, **options)
    assert np.isfinite(puw.get_value(msm.get(source, coordinates=True))).all()


@pytest.mark.parametrize("engine,cell", ENGINES)
@pytest.mark.parametrize("bad", [np.nan, np.inf, -np.inf])
@pytest.mark.parametrize("atom", [0, 1])
def test_invalid_requested_row_fails_before_any_sampling(
    engine, cell, bad, atom, monkeypatch
):
    coords = np.zeros((3, 2, 3))
    coords[:, 1, 0] = [0.4, 0.5, 1.0]
    coords[1, atom, 1] = bad
    molsys = carbon_system(coords, box=np.repeat((np.eye(3) * 4)[None], 3, axis=0))
    options = dict(
        selection=[0], engine=engine, pbc=engine == "MolSysMT", use_cell_list=cell
    )
    if engine == "MDTraj":
        md = pytest.importorskip("mdtraj")
    valid = puw.get_value(
        msm.physchem.get_sasa(molsys, structure_indices=[2, 0, 2], **options),
        to_unit="nm**2",
    )
    assert valid.shape == (3, 1)
    assert valid[0, 0] == valid[2, 0] > valid[1, 0] > 0

    def forbidden(*args, **kwargs):
        pytest.fail(
            "The first valid row was sampled before checking the full selection."
        )

    if engine == "MDTraj":
        monkeypatch.setattr(md, "shrake_rupley", forbidden)
    else:
        from molsysmt._private import rust_backend

        monkeypatch.setattr(
            rust_backend,
            "get_mic_sasa_cell_list" if cell else "get_mic_sasa",
            forbidden,
        )
    with pytest.raises(
        msm.StructuralInconsistencyError, match=f"structure index 1, atom index {atom}"
    ):
        msm.physchem.get_sasa(molsys, structure_indices=[2, 0, 1], **options)
    np.testing.assert_equal(
        puw.get_value(molsys.structures.coordinates, to_unit="nm"), coords
    )


@pytest.mark.parametrize("engine,cell", ENGINES)
def test_sasa_capture_identifies_scope_and_invalid_source_positions(
    engine, cell, tmp_path
):
    recorda = pytest.importorskip("recorda")
    if engine == "MDTraj":
        pytest.importorskip("mdtraj")
    coords = np.zeros((2, 2, 3))
    coords[:, 1, 0] = 1.0
    coords[0, 1, 0] = np.nan
    molsys = carbon_system(coords)
    path = tmp_path / "sasa"
    options = dict(
        selection=[0],
        engine=engine,
        pbc=False,
        probe_radius="140 pm",
        use_cell_list=cell,
        return_recorda=True,
    )
    with recorda.session("sasa", path=path):
        area, view = msm.physchem.get_sasa(molsys, structure_indices=[1, 1], **options)
        with pytest.raises(msm.StructuralInconsistencyError) as failed:
            msm.physchem.get_sasa(molsys, **options)
    assert area.shape == (2, 1)
    saved = recorda.inspect_operation(path, view.operation_id).operations[0]["outputs"]
    assert saved["sasa_axis"]["structure_indices"] == [1, 1]
    facts = saved["sasa"]
    assert facts["n_occluders"] == 2 and facts["n_elements"] == 1
    assert facts["probe_radius_nm"] == pytest.approx(0.14)
    assert facts["method"] == (
        "mdtraj_per_structure"
        if engine == "MDTraj"
        else "cell_list"
        if cell
        else "brute_force"
    )
    oid = re.search(r"operation_id=([0-9a-f-]+)", str(failed.value.__notes__))[1]
    reopened = recorda.inspect_operation(path, oid)
    assert reopened.status == "failed"
    assert reopened.operations[0]["outputs"]["rejection"] == {
        "reason": "nonfinite_occluder_coordinates",
        "atom_index": 1,
        "structure_index": 0,
        "engine": engine,
    }
