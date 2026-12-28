"""Check stable molecule and entity ownership from a GRO with no bond table."""

from contextlib import ExitStack, closing

import numpy as np
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import NotWithThisFormError
from molsysmt.native import GROFileHandler


@pytest.fixture(params=["path", "handler"])
def source(request, tmp_path):
    path = tmp_path / "bilayer.gro"
    labelled = [
        (7, "POPC", "P"),
        (7, "POPC", "C1"),
        (8, "POPC", "P"),
        (8, "POPC", "C1"),
        (8, "DMPC", "P"),
        (9, "HOH", "O"),
    ]
    rows = [
        f"{i:5d}{name:<5}{atom:>5}{n:5d}{n * 0.5:8.3f}   0.100   0.200\n"
        for n, (i, name, atom) in enumerate(labelled, 1)
    ]
    text = "Lipids and solvent\n6\n" + "".join(rows) + "4 4 4\n"
    path.write_text(text)
    with ExitStack() as stack:
        if request.param == "handler":
            item = stack.enter_context(closing(GROFileHandler(path)))
            cursor = item.file.tell()
        else:
            item = path
        yield item
        if request.param == "handler":
            assert not item.file.closed and item.file.tell() == cursor
            assert item.entry.atom_names.tolist() == ["P", "C1", "P", "C1", "P", "O"]
    assert path.read_text() == text


@pytest.mark.parametrize("infer_bonds", [True, False])
@pytest.mark.parametrize("target", ["molsysmt.MolSys", "molsysmt.Topology"])
def test_known_lipids_keep_separate_molecule_indices(source, target, infer_bonds):
    system = msm.convert(source, to_form=target, get_missing_bonds=infer_bonds)
    fields = msm.get(
        system,
        element="group",
        group_id=True,
        group_name=True,
        molecule_index=True,
        entity_index=True,
        output_type="dictionary",
    )
    assert fields["group_id"] == ["7", "8", "8", "9"]
    assert fields["group_name"] == ["POPC", "POPC", "DMPC", "HOH"]
    assert fields["molecule_index"] == [0, 1, 2, 3]
    assert fields["entity_index"] == [0, 0, 1, 2]
    assert msm.get(system, element="atom", molecule_index=True) == [0, 0, 1, 1, 2, 3]
    assert msm.get(system, n_chains=True, n_molecules=True, n_entities=True) == [
        1,
        4,
        3,
    ]


def test_gro_membership_precedes_selection_and_is_recorded(
    source, tmp_path, monkeypatch
):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    subset, view = msm.convert(
        source, selection=[0, 2], get_missing_bonds=False, return_recorda=True
    )
    assert msm.get(subset, n_atoms=True, n_molecules=True, n_entities=True) == [2, 2, 1]
    assert msm.get(subset, element="molecule", molecule_id=True) == ["0", "1"]
    saved = recorda.inspect_operation(view.journal_path, view.operation_id)
    path = saved.operations[0]["outputs"]["conversion_path"]
    (facts,) = [leg["gro_read"] for leg in path if "gro_read" in leg]
    assert facts["scope"] == "native_first_entry_before_output_selection"
    assert facts["n_molecules"] == 4 and facts["n_single_group_lipids"] == 3
    assert facts["molecule_membership"] == "inferred_from_group_and_chain_inventory"
    assert not facts["inference_enabled"] and facts["inferred_bond_count"] == 0


