"""Compare the delivered file with the selected ParmEd assignments."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw

pmd = pytest.importorskip("parmed")


@pytest.fixture
def source():
    item = pmd.Structure()
    for i, (name, z, mass, label, charge) in enumerate(
        [
            ("C1", 6, 12.01, "CT", 0.1234567),
            ("O2", 8, 15.99, "OH", -0.1234567),
            ("N3", 7, 14.01, "NT", 0.2),
            ("C4", 6, 12.01, "CT", 0.0),
        ]
    ):
        atom = pmd.Atom(
            name=name,
            number=11 + i,
            atomic_number=z,
            mass=mass,
            type=label,
            charge=charge,
        )
        item.add_atom(
            atom,
            "LIG",
            42 if i < 2 else 51,
            chain="A" if i < 2 else "B",
            inscode="X" if i < 2 else "",
        )
    for a, b in zip(item.atoms, item.atoms[1:]):
        item.bonds.append(pmd.Bond(a, b))
    item.atoms[0].epsilon = 0.25
    item.coordinates = np.arange(24).reshape(2, 4, 3) * 0.11
    return item


def _fields(report):
    return {issue.attribute: issue.scope for issue in report.issues}


@pytest.mark.parametrize("ext", ["pdb", "psf", "mol2"])
def test_selected_file_contents_and_omissions(source, ext, tmp_path, monkeypatch):
    pytest.importorskip("openmm")
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "ledger"))
    path = tmp_path / ("selected." + ext)
    options = dict(to_form=path, selection=[3, 0, 1, 1], structure_indices=[1])
    before = msm.get_conversion_report(source, **options)
    fields = _fields(before)
    assert fields["lennard_jones_parameters"] == "molecular_mechanics"
    assert fields["atom_id"] == "topology"
    assert ("particle_mass" in fields) == (ext != "psf")
    assert ("insertion_code" in fields) == (ext != "pdb")
    assert ("group_id" in fields) == (ext == "mol2")
    assert ("atom_ff_type" in fields) == (ext == "pdb")
    assert ("coordinates" in fields) == (ext == "psf")
    with pytest.raises(msm.NotCompatibleConversionError):
        msm.convert(source, strict=True, **options)
    assert not path.exists()
    (out, after), view = msm.convert(
        source, return_report=True, return_recorda=True, **options
    )
    assert out == path and before == after
    reopened = recorda.inspect_operation(view.journal_path, view.operation_id)
    (leg,) = reopened.operations[0]["outputs"]["conversion_path"]
    assert leg["parmed_inventory"]["source_atom_indices"] == [0, 1, 3]
    facts = leg["parmed_projection"]
    assert facts["n_assigned_charges"] == 3
    assert facts["omitted_parameters"]["lennard_jones_parameters"] == 1
    assert facts["insertion_codes_transferred"] == (ext == "pdb")
    restored = msm.convert(
        path, **({"get_missing_bonds": False} if ext == "pdb" else {})
    )
    assert restored.topology.atoms.atom_name.tolist() == ["C1", "O2", "C4"]
    assert restored.topology.chains.chain_id.tolist() == ["A", "B"]
    assert restored.topology.groups.group_id.tolist() == (
        ["1", "2"] if ext == "mol2" else ["42", "51"]
    )
    assert msm.get(restored, n_bonds=True) == 1
    if ext == "pdb":
        assert restored.molecular_mechanics.partial_charge is None
        assert restored.molecular_mechanics.atom_ff_type is None
        assert [
            line[26]
            for line in path.read_text().splitlines()
            if line.startswith(("ATOM", "HETATM"))
        ] == ["X", "X", " "]
        assert leg["pdb_connectivity"]["n_bonds"] == 1
    else:
        labels = (
            restored.topology.atoms.atom_type
            if ext == "mol2"
            else restored.molecular_mechanics.atom_ff_type
        )
        assert labels.tolist() == ["CT", "OH", "CT"]
        np.testing.assert_allclose(
            np.asarray(restored.molecular_mechanics.partial_charge, dtype=float),
            [0.123457, -0.123457, 0],
            atol=1e-12,
        )
    if ext != "psf":
        np.testing.assert_allclose(
            puw.get_value(restored.structures.coordinates, to_unit="angstrom"),
            source.get_coordinates("all")[1:, [0, 1, 3]],
        )
    else:
        assert restored.structures.coordinates is None
        assert [a.mass for a in pmd.load_file(str(path)).atoms] == [12.01, 15.99, 12.01]
    assert [a.number for a in source.atoms] == [11, 12, 13, 14]
    assert not any(r.segid for r in source.residues)
    assert source.get_coordinates("all").shape == (2, 4, 3)


@pytest.mark.parametrize("ext", ["pdb", "psf", "mol2"])
def test_direct_and_staged_files(source, ext, tmp_path):
    pytest.importorskip("openmm")
    native = msm.convert(source)
    # MolSys has no direct MOL2 adapter.
    staged = (
        msm.convert(native, to_form="parmed.Structure") if ext == "mol2" else native
    )
    results = []
    for name, obj in (("direct", source), ("staged", staged)):
        out = msm.convert(
            obj, to_form=tmp_path / (name + "." + ext), selection=[0, 1, 3]
        )
        restored = msm.convert(
            out, **({"get_missing_bonds": False} if ext == "pdb" else {})
        )
        results.append(restored)
        assert restored.topology.chains.chain_id.tolist() == ["A", "B"]
        assert restored.topology.atoms.atom_name.tolist() == ["C1", "O2", "C4"]
        assert msm.get(restored, n_bonds=True) == 1
        if ext != "pdb":
            np.testing.assert_allclose(
                np.asarray(restored.molecular_mechanics.partial_charge, dtype=float),
                [0.123457, -0.123457, 0.0],
            )
        if ext == "psf":
            assert restored.molecular_mechanics.atom_ff_type.tolist() == [
                "CT",
                "OH",
                "CT",
            ]
    if ext != "psf":
        a, b = [
            puw.get_value(r.structures.coordinates, to_unit="angstrom") for r in results
        ]
        assert a.shape == (2 if ext == "pdb" else 1, 3, 3)
        np.testing.assert_allclose(a, b)
    if ext == "pdb":
        assert "42X" in (tmp_path / "direct.pdb").read_text()
        assert "42X" not in (tmp_path / "staged.pdb").read_text()


@pytest.mark.parametrize("ext", ["mol2", "psf"])
def test_unknown_charge_is_never_filled_with_zero(source, ext, tmp_path):
    source.atoms[2].charge = None
    out = tmp_path / ("partial." + ext)
    assert (
        _fields(msm.get_conversion_report(source, to_form=out))["partial_charge"]
        == "molecular_mechanics"
    )
    with pytest.raises(msm.NotCompatibleConversionError, match="charge"):
        msm.convert(source, to_form=out)
    assert not out.exists()
    msm.convert(source, to_form=out, selection=[0, 1])
    assert out.is_file()


def test_all_zero_mol2_reports_the_missing_column(source, tmp_path):
    dest = tmp_path / "zero.mol2"
    result, report = msm.convert(
        source, to_form=dest, selection=[3], return_report=True
    )
    assert _fields(report)["partial_charge"] == "molecular_mechanics"
    assert "NO_CHARGES" in dest.read_text()
    assert not msm.has_attribute(
        msm.convert(result, to_form="parmed.Structure"), "partial_charge"
    )


def test_pdb_formal_charge_is_not_a_particle_charge(source, tmp_path):
    source.atoms[0].formal_charge = 1
    path = tmp_path / "ion.pdb"
    msm.convert(source, to_form=path, structure_indices=[0])
    assert path.read_text().splitlines()[0][78:80] == "1+"
    reread = msm.convert(path, to_form="parmed.Structure")
    assert reread.atoms[0].formal_charge == 1
    assert not msm.has_attribute(reread, "partial_charge")
    assert msm.get(msm.convert(reread), formal_charge=True)[0] == 1


def test_psf_preserves_source_segments_and_rejects_group_collisions(source, tmp_path):
    pytest.importorskip("openmm")
    source.residues[0].segid = "SEG"
    target = tmp_path / "seg.psf"
    out, report = msm.convert(source, to_form=target, return_report=True)
    assert "chain_id" in _fields(report)
    assert msm.convert(out).topology.chains.chain_id.tolist() == ["SEG", "B"]
    source.residues[1].segid = "SEG"
    source.residues[1].number = 42
    with pytest.raises(msm.NotCompatibleConversionError, match="group"):
        msm.convert(source, to_form=tmp_path / "collision.psf")
    assert not (tmp_path / "collision.psf").exists()


@pytest.mark.parametrize("ext", ["pdb", "psf"])
def test_file_failure_never_publishes_or_replaces_an_output(
    source, ext, tmp_path, monkeypatch
):
    from parmed.formats.pdb import PDBFile
    from parmed.formats.psf import PSFFile

    path = tmp_path / ("target." + ext)

    def interrupted(item, dest, **kwargs):
        dest.write("incomplete")
        raise OSError("interrupted")

    monkeypatch.setattr(PDBFile if ext == "pdb" else PSFFile, "write", interrupted)
    with pytest.raises(OSError, match="interrupted"):
        msm.convert(source, to_form=path)
    assert not path.exists()
    assert not list(tmp_path.glob(".molsysmt-new-*"))
    path.write_text("existing")
    with pytest.raises(FileExistsError):
        msm.convert(source, to_form=path)
    assert path.read_text() == "existing"


def test_pdb_derived_parmed_water_allows_fresh_parameterization(tmp_path):
    from tests.form._pdb_projection import waters

    pytest.importorskip("openmm")
    item = msm.convert(waters(tmp_path), to_form="parmed.Structure")
    assert not msm.has_attribute(item, "partial_charge")
    model = msm.convert(
        item,
        to_form="openmm.System",
        structure_indices=[0],
        non_bonded_method="no cutoff",
    )
    assert model.getNumParticles() == 6


def test_pdb_preserves_requested_structure_order_and_requires_a_shared_cell(
    source, tmp_path
):
    source.box = np.array(
        [[10.0, 15.0, 20.0, 90.0, 90.0, 90.0], [15.0, 20.0, 25.0, 90.0, 90.0, 90.0]]
    )
    path = tmp_path / "two.pdb"
    with pytest.raises(msm.NotCompatibleConversionError, match="cell"):
        msm.convert(source, to_form=path)
    assert not path.exists()
    source.box = source.box.copy()  # One shared cell, taken from the first structure.
    out = msm.convert(source, to_form=path, structure_indices=[1, 0, 1])
    restored = msm.convert(out, get_missing_bonds=False)
    np.testing.assert_allclose(
        puw.get_value(restored.structures.coordinates, to_unit="angstrom"),
        source.get_coordinates("all")[[1, 0, 1]],
    )


def test_native_psf_does_not_require_or_assign_bond_order(source, tmp_path):
    pytest.importorskip("openmm")
    path = msm.convert(source, to_form=tmp_path / "first.psf")
    native = msm.convert(path)
    report = msm.get_conversion_report(
        msm.convert(source), to_form=tmp_path / "second.psf"
    )
    assert _fields(report)["coordinates"] == "structures"
    restored = msm.convert(msm.convert(native, to_form=tmp_path / "second.psf"))
    assert msm.get(restored, n_bonds=True) == 3
    assert not msm.has_attribute(restored, "bond_order")
    with pytest.raises(msm.NotCompatibleConversionError, match="order"):
        msm.convert(native, to_form="parmed.Structure")


def test_psf_zero_mass_and_rounding_are_visible(source, tmp_path, monkeypatch):
    pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "ledger"))
    source.atoms[0].mass = 0
    source.atoms[1].mass = 15.99994
    (path, report), view = msm.convert(
        source, to_form=tmp_path / "atoms.psf", return_report=True, return_recorda=True
    )
    fields = _fields(report)
    assert fields["particle_mass"] == "molecular_mechanics"
    assert fields["atom_type"] == "topology"
    assert fields["partial_charge"] == "molecular_mechanics"
    evidence = view.operations[0]["outputs"]["conversion_path"][0]["parmed_projection"]
    assert evidence["n_rounded_charges"] == 2
    assert evidence["n_zero_masses"] == evidence["n_rounded_masses"] == 1
    atoms = pmd.load_file(str(path)).atoms
    assert atoms[0].mass == 0 and atoms[1].mass == 15.9999


def test_native_psf_records_element_masses_and_omitted_coordinates(
    source, tmp_path, monkeypatch
):
    pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "ledger"))
    native = msm.convert(source)
    (path, report), view = msm.convert(
        native,
        selection=[0, 1],
        to_form=tmp_path / "native.psf",
        return_recorda=True,
        return_report=True,
    )
    facts = view.operations[0]["outputs"]["conversion_path"][0]["psf_source"]
    assert facts["n_bonds"] == 1
    assert not facts["bond_order_encoded"]
    assert facts["mass_source"] == "element_reference" and facts["coordinates_omitted"]
    assert _fields(report)["coordinates"] == "structures"
    assert len(pmd.load_file(str(path)).atoms) == 2


def test_mol2_reports_implicit_first_structure_only(source, tmp_path, monkeypatch):
    pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "ledger"))
    path = tmp_path / "first.mol2"
    (out, report), view = msm.convert(
        source, to_form=path, return_report=True, return_recorda=True
    )
    assert _fields(report)["coordinates"] == "structures"
    assert (
        view.operations[0]["outputs"]["conversion_path"][0]["parmed_projection"][
            "n_omitted_mol2_structures"
        ]
        == 1
    )
    assert "coordinates" not in _fields(
        msm.get_conversion_report(source, to_form=path, structure_indices=[1])
    )
    restored = msm.convert(out, to_form="parmed.Structure")
    np.testing.assert_allclose(
        restored.coordinates, source.coordinates, rtol=0, atol=5.01e-5
    )


def test_mol2_audit_does_not_clear_provider_coordinates_after_an_edit(source, tmp_path):
    stored = source.get_coordinates("all")
    source.atoms[0].xx += 0.75
    report = msm.get_conversion_report(source, to_form="file:mol2")
    assert "coordinates" in _fields(report)
    path = msm.convert(source, to_form=tmp_path / "edited.mol2", structure_indices=[0])
    assert msm.has_attribute(source, "coordinates")
    assert msm.get(source, n_structures=True) == 1
    live = msm.get(source, element="atom", coordinates=True)
    np.testing.assert_allclose(
        puw.get_value(live, to_unit="angstrom"), source.coordinates[None]
    )
    assert source._coordinates is stored
    assert msm.convert(path, to_form="parmed.Structure").atoms[0].xx == pytest.approx(
        source.atoms[0].xx
    )


def test_missing_parmed_type_list_is_diagnosed_before_writing(source, tmp_path):
    source.bonds[0].type = pmd.BondType(100.0, 1.0)
    path = tmp_path / "typed.pdb"
    with pytest.raises(msm.NotCompatibleConversionError, match="type list"):
        msm.convert(source, to_form=path)
    assert not path.exists()
    source.bond_types.append(source.bonds[0].type)
    source.bond_types.claim()
    out, report = msm.convert(source, to_form=path, return_report=True)
    assert _fields(report)["bond_mechanical_parameters"] == "molecular_mechanics"
    assert out.is_file()


@pytest.mark.parametrize(
    "field", ["atom_type", "partial_charge", "atom_ff_type", "bond_type"]
)
def test_psf_preflight_checks_only_the_retained_graph(source, field, tmp_path):
    native = msm.convert(source)
    if field == "atom_type":
        native.topology.atoms.loc[3, field] = None
    elif field == "bond_type":
        native.chemical_states._get_chemical_state_bonds().loc[2, field] = "dative"
    else:
        values = getattr(native.molecular_mechanics, field).tolist()
        values[3] = None
        setattr(native.molecular_mechanics, field, values)
    path = tmp_path / "atoms.psf"
    report = msm.get_conversion_report(native, to_form=path)
    assert [i.attribute for i in report.issues].count(field) == 1
    with pytest.raises(msm.NotCompatibleConversionError):
        msm.convert(native, to_form=path)
    assert not path.exists()
    result, report = msm.convert(
        native, to_form=path, selection=[0, 1], return_report=True
    )
    reasons = [issue.reason for issue in report.issues if issue.attribute == field]
    assert reasons == (
        ["PSF rounds partial charges to six decimal places."]
        if field == "partial_charge"
        else []
    )
    restored = msm.convert(result)
    assert msm.get(restored, n_atoms=True, n_bonds=True) == [2, 1]


def test_psf_inventory_alone_cannot_supply_a_reference_graph(source, tmp_path):
    inventory = msm.convert(msm.convert(source).topology)
    path = tmp_path / "missing.psf"
    before = msm.get_conversion_report(inventory, to_form=path)
    assert {"chemical_state_index", "partial_charge", "atom_ff_type"} <= set(
        _fields(before)
    )
    with pytest.raises(
        msm.NotCompatibleConversionError, match="reference chemical state"
    ):
        msm.convert(inventory, to_form=path)
    assert not path.exists()
