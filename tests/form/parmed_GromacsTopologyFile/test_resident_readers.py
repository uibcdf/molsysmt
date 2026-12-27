"""Exercise both parsed GROMACS readers on the same two-copy inventory."""

from pathlib import Path

import numpy as np
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import NotImplementedMethodError, NotWithThisFormError

SOURCE = Path(__file__).with_name("data") / "two_copies.top"
PM = "parmed.GromacsTopologyFile"
OM = "openmm.GromacsTopFile"
EDGES = {
    (PM, PM),
    (PM, "molsysmt.MolSys"),
    (PM, "molsysmt.Topology"),
    (PM, "openmm.Topology"),
    (PM, "mdtraj.Topology"),
    (OM, OM),
    (OM, "molsysmt.Topology"),
    (OM, "openmm.Topology"),
}
SELECTION = [7, 4, 5, 4]


def _reader(source, **options):
    if source == OM:
        return pytest.importorskip("openmm.app").GromacsTopFile(str(SOURCE), **options)
    return pytest.importorskip("parmed.gromacs").GromacsTopologyFile(
        str(SOURCE), **options
    )


def _engine_axis(item, target):
    if target == "openmm.Topology":
        atoms = list(item.atoms())
        labels = [atom.id for atom in atoms]
        bonds = item.bonds()
    else:
        atoms = list(item.atoms)
        labels = [str(atom.serial) for atom in atoms]
        bonds = item.bonds
    assert [atom.name for atom in atoms] == ["C1", "N1", "H1"]
    assert [(a.index, b.index) for a, b in bonds] == [(0, 1)]
    return labels


def _check_copy(item, result, source):
    assert result is not item
    assert msm.get(result, n_atoms=True, n_molecules=True) == [8, 2]
    if source == PM:
        assert result.molecules["TST"][0] is not item.molecules["TST"][0]
        assert result.molecules["TST"][1] == 3
        assert result.itps == item.itps
        assert [(pair.atom1.idx, pair.atom2.idx) for pair in result.adjusts] == [
            (0, 3),
            (4, 7),
        ]
        result.atoms[0].charge = -0.5
        assert item.atoms[0].charge == 0.0
    else:
        assert result.topology is not item.topology
        assert result.createSystem().getNumParticles() == 8
        next(result.topology.atoms()).name = "edited"
        assert next(item.topology.atoms()).name == "C1"


@pytest.mark.parametrize("source,target", sorted(EDGES))
@pytest.mark.parametrize("api", ["direct", "public"])
def test_resident_edge(source, target, api):
    from tests.conversion_truth.test_declared_native_edges import _execute_direct

    if target == "mdtraj.Topology":
        pytest.importorskip("mdtraj")
    if target == "openmm.Topology":
        pytest.importorskip("openmm")
    item = _reader(source)
    selection = list(range(8)) if target == source else SELECTION
    if api == "direct":
        result = _execute_direct(source, target, item, atom_indices=selection)
    else:
        result, report = msm.convert(
            item, to_form=target, selection=selection, return_report=True
        )
        assert msm.get_form(result) == target
        assert report.outcome == ("exact" if source == target else "lossy")
    if source == target:
        _check_copy(item, result, source)
    elif target in {"molsysmt.MolSys", "molsysmt.Topology"}:
        top = result.topology if target == "molsysmt.MolSys" else result
        assert top.atoms.atom_name.tolist() == ["C1", "N1", "H1"]
        assert top.atoms.atom_id.tolist() == (
            ["-1"] * 3 if source == PM else ["5", "6", "8"]
        )
        assert top.groups.group_id.tolist() == (["1"] if source == PM else ["2"])
        assert top.groups.molecule_index.tolist() == [0]
        assert top.molecules.molecule_name.tolist() == ["TST"]
        if target == "molsysmt.MolSys":
            assert msm.get(result, bonded_atom_pairs=True) == [[0, 1]]
            np.testing.assert_equal(
                msm.get(result, element="atom", partial_charge=True), [0.0, 0.25, 0.0]
            )
    else:
        assert _engine_axis(result, target) == ["5", "6", "8"]
        via_native = msm.convert(msm.convert(item, selection=SELECTION), to_form=target)
        assert _engine_axis(via_native, target) == (
            ["-1"] * 3 if source == PM else ["5", "6", "8"]
        )
    assert msm.get(item, n_atoms=True, n_bonds=True) == [8, 6]