def test_gro_direct_reads_and_iteration_are_independent_of_bonds(source, monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Inventory and coordinate reads requested candidate bonds")

    monkeypatch.setattr(msm.build, "get_missing_bonds", forbidden)
    assert msm.has_attribute(source, "molecule_index")
    for field in ("structure_id", "time", "velocities"):
        assert not msm.has_attribute(source, field)
        assert msm.has_attribute(source, field, include_none=True)
    assert msm.get(source, element="group", molecule_index=True) == [0, 1, 2, 3]
    fields = msm.get(
        source,
        element="group",
        selection=[2, 0, 1],
        group_name=True,
        molecule_index=True,
        molecule_id=True,
        molecule_name=True,
        molecule_type=True,
        entity_index=True,
        entity_id=True,
        entity_name=True,
        entity_type=True,
        output_type="dictionary",
    )
    assert fields["molecule_index"] == [2, 0, 1]
    assert fields["molecule_id"] == ["2", "0", "1"]
    assert fields["entity_index"] == [1, 0, 0]
    assert fields["entity_id"] == ["1", "0", "0"]
    for column in ("group_name", "molecule_name", "entity_name"):
        assert fields[column] == ["DMPC", "POPC", "POPC"]
    assert fields["molecule_type"] == fields["entity_type"] == ["lipid"] * 3
    counts = dict(
        n_atoms=6,
        n_groups=4,
        n_chains=1,
        n_molecules=4,
        n_entities=3,
        n_lipids=3,
        n_waters=1,
        n_structures=1,
    )
    for field, expected in counts.items():
        assert msm.get(source, **{field: True}) == expected
    assert (
        msm.get(source, output_type="dictionary", **dict.fromkeys(counts, True))
        == counts
    )
    assert list(msm.get(source, structure_indices=[0, 0], structure_index=True)) == [
        0,
        0,
    ]
    rows = msm.Iterator(
        source, element="group", selection=[2, 0, 1], molecule_index=True, chunk=2
    )
    assert list(rows) == [[2, 0], [1]]
    positions = msm.Iterator(
        source, selection=[2, 0], coordinates=True, structure_indices=[0, 0, 0], chunk=2
    )
    blocks = [msm.pyunitwizard.get_value(row, to_unit="nm") for row in positions]
    assert [row.shape for row in blocks] == [(2, 2, 3), (1, 2, 3)]
    np.testing.assert_array_equal(np.concatenate(blocks)[:, :, 0], [[1.5, 0.5]] * 3)
    with pytest.raises(NotWithThisFormError):
        msm.set(source, element="atom", selection=[0], atom_name=["OTHER"])
    assert msm.get(source, element="atom", selection=[0], atom_name=True) == ["P"]


def test_default_iteration_keeps_repeated_structure_inventory(source):
    blocks = list(msm.Iterator(source, structure_indices=[0, 0, 0], chunk=2))
    assert [msm.get(block, n_structures=True) for block in blocks] == [2, 1]
    for block in blocks:
        assert msm.get(block, element="group", molecule_index=True) == [0, 1, 2, 3]
    msm.set(blocks[0], element="atom", selection=[0], atom_name=["OTHER"])
    for item in (source, blocks[1]):
        assert msm.get(item, element="atom", selection=[0], atom_name=True) == ["P"]


def test_optional_fields_and_caller_buffer_survive_iteration(tmp_path):
    path = tmp_path / "velocity.gro"
    path.write_text(
        "Title t= 0.0 step= 0\n1\n"
        "    7POPC     P    1   0.100   0.200   0.300  0.0000  0.0000  0.0000\n"
        "2 2 2\n"
    )
    with closing(GROFileHandler(path)) as handler:
        for source_item in [path, handler]:
            for attribute in ["time", "structure_id", "velocities"]:
                assert msm.has_attribute(source_item, attribute)
            cursor = msm.Iterator(
                source_item,
                velocities=True,
                coordinates=True,
                time=True,
                structure_id=True,
                output_type="dictionary",
            )
            assert not handler.file.closed
            if source_item is handler:
                handler.entry.coordinates[0, 0] = msm.pyunitwizard.quantity(9, "nm")
            (row,) = list(cursor)
            np.testing.assert_array_equal(
                msm.pyunitwizard.get_value(row["time"], to_unit="ps"), [0.0]
            )
            np.testing.assert_array_equal(
                msm.pyunitwizard.get_value(row["coordinates"], to_unit="nm"),
                [[[0.1, 0.2, 0.3]]],
            )
            np.testing.assert_array_equal(
                msm.pyunitwizard.get_value(row["velocities"], to_unit="nm/ps"),
                np.zeros((1, 1, 3)),
            )
            assert [str(i) for i in row["structure_id"]] == ["0"]
