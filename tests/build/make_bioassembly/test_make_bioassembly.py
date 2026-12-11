""" """

# Import package, test suite, and other packages as needed
import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt import systems

# Distance between atoms in space and time


@pytest.mark.network
def test_make_bioassembly_molsysmt_MolSys_1():
    molsys = msm.convert("3U71")
    n_atoms = msm.get(molsys, element="system", n_atoms=True)
    molsys_2 = msm.build.make_bioassembly(molsys)
    molsys_3 = msm.build.make_bioassembly(molsys, bioassembly="1")
    n_atoms_2 = msm.get(molsys_2, element="system", n_atoms=True)
    n_atoms_3 = msm.get(molsys_3, element="system", n_atoms=True)
    assert n_atoms == 755
    assert n_atoms_2 == 1510
    assert n_atoms_3 == 1510


def test_generated_copies_receive_unique_chain_ids_and_keep_author_names():
    molsys = msm.convert(systems["Barnase-Barstar"]["1brs.bcif.gz"])
    bioassembly = msm.get(molsys, bioassembly=True)["1"]
    all_chain_indices = np.arange(msm.get(molsys, element="system", n_chains=True))

    bioassembly = {
        "rotations": [bioassembly["rotations"][0]] * 3,
        "translations": [bioassembly["translations"][0]] * 3,
        "chain_indices": [all_chain_indices] * 3,
    }

    source_chain_ids, source_chain_names = msm.get(
        molsys,
        element="chain",
        chain_id=True,
        chain_name=True,
    )
    assembled = msm.build.make_bioassembly(
        molsys,
        bioassembly=bioassembly,
        skip_digestion=True,
    )
    chain_ids, chain_names = msm.get(
        assembled,
        element="chain",
        chain_id=True,
        chain_name=True,
    )

    assert source_chain_ids == list("ABCDEFGHIJKL")
    expected_chain_ids = list("ABCDEFGHIJKLMNOPQRSTUVWXYZ")
    expected_chain_ids.extend(
        ["AA", "AB", "AC", "AD", "AE", "AF", "AG", "AH", "AI", "AJ"]
    )

    assert chain_ids == expected_chain_ids
    assert len(set(chain_ids)) == len(chain_ids)
    assert chain_names == source_chain_names * 3
    assert len(msm.select(assembled, selection="chain_id == 'A'")) == len(
        msm.select(molsys, selection="chain_id == 'A'")
    )


def test_1tcd_identity_report_keeps_deposited_chains_and_default_output():
    path = systems["TcTIM"]["1tcd.bcif.gz"]
    source = msm.convert(path)
    default = msm.build.make_bioassembly(source, bioassembly="1")
    result = msm.build.make_bioassembly(path, return_report=True)
    assembled, report = result["molecular_system"], result["report"]
    assert msm.get_form(default) == "molsysmt.MolSys"
    assert default.topology.chains["chain_id"].tolist() == ["A", "B", "C", "D"]
    assert assembled.topology.chains["chain_id"].tolist() == ["A", "B", "C", "D"]
    assert report["schema"] == "molsysmt.bioassembly@1"
    assert report["assembly_id"] == "1"
    np.testing.assert_array_equal(report["source_structure_indices"], [0])
    np.testing.assert_array_equal(report["output_structure_indices"], [0])
    (operation,) = report["operations"]
    assert operation["operation_index"] == 0
    assert operation["operator_ids"] is None
    assert operation["is_identity"]
    np.testing.assert_array_equal(operation["rotation"], np.eye(3))
    np.testing.assert_array_equal(
        puw.get_value(operation["translation"], to_unit="nm"), [0, 0, 0]
    )

    source_xyz = puw.get_value(source.structures.coordinates, to_unit="nm")
    output_xyz = puw.get_value(assembled.structures.coordinates, to_unit="nm")
    covered = []
    for index, chain in enumerate(report["chain_copies"]):
        assert chain["source_chain_index"] == chain["output_chain_index"] == index
        assert chain["source_chain_id"] == chain["output_chain_id"] == "ABCD"[index]
        assert chain["operation_index"] == 0
        pairs = chain["atom_correspondence"]
        assert pairs.dtype == np.int64
        source_atoms, output_atoms = pairs.T
        np.testing.assert_array_equal(
            source_atoms, msm.select(source, selection=f"chain_index=={index}")
        )
        np.testing.assert_array_equal(output_atoms, source_atoms)
        np.testing.assert_array_equal(
            output_xyz[:, output_atoms], source_xyz[:, source_atoms]
        )
        covered.extend(output_atoms)
    np.testing.assert_array_equal(np.sort(covered), np.arange(3983))