@pytest.mark.parametrize("source", [PM, OM])
def test_parameterized_copy_and_selection_guards(source):
    item = _reader(source)
    _check_copy(item, msm.copy(item), source)
    _check_copy(item, msm.extract(item), source)
    _check_copy(item, msm.convert(item, to_form=source), source)
    assert msm.convert(item, to_form=source, copy_if_all=False) is item
    for indices in ([], SELECTION, list(range(7, -1, -1))):
        report = msm.get_conversion_report(item, to_form=source, selection=indices)
        assert report.outcome == "rejected"
        assert report.issues[0].attribute == "atom_indices"
        with pytest.raises(NotImplementedMethodError, match="complete atom inventory"):
            msm.convert(item, to_form=source, selection=indices)
        with pytest.raises(NotImplementedMethodError, match="complete atom inventory"):
            msm.extract(item, selection=indices)
    for target in [source, "molsysmt.Topology", "openmm.Topology"]:
        assert (
            msm.get_conversion_report(
                item, to_form=target, structure_indices=[]
            ).outcome
            == "rejected"
        )
        with pytest.raises(NotImplementedMethodError, match="no structure axis"):
            msm.convert(item, to_form=target, structure_indices=[])
    with pytest.raises(msm.ArgumentError):
        msm.convert(item, selection=[8])


@pytest.mark.parametrize("source", [PM, OM])
def test_occurrences_inventory_and_read_only_access(source):
    item = _reader(source)
    assert msm.get(
        item, n_atoms=True, n_groups=True, n_molecules=True, n_bonds=True
    ) == [8, 2, 2, 6]
    assert msm.get(item, element="atom", molecule_index=True) == [0] * 4 + [1] * 4
    assert msm.get(item, element="molecule", molecule_name=True) == ["TST", "TST"]
    assert msm.get(item, bonded_atom_pairs=True) == [
        [0, 1],
        [1, 2],
        [2, 3],
        [4, 5],
        [5, 6],
        [6, 7],
    ]
    assert msm.get(item, n_structures=True) == 0
    assert not msm.has_attribute(item, "box")
    assert not msm.has_attribute(item, "coordinates")
    assert msm.get(item, element="atom", selection=[7, 0, 7], atom_name=True) == [
        "H1",
        "C1",
        "H1",
    ]
    assert list(
        msm.Iterator(
            item,
            selection=[7, 0, 7],
            atom_name=True,
            molecule_index=True,
            chunk=2,
            output_type="dictionary",
        )
    ) == [
        {"atom_name": ["H1", "C1"], "molecule_index": [1, 0]},
        {"atom_name": ["H1"], "molecule_index": [1]},
    ]
    assert list(msm.Iterator(item, element="group", group_id=True)) == (
        [["0"], ["1"]] if source == PM else [["1"], ["2"]]
    )
    with pytest.raises(NotWithThisFormError):
        list(msm.Iterator(item, coordinates=True))
    with pytest.raises(NotWithThisFormError):
        msm.set(item, element="atom", selection=[0], atom_name=["edited"])
    assert msm.get(item, element="atom", atom_name=True) == ["C1", "N1", "O1", "H1"] * 2


@pytest.mark.parametrize("source", [PM, OM])
def test_original_occurrence_evidence_survives_a_projection(source, tmp_path):
    recorda = pytest.importorskip("recorda")
    item = _reader(source)
    with recorda.session("gromacs_occurrences", path=tmp_path / "audit.jsonl"):
        selected, view = msm.convert(item, selection=SELECTION, return_recorda=True)
    assert recorda.inspect_operation(view.journal_path, view.operation_id) == view
    (leg,) = view.operations[0]["outputs"]["conversion_path"]
    evidence = leg["gromacs_occurrences"]
    assert evidence["n_source_molecules"] == 2
    assert evidence["membership"] == (
        "parmed_template_match" if source == PM else "openmm_molecule_list"
    )
    assert msm.get(selected, n_atoms=True, n_molecules=True) == [3, 1]
    if source == OM:
        projection = leg["openmm_gromacs_projection"]
        assert projection["n_selected_atoms"] == 3
        assert projection["force_field_parameters_transferred"] is False
        assert projection["inferred_bonds"] is False


