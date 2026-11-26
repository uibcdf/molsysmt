"""Check exact atom correspondence through the OpenMM pH route."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import ArgumentError

pytest.importorskip("openmm")


def _check_atom_map(source, result):
    output, report = result["molecular_system"], result["report"]
    atom_map = report["atom_map"]
    retained = atom_map["source_to_output_atom_indices"]
    generated = report["generated_output_atom_indices"]
    np.testing.assert_array_equal(
        atom_map["output_to_source_atom_indices"][retained], np.arange(len(retained))
    )
    np.testing.assert_array_equal(
        atom_map["output_to_source_atom_indices"][generated], -1
    )
    np.testing.assert_array_equal(
        puw.get_value(output.structures.coordinates, to_unit="nm")[:, retained],
        puw.get_value(source.structures.coordinates, to_unit="nm"),
    )
    bonds = set(map(tuple, msm.get(output, bonded_atom_pairs=True)))
    for child, parent in zip(generated, report["generated_parent_output_atom_indices"]):
        assert tuple(sorted([child, parent])) in bonds
    assert report["parameters"] == {"pH": 7.4, "variants": "automatic"}
    assert report["source_structure_indices"].tolist() == [0]
    return output, atom_map


def test_openmm_lineage_composes_after_terminal_completion_with_181l():
    path = msm.systems["T4 lysozyme L99A"]["181l.pdb"]
    source = msm.convert(path, selection="molecule_type=='protein'")
    anchors = msm.select(source, selection="atom_name=='CA'")
    caps = msm.build.add_missing_terminal_cappings(source, return_report=True)
    result = msm.build.add_missing_hydrogens(
        caps["molecular_system"], return_report=True
    )
    output, atom_map = _check_atom_map(caps["molecular_system"], result)

    combined = msm.element.atom.compose_atom_maps([caps["report"], atom_map])
    mapped = combined["source_to_output_atom_indices"][anchors]
    assert len(mapped) == 162
    assert len(set(mapped)) == 162
    assert all(output.topology.atoms["atom_name"].iloc[mapped] == "CA")
    np.testing.assert_array_equal(
        puw.get_value(output.structures.coordinates, to_unit="nm")[:, mapped],
        puw.get_value(source.structures.coordinates, to_unit="nm")[:, anchors],
    )


def test_openmm_lineage_reordered_repeated_ids_and_noop():
    source = msm.convert(msm.systems["Met-enkephalin"]["met_enkephalin.pdb"])
    source = msm.remove(source, selection="atom_type=='H'")
    order = np.concatenate(
        [
            atoms.index.to_numpy()[::-1]
            for _, atoms in source.topology.atoms.groupby("group_index")
        ]
    )
    source = msm.permute_atoms(source, order)
    source.topology.atoms["atom_id"] = "repeated"
    result = msm.build.add_missing_hydrogens(source, return_report=True)
    output, atom_map = _check_atom_map(source, result)
    assert len(result["report"]["generated_output_atom_indices"]) > 0
    assert all(atom_map["source_atom_ids"] == "repeated")

    noop = msm.build.add_missing_hydrogens(output, return_report=True)
    _, noop_map = _check_atom_map(output, noop)
    assert noop["report"]["generated_output_atom_indices"].size == 0
    np.testing.assert_array_equal(
        noop_map["source_to_output_atom_indices"], np.arange(output.get_n_atoms())
    )
    with pytest.raises(ArgumentError, match="pH reports require OpenMM"):
        msm.build.add_missing_hydrogens(source, engine="MolSysMT", return_report=True)
