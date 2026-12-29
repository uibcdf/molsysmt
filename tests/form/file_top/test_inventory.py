"""Verify particle inventory, occurrences and explicit TOP connectivity."""

from importlib.util import find_spec
from pathlib import Path

import numpy as np
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import FormatError, NotWithThisFormError

SOURCE = Path(__file__).parents[1] / "parmed_GromacsTopologyFile/data/two_copies.top"
EDGES = {
    ("file:top", target)
    for target in ("file:top", "molsysmt.Topology", "molsysmt.MolSys")
}
pytestmark = pytest.mark.skipif(
    find_spec("parmed") is None, reason="ParmEd preprocessor unavailable"
)


@pytest.mark.parametrize("origin,target", sorted(EDGES))
@pytest.mark.parametrize("mode", ["direct", "public"])
def test_top_routes(origin, target, mode, tmp_path):
    from tests.conversion_truth.test_declared_native_edges import _execute_direct

    selection = [7, 5, 0, 4, 0]
    out = tmp_path / "copy.top"
    if mode == "direct":
        options = (
            {"output_filename": str(out)}
            if target == "file:top"
            else {"atom_indices": selection}
        )
        result = _execute_direct(origin, target, SOURCE, **options)
    else:
        result = msm.convert(
            SOURCE,
            to_form=out if target == "file:top" else target,
            selection="all" if target == "file:top" else selection,
        )
    assert msm.get_form(result) == target
    if target == "file:top":
        assert Path(result) == out and out.read_bytes() == SOURCE.read_bytes()
        return
    assert msm.get(result, n_atoms=True, n_groups=True, n_molecules=True) == [4, 2, 2]
    assert msm.get(
        result, element="atom", atom_id=True, atom_name=True, molecule_index=True
    ) == [["1", "1", "2", "4"], ["C1", "C1", "N1", "H1"], [0, 1, 1, 1]]
    if target == "molsysmt.MolSys":
        assert msm.get(result, bonded_atom_pairs=True) == [[1, 2]]
        assert msm.get(result, n_structures=True) == 0
        np.testing.assert_array_equal(
            msm.get(result, element="atom", partial_charge=True), [0.0, 0.0, 0.25, 0.0]
        )


def test_occurrence_fields_and_iterators(monkeypatch, tmp_path):
    from molsysmt.form.file_top import _inventory

    path = tmp_path / "source.top"
    path.write_bytes(SOURCE.read_bytes())
    real = _inventory._decode
    calls = []

    def counted(path):
        calls.append(path)
        return real(path)

    monkeypatch.setattr(_inventory, "_decode", counted)
    data = msm.get(
        path,
        element="atom",
        selection=[5, 4, 1, 5],
        atom_index=True,
        group_id=True,
        molecule_index=True,
        atom_type=True,
        atom_ff_type=True,
        partial_charge=True,
        bonded_atoms=True,
        output_type="dictionary",
    )
    assert len(calls) == 1
    assert data["group_id"] == ["1"] * 4
    assert data["molecule_index"] == [1, 1, 0, 1]
    assert data["atom_type"] == ["N", "C", "N", "N"]
    assert data["atom_index"] == [5, 4, 1, 5]
    assert data["bonded_atoms"] == [[4, 6], [5], [0, 2], [4, 6]]
    np.testing.assert_array_equal(data["atom_ff_type"], ["N1", "C1", "N1", "N1"])
    np.testing.assert_array_equal(data["partial_charge"], [0.25, 0.0, 0.25, 0.25])
    assert msm.get(
        path, n_atoms=True, n_groups=True, n_molecules=True, n_bonds=True
    ) == [8, 2, 2, 6]
    assert msm.select(path, selection='atom_name=="N1"') == [1, 5]
    assert list(msm.Iterator(path, element="molecule", molecule_name=True)) == [
        ["TST"],
        ["TST"],
    ]
    blocks = msm.Iterator(path, selection=[5, 1, 5], atom_name=True, chunk=2)
    with pytest.raises(NotWithThisFormError):
        msm.set(path, selection=[0], atom_name="changed")
    assert path.read_bytes() == SOURCE.read_bytes()
    path.write_text(path.read_text().replace("TST N1", "TST NX"))
    assert list(blocks) == [["N1", "N1"], ["N1"]]
    assert msm.get(path, element="atom", selection=[1], atom_name=True) == ["NX"]