@pytest.mark.parametrize("source", [PM, OM])
def test_unproven_templates_fall_back_without_using_chain_boundaries(source):
    pytest.importorskip("recorda")
    item = _reader(source)
    if source == PM:
        item.molecules["OTHER"] = item.molecules["TST"]
    else:
        item._molecules = [("TST", 1)]
    _, view = msm.convert(item, return_recorda=True)
    (leg,) = view.operations[0]["outputs"]["conversion_path"]
    assert leg["gromacs_occurrences"]["membership"] == "native_group_inference"


def test_parmed_assignments_distinguish_missing_from_zero():
    item = _reader(PM)
    import parmed as pm

    item.atoms[1]._charge = None
    item.atoms[1].atom_type = pm.topologyobjects.UnassignedAtomType
    assert msm.has_attribute(item, "partial_charge")
    atoms = [1, 4, 2, 1]
    query = dict(element="atom", selection=atoms)
    expected = [np.nan, 0.0, -0.25, np.nan]
    np.testing.assert_equal(msm.get(item, partial_charge=True, **query), expected)
    bundle = msm.get(
        item,
        partial_charge=True,
        atom_ff_type=True,
        atom_name=True,
        output_type="dictionary",
        **query,
    )
    np.testing.assert_equal(bundle["partial_charge"], expected)
    assert list(bundle["atom_ff_type"]) == ["N1", "C1", "O1", "N1"]
    assert bundle["atom_name"] == ["N1", "C1", "O1", "N1"]
    blocks = list(msm.Iterator(item, selection=atoms, chunk=3, partial_charge=True))
    np.testing.assert_equal(np.concatenate(blocks), expected)
    assert msm.get(item, connectivity_completeness=True) == "complete"


def test_parmed_structures_keep_both_selected_axes_and_broadcast_cell():
    item = _reader(PM)
    xyz = np.arange(72, dtype=float).reshape(3, 8, 3)
    item.coordinates = xyz.copy()
    item.box = [10.0, 11.0, 12.0, 90.0, 90.0, 90.0]
    assert not msm.has_attribute(item, "b_factor")
    item.atoms[1].bfactor = 4.0
    assert msm.has_attribute(item, "b_factor")
    assert msm.get(item, n_structures=True) == 3
    atoms = [7, 1, 7]
    rows = [2, 0, 2]
    requested = dict(
        selection=atoms,
        structure_indices=rows,
        coordinates=True,
        b_factor=True,
        box=True,
        structure_index=True,
        output_type="dictionary",
    )
    blocks = list(msm.Iterator(item, chunk=2, **requested))
    assert [b["structure_index"] for b in blocks] == [[2, 0], [2]]
    bundle = msm.get(item, element="atom", **requested)
    for field, unit, expected in (
        ("coordinates", "nm", xyz[rows][:, atoms] / 10.0),
        ("box", "nm", np.repeat(np.diag([1.0, 1.1, 1.2])[None], 3, axis=0)),
        ("b_factor", "nm**2", np.tile([0.0, 0.04, 0.0], (3, 1))),
    ):
        values = np.concatenate(
            [msm.pyunitwizard.get_value(b[field], to_unit=unit) for b in blocks]
        )
        np.testing.assert_allclose(values, expected, atol=1.0e-14)
        np.testing.assert_allclose(
            msm.pyunitwizard.get_value(bundle[field], to_unit=unit),
            expected,
            atol=1.0e-14,
        )
    native = msm.convert(item, selection=atoms, structure_indices=rows)
    np.testing.assert_allclose(
        msm.pyunitwizard.get_value(native.structures.coordinates, to_unit="nm"),
        xyz[rows][:, [1, 7]] / 10.0,
    )
    np.testing.assert_equal(item.get_coordinates("all"), xyz)


