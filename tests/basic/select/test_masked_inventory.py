"""Share the inventory but intersect masks only on the requested element axis."""

import numpy as np
import pytest

import molsysmt as msm


@pytest.fixture(params=["mdtraj.Trajectory", "mdtraj.Topology", "openmm.Topology"])
def source(request):
    if request.param.startswith("openmm"):
        app = pytest.importorskip("openmm.app")
        top = app.Topology()
        chain = top.addChain("A")
        for name in ("ALA", "GLY"):
            group = top.addResidue(name, chain)
            top.addAtom("CA", app.element.carbon, group)
            top.addAtom("N", app.element.nitrogen, group)
        return top
    md = pytest.importorskip("mdtraj")
    top = md.Topology()
    chain = top.add_chain(chain_id="A")
    for name in ("ALA", "GLY"):
        group = top.add_residue(name, chain)
        top.add_atom("CA", md.element.carbon, group)
        top.add_atom("N", md.element.nitrogen, group)
    if request.param == "mdtraj.Trajectory":
        return md.Trajectory(np.zeros((2, 4, 3)), top)
    return top


@pytest.mark.parametrize("element, expected", [("group", [1]), ("chain", [0])])
def test_single_projection_preserves_mask_domain(
    source, element, expected, monkeypatch
):
    convert = msm.basic.convert
    projections = []

    def observe(*args, **kwargs):
        if kwargs.get("to_form") == "molsysmt.MolSys":
            projections.append(kwargs["structure_indices"])
        return convert(*args, **kwargs)

    monkeypatch.setattr(msm.basic, "convert", observe)
    for name, result in (("N", expected), ("X", [])):
        projections.clear()
        assert (
            msm.select(
                source,
                selection="atom_name=='CA'",
                element=element,
                mask=f"atom_name=='{name}' and group_name=='GLY'",
            )
            == result
        )
        assert projections == (
            [[]] if msm.get_form(source) == "mdtraj.Trajectory" else ["all"]
        )


def test_mask_is_not_reused_across_calls_or_between_structures():
    md = pytest.importorskip("mdtraj")
    top = md.Topology()
    chain = top.add_chain()
    for name in ("ALA", "GLY"):
        top.add_atom("CA", md.element.carbon, top.add_residue(name, chain))
    xyz = np.zeros((2, 2, 3))
    xyz[:, 1, 0] = [1.0, 0.1]
    trajectory = md.Trajectory(xyz, top)
    options = dict(selection="atom_name=='CA'", element="group")
    for frame, result in ((0, []), (1, [1])):
        assert (
            msm.select(
                trajectory,
                **options,
                structure_indices=[frame],
                mask="atom_index > 0 within 0.45 nm without pbc of atom_index==0",
            )
            == result
        )
    assert msm.select(trajectory, **options, mask="group_name=='GLY'") == [1]
    top.residue(1).name = "ALA"
    assert msm.select(trajectory, **options, mask="group_name=='GLY'") == []


@pytest.mark.parametrize("suffix", ["cif", "cif.gz", "bcif", "bcif.gz"])
def test_masked_cif_reuses_one_read_per_call_and_sees_source_replacement(
    monkeypatch, tmp_path, suffix
):
    from molsysmt.form.file_cif._structures import _handler
    from tests.form.file_cif.test_native_structures import (
        _write_cif,
        source_with_labels,
    )

    block = source_with_labels(["1"])
    path = _write_cif(block, tmp_path / f"sample.{suffix}")
    handler = type(_handler(path))
    original = handler.read_containers
    reads = []

    def read(self, *args, **kwargs):
        reads.append(self)
        return original(self, *args, **kwargs)

    monkeypatch.setattr(handler, "read_containers", read)
    opts = dict(
        element="group", selection="atom_name == 'C1'", mask="atom_name == 'O1'"
    )
    assert msm.select(path, **opts) == [0]
    assert len(reads) == 1
    for field in ("auth_atom_id", "label_atom_id"):
        block.getObj("atom_site").setValue("O2", field, 1)
    _write_cif(block, tmp_path / f"replacement.{suffix}").replace(path)
    assert msm.select(path, **opts) == []
    assert len(reads) == 2
