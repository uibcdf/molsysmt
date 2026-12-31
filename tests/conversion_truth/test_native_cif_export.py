"""Native CIF fixture export with an inventory independent of either parser."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import (
    NotCompatibleConversionError,
    NotWithThisFormError,
)
from tests.conversion_truth.test_declared_native_edges import CIF_FORMS, _execute_direct


@pytest.fixture
def source():
    builder = msm.MolSysBuilder()
    atoms = [
        builder.add_atom(atom_name=name, atom_type=name[0], atom_id=aid)
        for name, aid in zip(("C1", "O1", "N1"), ("91", "27", "43"), strict=True)
    ]
    group = builder.add_group(
        atoms, group_id="37", group_name="LIG", group_type="small molecule"
    )
    builder.add_chain([group], chain_id="K", chain_name="A")
    builder.add_bond(0, 1, bond_type="covalent", bond_order=2)
    builder.add_bond(0, 2, bond_type="covalent", bond_order=1)
    system = builder.build()
    system.structures.append(
        coordinates=puw.quantity(
            np.arange(18, dtype=float).reshape(2, 3, 3) / 10, "nm"
        ),
        box=puw.quantity(np.repeat(np.eye(3)[None] * 4, 2, axis=0), "nm"),
        structure_id=np.array(["017", "52"]),
        occupancy=np.array([[0, 1, np.nan], [0.9, 0.7, 1.0]]),
        b_factor=puw.quantity([[0, 1, np.nan], [4, 6, 7]], "angstrom**2"),
    )
    msm.set(
        system,
        element="atom",
        formal_charge=puw.quantity([0, -1, 1], "elementary_charge"),
    )
    return system


@pytest.mark.parametrize("target", sorted(CIF_FORMS))
@pytest.mark.parametrize("route", ["direct", "public"])
def test_native_writer_preserves_fixture_on_both_readers(
    tmp_path, source, target, route
):
    path = tmp_path / ("out." + target[5:])
    if route == "direct":
        _execute_direct("molsysmt.MolSys", target, source, output_filename=str(path))
    else:
        assert msm.convert(source, to_form=path) == path
    raw = path.read_bytes()
    assert msm.get_form(path) == target
    second = tmp_path / ("copy." + target[5:])
    msm.convert(source, to_form=target, output_filename=str(second))
    assert second.read_bytes() == raw
    result = msm.convert(path, get_missing_bonds=False)
    assert result.topology.atoms.atom_id.tolist() == ["91", "27", "43"]
    assert result.topology.groups.group_id.tolist() == ["37"]
    assert result.topology.chains.chain_id.tolist() == ["K"]
    assert result.topology.chains.chain_name.tolist() == ["A"]
    assert msm.get(result, element="atom", formal_charge=True) == [0, -1, 1]
    bonds = result.chemical_states.get_bonds()
    assert bonds[["atom1_index", "atom2_index", "bond_order"]].values.tolist() == [
        [0, 1, 2],
        [0, 2, 1],
    ]
    assert bonds.evidence.tolist() == ["explicit"] * 2
    for st in (
        result.structures,
        msm.convert(path, to_form="molsysmt.Structures", cif_block_index=0),
    ):
        assert list(st.structure_id) == ["017", "52"]
        for name, unit in (
            ("coordinates", "nm"),
            ("box", "nm"),
            ("b_factor", "angstrom**2"),
        ):
            np.testing.assert_allclose(
                puw.get_value(getattr(st, name), to_unit=unit),
                puw.get_value(getattr(source.structures, name), to_unit=unit),
                atol=1e-10,
            )
        np.testing.assert_equal(st.occupancy, source.structures.occupancy)
    assert path.read_bytes() == raw


@pytest.mark.parametrize("target", sorted(CIF_FORMS))
def test_native_file_query_iteration_and_strict_export(tmp_path, source, target):
    path = tmp_path / ("out." + target[5:])
    with pytest.raises(NotCompatibleConversionError):
        msm.convert(source, to_form=path, structure_indices=[1, 0, 1], strict=True)
    assert not path.exists()
    _, report = msm.convert(
        source, to_form=path, structure_indices=[1, 0, 1], return_report=True
    )
    assert "structure_id" in {issue.attribute for issue in report.issues}
    assert msm.get(path, element="atom", atom_id=True) == ["91", "27", "43"]
    chunks = list(msm.Iterator(path, coordinates=True, selection=[2, 0], chunk=2))
    xyz = np.concatenate([puw.get_value(v, to_unit="nm") for v in chunks])
    np.testing.assert_allclose(
        xyz,
        puw.get_value(source.structures.coordinates, to_unit="nm")[[1, 0, 1]][
            :, [2, 0]
        ],
    )
    assert list(msm.Iterator(path, atom_name=True, chunk=2)) == [["C1", "O1"], ["N1"]]
    raw = path.read_bytes()
    with pytest.raises(NotWithThisFormError):
        msm.set(path, selection=[0], atom_name=["Y"])
    with pytest.raises(FileExistsError):
        msm.convert(source, to_form=path)
    assert path.read_bytes() == raw


def test_native_file_export_provenance_and_missing_data(tmp_path, source, monkeypatch):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    path = tmp_path / "parts.bcif.gz"
    _, record = msm.convert(source, to_form=path, selection=[0, 1], return_recorda=True)
    writer = record.operations[0]["outputs"]["conversion_path"][0]["cif_writer"]
    assert (writer["n_connections"], writer["n_sites"], writer["engine"]) == (
        1,
        4,
        "rust",
    )
    assert recorda.inspect_operation(record.journal_path, record.operation_id) == record
    assert msm.get(path, n_atoms=True) == 2
    source.chemical_states.append_state()
    with pytest.raises(NotCompatibleConversionError):
        msm.convert(source, to_form=tmp_path / "refuse.cif")
    assert not (tmp_path / "refuse.cif").exists()


def test_peptide_does_not_invent_bond_types_or_handedness(tmp_path):
    system = msm.build.build_peptide("AlaValPro", engine="MolSysMT")
    path = tmp_path / "peptide.cif"
    with pytest.raises(NotCompatibleConversionError):
        msm.convert(system, to_form=path)
    assert not path.exists()
    bonds = system.chemical_states._resolve_chemical_state().bonds
    bonds["bond_type"] = "covalent"
    msm.convert(system, to_form=path)
    assert "polypeptide(L)" not in path.read_text()
    result = msm.convert(path, get_missing_bonds=False)
    assert result.topology.groups.molecule_index.tolist() == [0, 0, 0]
    assert result.topology.groups.group_name.tolist() == ["ALA", "VAL", "PRO"]
    assert len(result.chemical_states.get_bonds()) == len(bonds)


@pytest.mark.parametrize("bad", ["--3", "03", ".", "?"])
def test_invalid_labels_refused_before_creating_a_file(tmp_path, source, bad):
    path = tmp_path / "bad.bcif.gz"
    source.topology.groups.loc[0, "group_id"] = bad
    with pytest.raises(NotCompatibleConversionError):
        msm.convert(source, to_form=path)
    assert not path.exists()