def test_openmm_static_cell_is_independent_of_coordinates():
    mm = pytest.importorskip("openmm")
    item = _reader(OM, unitCellDimensions=mm.Vec3(2, 3, 4) * mm.unit.nanometer)
    assert msm.get(item, n_structures=True) == 1
    assert msm.has_attribute(item, "box") and not msm.has_attribute(item, "coordinates")
    blocks = list(
        msm.Iterator(
            item,
            structure_indices=[0, 0, 0],
            chunk=2,
            structure_index=True,
            box=True,
            output_type="dictionary",
        )
    )
    assert [b["structure_index"] for b in blocks] == [[0, 0], [0]]
    np.testing.assert_equal(
        np.concatenate(
            [msm.pyunitwizard.get_value(b["box"], to_unit="nm") for b in blocks]
        ),
        np.tile(np.diag([2, 3, 4]), (3, 1, 1)),
    )
    detached = msm.convert(item, to_form="openmm.Topology", selection=SELECTION)
    assert detached.getNumAtoms() == 3
    assert detached.getPeriodicBoxVectors() == item.topology.getPeriodicBoxVectors()
    assert item.topology.getNumAtoms() == 8
    detached.setPeriodicBoxVectors(None)
    assert item.topology.getPeriodicBoxVectors() is not None
    with pytest.raises(msm.ArgumentError):
        list(msm.Iterator(item, structure_indices=[1], box=True))


def test_openmm_structural_projections_report_parameter_and_graph_boundary():
    item = _reader(OM)
    for target in ("openmm.Topology", "molsysmt.Topology", "molsysmt.MolSys"):
        report = msm.get_conversion_report(item, to_form=target, selection=SELECTION)
        fields = {issue.attribute for issue in report.issues}
        assert "force_field_parameters" in fields
        assert ("bonded_atom_pairs" in fields) == (target == "molsysmt.Topology")
        assert "molecular_mechanics" in report.audited_scopes
        with pytest.raises(
            msm.NotCompatibleConversionError, match="force_field_parameters"
        ):
            msm.convert(item, to_form=target, selection=SELECTION, strict=True)
    report = msm.get_conversion_report(
        item, to_form="molsysmt.Topology", selection=[0, 4]
    )
    assert "bonded_atom_pairs" not in {issue.attribute for issue in report.issues}
    for key in ("bond_order", "bond_type", "bond_is_aromatic"):
        assert not msm.has_attribute(item, key)
        assert msm.get(item, element="bond", **{key: True}) == [None] * 6
    bundled = msm.get(
        item,
        element="bond",
        selection=[5, 0, 5],
        bond_type=True,
        bond_order=True,
        bond_is_aromatic=True,
        bond_index=True,
        bonded_atom_pairs=True,
        n_bonds=True,
        output_type="dictionary",
    )
    assert bundled == dict(
        bond_type=[None] * 3,
        bond_order=[None] * 3,
        bond_is_aromatic=[None] * 3,
        bond_index=[5, 0, 5],
        bonded_atom_pairs=[[6, 7], [0, 1], [6, 7]],
        n_bonds=3,
    )
    assert msm.get(item, connectivity_completeness=True) == "partial"
    native = msm.convert(item)
    assert msm.get(native, element="bond", bond_type=True) == ["covalent"] * 6
    assert msm.get(native, element="bond", bond_order=True) == [None] * 6


@pytest.mark.parametrize("source", [OM, PM])
def test_occurrences_survive_h5msm_and_empty_projection(source, tmp_path):
    item = _reader(source)
    for target in ("molsysmt.MolSys", "molsysmt.Topology"):
        empty = msm.convert(item, selection=[], to_form=target)
        assert msm.get(empty, n_atoms=True, n_molecules=True) == [0, 0]
    assert list(msm.select(item, selection="atom_name=='C1'")) == [0, 4]
    path = tmp_path / "two_copies.h5msm"
    msm.convert(msm.convert(item), to_form=path)
    result = msm.convert(path)
    assert msm.get(result, element="molecule", molecule_name=True) == ["TST", "TST"]
    assert msm.get(result, element="atom", molecule_index=True) == [0] * 4 + [1] * 4
    assert msm.get(result, bonded_atom_pairs=True) == msm.get(
        item, bonded_atom_pairs=True
    )