def test_top_projection_report_and_recorda(tmp_path, monkeypatch):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    (result, rep), view = msm.convert(
        SOURCE, selection=[5, 1, 5], return_report=True, return_recorda=True
    )
    assert msm.get(result, n_atoms=True) == 2 and rep.is_lossy and not rep.is_exhaustive
    assert "force_field_parameters" in {x.attribute for x in rep.issues}
    op = recorda.inspect_operation(view.journal_path, view.operation_id)
    facts = op.operations[0]["outputs"]["conversion_path"][0]["gromacs_top_inventory"]
    assert facts["n_molecules"] == 2 and facts["n_explicit_edges"] == 6
    assert facts["n_selected_atoms"] == 2
    assert not facts["parameterized"] and facts["connectivity"] == "partial"
    with pytest.raises(
        msm.NotCompatibleConversionError, match="force_field_parameters"
    ):
        msm.convert(SOURCE, strict=True)
    with pytest.raises(msm.ArgumentError):
        msm.convert(SOURCE, structure_indices=[0])


def test_gromacs_demo_matches_compiled_inventory():
    path = Path(msm.__file__).parent / "data/gromacs/187l.top"
    from_top = msm.convert(path)
    compiled = msm.convert(path.with_suffix(".tpr"))
    assert msm.get(
        from_top, n_atoms=True, n_groups=True, n_molecules=True, n_bonds=True
    ) == [38280, 12046, 11883, 26419]
    for table, columns in (
        ("atoms", ["group_index", "atom_type", "atom_name"]),
        ("groups", ["group_name", "group_id", "molecule_index"]),
        ("molecules", ["molecule_name"]),
    ):
        for key in columns:
            assert (
                getattr(from_top.topology, table)[key].tolist()
                == getattr(compiled.topology, table)[key].tolist()
            )
    assert msm.get(from_top, bonded_atom_pairs=True) == msm.get(
        compiled, bonded_atom_pairs=True
    )
    assert not msm.has_attribute(path, "bond_order")


def test_directives_default_charges_and_exclusions(tmp_path):
    path = tmp_path / "test.top"
    (tmp_path / "types.itp").write_text("[ atomtypes ]\nCA 6 12.01 0.5 A 1 1\n")
    path.write_text("""#include "types.itp"
[ moleculetype ]
M 3
[ atoms ]
1 CA 37A LIG A 1
2 UNK 37A LIG B 1
3 CA 38 LIG C 2 0.0
4 UNK 38 LIG D 2 -0.5
[ bonds ]
1 2 6
2 3 5
2 3 1
[ constraints ]
3 4 1
2 4 2
[ molecules ]
M 1
""")
    assert msm.get(path, bonded_atom_pairs=True) == [[1, 2], [2, 3]]
    assert msm.get(path, element="group", group_id=True) == ["37A", "38"]
    np.testing.assert_allclose(
        msm.get(path, element="atom", partial_charge=True), [0.5, np.nan, 0, -0.5]
    )
    types = msm.get(path, element="atom", atom_type=True)
    assert types == ["C", None, "C", None]
    assert list(msm.Iterator(path, atom_type=True, chunk=3)) == [
        ["C", None, "C"],
        [None],
    ]


@pytest.mark.parametrize(
    "old,new",
    [
        ("TST 2", "UNK 2"),
        ("TST 2", "TST -1"),
        ("1 2 1 0.145", "1 5 1 0.145"),
        ("2 N1  1", "3 N1  1"),
        ("0.25 14.007", "nan 14.007"),
        ("TST 2", "TST 0"),
    ],
)
def test_invalid_source_rejected_before_selection(tmp_path, old, new):
    path = tmp_path / "invalid.top"
    data = SOURCE.read_text()
    assert old in data
    path.write_text(data.replace(old, new))
    with pytest.raises(FormatError):
        msm.convert(path, selection=[0])


def test_topology_reports_only_selected_edges():
    for selection, has_edge in [([0], False), ([0, 1, 2, 3], True)]:
        rep = msm.get_conversion_report(
            SOURCE, to_form="molsysmt.Topology", selection=selection
        )
        assert (
            "bonded_atom_pairs" in {issue.attribute for issue in rep.issues}
        ) is has_edge
