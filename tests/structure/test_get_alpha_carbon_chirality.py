import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import ArgumentError
from molsysmt.native import Structures


def test_orientation_and_source_axes():
    system = msm.build.build_peptide("AlaGlyVal")
    source = msm.structure.get_alpha_carbon_chirality(system)
    quartet = source["atom_indices"][0]
    xyz = puw.get_value(system.structures.get_coordinates(), to_unit="nm")[0]
    xyz[quartet] = [[0, 0, 0], [0.1, 0, 0], [0, 0.1, 0], [0, 0, 0.1]]
    rotation = np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1]])
    planar = xyz.copy()
    planar[quartet[-1]] = [0.1, 0.1, 0]
    nonfinite = xyz.copy()
    nonfinite[quartet[-1]] = np.nan
    system.structures = Structures(
        coordinates=puw.quantity(
            np.stack(
                [xyz, xyz @ rotation + [1, 2, 3], xyz * [-1, 1, 1], planar, nonfinite]
            )
            * 1000,
            "pm",
        )
    )
    result = msm.structure.get_alpha_carbon_chirality(
        system, [1, 0, 0], [2, 1, 0, 3, 4]
    )
    np.testing.assert_array_equal(result["atom_indices"][1], quartet)
    np.testing.assert_array_equal(result["group_indices"], [1, 0, 0])
    np.testing.assert_array_equal(result["structure_indices"], [2, 1, 0, 3, 4])
    assert result["status"][:, 0].tolist() == ["achiral_glycine"] * 5
    assert result["status"][:, 1].tolist() == [
        "d_like",
        "l_like",
        "l_like",
        "coplanar",
        "nonfinite_coordinates",
    ]
    values = puw.get_value(result["scalar_triple_product"], to_unit="nm**3")
    np.testing.assert_allclose(
        values[:, 1], [-0.001, 0.001, 0.001, 0, np.nan], atol=1e-16
    )
    np.testing.assert_array_equal(result["sign"][:, 1], [-1, 1, 1, 0, 0])


def test_incomplete_ambiguous_and_invalid_axes():
    system = msm.build.build_peptide("Ala")
    incomplete = msm.remove(system, selection='atom_name=="CB"')
    measure = msm.structure.get_alpha_carbon_chirality
    assert measure(incomplete)["status"].item() == "missing_atoms"
    atoms = system.topology.atoms
    atoms.loc[atoms.atom_name == "C", "atom_name"] = "CA"
    assert measure(system)["status"].item() == "ambiguous_atoms"
    for invalid in ([True], [0.1], [1]):
        with pytest.raises(ArgumentError):
            measure(system, invalid)


def test_h5msm_chirality_reads_only_selected_structures_and_quartets(monkeypatch):
    h5py = pytest.importorskip("h5py")
    path = msm.systems["pentalanine"]["traj_pentalanine.h5msm"]
    read = h5py.Dataset.__getitem__
    coordinate_reads = []

    def record(dataset, key, *args, **kwargs):
        values = read(dataset, key, *args, **kwargs)
        if dataset.name.endswith("/coordinates"):
            coordinate_reads.append((key, values.shape))
        return values

    monkeypatch.setattr(h5py.Dataset, "__getitem__", record)
    result = msm.structure.get_alpha_carbon_chirality(
        path, group_indices=[1, 2, 1], structure_indices=[19, 0, 19]
    )
    np.testing.assert_array_equal(result["structure_indices"], [19, 0, 19])
    np.testing.assert_array_equal(result["group_indices"], [1, 2, 1])
    np.testing.assert_array_equal(result["status"], np.full((3, 3), "l_like"))
    products = puw.get_value(result["scalar_triple_product"], to_unit="nm**3")
    np.testing.assert_array_equal(products[0], products[2])
    np.testing.assert_array_equal(products[:, 0], products[:, 2])
    assert not np.isclose(products[0, 0], products[1, 0])

    atoms = np.unique(result["atom_indices"])
    assert {key[0] for key, _ in coordinate_reads} == {0, 19}
    for key, shape in coordinate_reads:
        np.testing.assert_array_equal(key[1], atoms)
        assert shape == (len(atoms), 3)
