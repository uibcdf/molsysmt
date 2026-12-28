"""Testing the contractual read scope of the file:gro adapter."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw

GRO_TEXT = """Two-atom triclinic GRO fixture
    2
    7LIG     C1   41   0.100   0.200   0.300  0.0100  0.0200  0.0300
    7LIG     O2   42   0.400   0.500   0.600 -0.0100 -0.0200 -0.0300
   2.00000   3.00000   4.00000   0.10000   0.20000   0.30000   0.40000   0.50000   0.60000
"""


@pytest.fixture
def gro_path(tmp_path):
    """Writing a deterministic GRO fixture."""

    path = tmp_path / "triclinic.gro"
    path.write_text(GRO_TEXT, encoding="utf-8")
    return path


@pytest.fixture
def gro_molsys(gro_path):
    """Reading the deterministic GRO fixture without bond inference."""

    return msm.convert(
        gro_path,
        to_form="molsysmt.MolSys",
        get_missing_bonds=False,
    )


def test_file_gro_reads_topology_with_string_ids(gro_molsys):
    assert gro_molsys.topology.n_atoms == 2
    assert gro_molsys.topology.n_groups == 1
    assert gro_molsys.topology.atoms["atom_id"].tolist() == ["41", "42"]
    assert gro_molsys.topology.groups["group_id"].tolist() == ["7"]
    assert gro_molsys.topology.atoms["atom_name"].tolist() == ["C1", "O2"]


def test_file_gro_reads_coordinates_velocities_and_triclinic_box(gro_molsys):
    np.testing.assert_allclose(
        puw.get_value(gro_molsys.structures.coordinates, to_unit="nm"),
        [[[0.1, 0.2, 0.3], [0.4, 0.5, 0.6]]],
    )
    np.testing.assert_allclose(
        puw.get_value(gro_molsys.structures.velocities, to_unit="nm/ps"),
        [[[0.01, 0.02, 0.03], [-0.01, -0.02, -0.03]]],
    )
    np.testing.assert_allclose(
        puw.get_value(gro_molsys.structures.box, to_unit="nm"),
        [[[2.0, 0.1, 0.2], [0.3, 3.0, 0.4], [0.5, 0.6, 4.0]]],
    )


def test_file_gro_applies_atom_and_structure_subsets(gro_path):
    output = msm.convert(
        gro_path,
        to_form="molsysmt.MolSys",
        selection=[1],
        structure_indices=[0],
        get_missing_bonds=False,
    )

    assert output.topology.atoms["atom_id"].tolist() == ["42"]
    assert output.structures.coordinates.shape == (1, 1, 3)
    assert output.structures.velocities.shape == (1, 1, 3)
    assert output.structures.box.shape == (1, 3, 3)


def test_file_gro_matches_openmm_for_coordinates_and_box(gro_path, gro_molsys):
    openmm = pytest.importorskip("openmm")
    openmm_app = pytest.importorskip("openmm.app")
    openmm_gro = openmm_app.GromacsGroFile(str(gro_path))

    expected_coordinates = np.asarray(
        openmm_gro.getPositions(asNumpy=True).value_in_unit(openmm.unit.nanometer)
    )
    expected_box = np.asarray(
        openmm_gro.getPeriodicBoxVectors().value_in_unit(openmm.unit.nanometer)
    )

    np.testing.assert_allclose(
        puw.get_value(gro_molsys.structures.coordinates, to_unit="nm")[0],
        expected_coordinates,
    )
    np.testing.assert_allclose(
        puw.get_value(gro_molsys.structures.box, to_unit="nm")[0],
        expected_box,
    )


def test_native_gro_keeps_extended_decimals_title_and_missing_velocity(tmp_path):
    path = tmp_path / "precise.gro"
    xyz = [[-123.123456, 1234.234567, -0.345678], [0, 0.123456, 0.654321]]
    velocity = [0, -0.0123456, 0.0234567]
    with path.open("w") as stream:
        stream.write("Extended coordinate precision t= 7.125 step= 87\n    2\n")
        for i, (label, row) in enumerate(zip(("C1", "O2"), xyz, strict=True)):
            stream.write(f"{7:5d}{'LIG':<5s}{label:>5s}{i + 41:5d}")
            stream.write("".join(f"{value:11.6f}" for value in row))
            if i == 1:
                stream.write("".join(f"{value:11.7f}" for value in velocity))
            stream.write("\n")
        stream.write("2.0 3.0 4.0\n")
    original = path.read_bytes()
    source = msm.convert(path, get_missing_bonds=False, structure_indices=[0, 0])
    destination = msm.convert(source, to_form=tmp_path / "precise.h5msm")
    for system, rows in ((path, [0, 0]), (source, "all"), (destination, "all")):
        ids, coordinates, velocities = msm.get(
            system,
            element="atom",
            atom_id=True,
            coordinates=True,
            velocities=True,
            structure_indices=rows,
        )
        assert ids == ["41", "42"]
        np.testing.assert_array_equal(
            puw.get_value(coordinates, to_unit="nm"), [xyz, xyz]
        )
        np.testing.assert_array_equal(
            puw.get_value(velocities, to_unit="nm/ps"),
            [[[np.nan] * 3, velocity], [[np.nan] * 3, velocity]],
        )
        time, steps = msm.get(
            system, time=True, structure_id=True, structure_indices=rows
        )
        np.testing.assert_array_equal(puw.get_value(time, to_unit="ps"), [7.125, 7.125])
        assert [str(step) for step in steps] == ["87", "87"]
    assert path.read_bytes() == original


def test_native_gro_without_title_metadata_does_not_invent_time_or_step(gro_path):
    assert msm.get(gro_path, time=True, structure_id=True) == [None, None]


def test_gro_journal_captures_inferred_connectivity_before_selection(
    tmp_path, monkeypatch
):
    from tests.conversion_truth.test_declared_gro_edges import GRO_TEXT as WATER_GRO

    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    path = tmp_path / "water.gro"
    path.write_text(WATER_GRO)
    result, view = msm.convert(path, selection=[0, 2], return_recorda=True)
    assert msm.get(result, element="bond", bonded_atom_pairs=True) == [[0, 1]]
    assert msm.get(result, element="bond", bond_evidence=True) == ["inferred"]
    assert msm.get(result, connectivity_completeness=True) == "partial"
    reopened = recorda.inspect_operation(view.journal_path, view.operation_id)
    (leg,) = [
        leg
        for leg in reopened.operations[0]["outputs"]["conversion_path"]
        if "gro_read" in leg
    ]
    assert leg["gro_read"] == {
        "scope": "native_first_entry_before_output_selection",
        "n_atoms": 3,
        "coordinate_field_width": 8,
        "velocity_atom_count": 0,
        "time_source": "title",
        "step_source": "absent",
        "inference_enabled": True,
        "inferred_bond_count": 2,
        "molecule_membership": "inferred_from_group_and_chain_inventory",
        "n_molecules": 1,
        "n_single_group_lipids": 0,
    }
