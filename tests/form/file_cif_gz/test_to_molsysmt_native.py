"""Regression tests for file:cif.gz conversions to native MolSysMT forms."""

import sys

import numpy as np

import molsysmt as msm


def test_file_cif_gz_to_molsysmt_topology_preserves_counts(hp35_cif_gz_file):
    topology = msm.convert(hp35_cif_gz_file, to_form="molsysmt.Topology")

    assert topology.n_atoms == 596
    assert topology.n_groups == 36
    assert topology.n_entities == 1


def test_file_cif_gz_to_molsysmt_molsys_preserves_first_names(hp35_cif_gz_file):
    molsys = msm.convert(hp35_cif_gz_file, to_form="molsysmt.MolSys")

    assert np.all(
        molsys.topology.atoms["atom_name"].to_numpy()[:5]
        == np.array(["N", "CA", "C", "O", "CB"], dtype=object)
    )
    assert np.all(
        molsys.topology.groups["group_name"].to_numpy()[:3]
        == np.array(["MET", "LEU", "SER"], dtype=object)
    )


def test_file_cif_gz_to_molsysmt_molsys_preserves_explicit_entity_ids(hp35_cif_gz_file):
    molsys = msm.convert(hp35_cif_gz_file, to_form="molsysmt.MolSys")

    assert molsys.topology.entities["entity_id"].to_list() == ["1"]


def test_file_cif_gz_conversion_uses_the_portable_public_adapter(
    hp35_cif_gz_file, monkeypatch
):
    import mmcif.io
    from mmcif.io.IoAdapterPy import IoAdapterPy

    from molsysmt.form.file_cif_gz.to_mmcif_PdbxContainers_DataContainer import (
        to_mmcif_PdbxContainers_DataContainer,
    )

    monkeypatch.setattr(mmcif.io, "IoAdapter", IoAdapterPy)
    monkeypatch.setitem(sys.modules, "mmcif.io.IoAdapterCore", None)

    container = to_mmcif_PdbxContainers_DataContainer(hp35_cif_gz_file)

    assert container.getName() == "1VII"
    assert container.getObj("atom_site").getRowCount() == 596


def test_compressed_cif_h5msm_adapter_accepts_source_form_and_atom_subset(
    hp35_cif_gz_file, tmp_path
):
    from molsysmt.form.file_cif_gz.to_file_h5msm import to_file_h5msm

    output = to_file_h5msm(
        hp35_cif_gz_file, atom_indices=[1], output_filename=str(tmp_path / "ca.h5msm")
    )

    result = msm.convert(output)
    assert result.topology.atoms.atom_name.tolist() == ["CA"]
    assert result.structures.coordinates.shape == (1, 1, 3)
