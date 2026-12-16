"""Public native mechanics settings, resource resolution and recording."""

import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import ArgumentChoiceError
from molsysmt.native import MolecularMechanics, MolSys

puw = msm.pyunitwizard


@pytest.mark.parametrize("route", ["constructor", "property", "set", "set_parameters"])
def test_charge_units_survive_capture_and_reopening(route, tmp_path):
    # A net-charge check alone would also pass after stripping the coulomb unit.
    charges = puw.quantity(np.array([1.602176634e-19, -1.602176634e-19]), "coulomb")
    model = MolecularMechanics()
    if route == "constructor":
        model = MolecularMechanics(partial_charge=charges)
    elif route == "property":
        model.partial_charge = charges
    elif route == "set":
        msm.set(model, partial_charge=charges)
    else:
        model.set_parameters(partial_charge=charges)

    parent = MolSys(n_atoms=2)
    parent.molecular_mechanics = model
    parent.save_mechanical_parameters()
    path = tmp_path / "charges.h5msm"
    msm.convert(parent, to_form=path)
    reopened = msm.h5msm.read(path)
    saved, report = reopened.get_mechanical_parameters(0, return_report=True)
    assert report["status"] == "matched"
    for item in (model, reopened, saved):
        values = msm.get(item, partial_charge=True)
        np.testing.assert_allclose(
            np.asarray(values, dtype=float), [1.0, -1.0], rtol=1e-14, atol=0
        )


def test_direct_column_edits_are_positional_and_validate_before_invalidation():
    model = MolecularMechanics(partial_charge=[0.25, -0.25])
    evidence = {"source": "original"}
    model.partial_charge_assignment = evidence
    before = model.atoms_ff.copy()
    for invalid in (puw.quantity([1, 2], "nm"), [1.0, np.inf], [1.0], [True, 0]):
        with pytest.raises(msm.ArgumentError):
            model.partial_charge = invalid
        pd.testing.assert_frame_equal(model.atoms_ff, before)
        assert model.partial_charge_assignment is evidence
    with pytest.raises(msm.ArgumentError):
        MolecularMechanics(partial_charge=puw.quantity([1, 2], "nm"))
    model.partial_charge = pd.Series([-0.5, 0.5], index=[1, 0])
    assert model.partial_charge.tolist() == [-0.5, 0.5]
    assert model.partial_charge_assignment is None


@pytest.mark.parametrize(
    "raw",
    [
        np.ma.array([1.0, -1.0], mask=[False, True]),
        np.array([True, False]),
        np.array([True, 0.1], dtype=object),
    ],
)
@pytest.mark.parametrize("field", ["partial_charge", "formal_charge"])
def test_invalid_magnitudes_are_rejected_before_unit_scaling(raw, field):
    value = puw.quantity(raw, "coulomb")
    model = MolecularMechanics(partial_charge=[0.1, -0.1], formal_charge=[1, -1])
    before = model.atoms_ff.copy()
    with pytest.raises(msm.ArgumentError):
        setattr(model, field, value)
    with pytest.raises(msm.ArgumentError):
        model.set_parameters(forcefield="AMBER14", **{field: value})
    pd.testing.assert_frame_equal(model.atoms_ff, before)
    assert model.forcefield is None


@pytest.mark.parametrize(
    "field,value", [("partial_charge", [1, "x"]), ("atom_ff_type", ["C", 2])]
)
def test_rejected_parent_edit_does_not_create_an_empty_mechanics_table(field, value):
    system = MolSys(n_atoms=2)
    with pytest.raises(msm.ArgumentError):
        msm.set(system, **{field: value})
    assert system.molecular_mechanics.atoms_ff is None
    msm.convert(system, to_form="molsysmt.MolSysDict", strict=True)


def test_mixed_keywords_native_axis_and_dictionary_roundtrip(tmp_path):
    molsys = MolSys(n_atoms=2)
    molsys.structures.coordinates = puw.quantity(np.zeros((1, 2, 3)), "nm")
    mechanics = molsys.molecular_mechanics
    original = np.array([0.25, -0.25])
    extra = object()
    with puw.context(standard_units=["pm", "ps", "Da", "K", "e", "radians"]):
        rest = mechanics.set_parameters(
            True,
            ForceField="AMBER14",
            water_model="TIP3P",
            constraints="hbonds",
            rigid_water=True,
            flexible_constraints=False,
            non_bonded_method="PME",
            cutoff_distance="10 angstroms",
            switch_distance=puw.quantity(800, "pm"),
            dispersion_correction=True,
            ewald_error_tolerance=5e-4,
            hydrogen_mass="2 Da",
            solute_dielectric=1,
            solvent_dielectric=78.5,
            salt_concentration="150 millimolar",
            kappa="0.5 / nm",
            partial_charge=original,
            atom_ff_type=pd.Series(["C", "OA"], index=[1, 0]),
            Platform=extra,
        )
    original[0] = 7
    assert rest == {"Platform": extra}
    assert mechanics.forcefield == "AMBER14"
    assert (
        mechanics.dispersion_correction is True
        and mechanics.flexible_constraints is False
    )
    assert mechanics.ewald_error_tolerance == 5e-4
    assert mechanics.atom_ff_type.tolist() == ["C", "OA"]
    assert mechanics.partial_charge.tolist() == [0.25, -0.25]
    for name, unit, expected in [
        ("cutoff_distance", "nm", 1.0),
        ("switch_distance", "nm", 0.8),
        ("hydrogen_mass", "Da", 2.0),
        ("salt_concentration", "mole/liter", 0.15),
        ("kappa", "1/nm", 0.5),
    ]:
        value = getattr(mechanics, name)
        assert puw.get_unit(value) == puw.unit(unit)
        assert puw.get_value(value) == pytest.approx(expected)
    mechanics.partial_charge_assignment = {
        "status": "stale",
        "software": {"original": "1"},
    }
    params = msm.convert(mechanics, to_form="molsysmt.MolecularMechanicsDict")
    assert msm.get_form(params) == "molsysmt.MolecularMechanicsDict"
    assert "partial_charge_assignment" not in params
    projected = msm.convert(params, to_form="molsysmt.MolecularMechanics")
    assert projected.partial_charge_assignment is None
    assert projected.partial_charge.tolist() == [0.25, -0.25]
    restored = MolecularMechanics()
    assert restored.set_parameters(True, **params) == {}
    assert restored.partial_charge.tolist() == [0.25, -0.25]
    assert restored.atom_ff_type.tolist() == ["C", "OA"]
    assert restored.rigid_water is True
    path = tmp_path / "stored.h5msm"
    msm.h5msm.write(molsys, path)
    read = msm.h5msm.read(path).molecular_mechanics
    assert read.partial_charge_assignment == mechanics.partial_charge_assignment
    pd.testing.assert_frame_equal(read.atoms_ff, mechanics.atoms_ff)
    assert puw.get_value(read.cutoff_distance, to_unit="nm") == pytest.approx(1.0)
    assert read.forcefield == "AMBER14"


@pytest.mark.parametrize(
    "invalid",
    [
        {"cutoff_distance": "1 ps"},
        {"switch_distance": 0.5},
        {"hydrogen_mass": "two masses"},
        {"cutoff_distance": puw.quantity([1.0], "nm")},
        {"kappa": "1 nm"},
        {"dispersion_correction": 1},
        {"solute_dielectric": False},
        {"ewald_error_tolerance": np.inf},
        {"water_model": 12},
        {"rigid_water": "False"},
        {"atom_ff_type": ["N"]},
        {"atom_ff_type": ["C", 4]},
        {"atom_ff_type": "Cl"},
        {"formal_charge": [1, 0.5]},
        {"partial_charge": [True, 1.0]},
        {"partial_charge": [1.0, np.inf]},
        {"partial_charge": puw.quantity([1.0, 2.0], "ps")},
        {"partial_charge": [[1.0], [2.0]]},
        {"FORCEFIELD": "other"},
        {"return_non_processed": "yes"},
    ],
)
def test_invalid_later_argument_preserves_settings_table_and_reports(invalid):
    m = MolecularMechanics(
        forcefield="old", partial_charge=[0.2, -0.2], atom_ff_type=["X", "Y"]
    )
    m.partial_charge_assignment = charge_report = {"source": "charges"}
    m.atom_type_assignment = type_report = {"source": "types"}
    original = m.atoms_ff
    before = original.copy(deep=True)
    with pytest.raises(msm.ArgumentError):
        m.set_parameters(forcefield="new", **invalid)
    assert m.forcefield == "old" and m.atoms_ff is original
    pd.testing.assert_frame_equal(original, before)
    assert (
        m.partial_charge_assignment is charge_report
        and m.atom_type_assignment is type_report
    )


def test_axis_conflict_and_manual_replacement_are_atomic():
    m = MolecularMechanics()
    with pytest.raises(msm.ArgumentError):
        m.set_parameters(atom_ff_type=["C", "O"], partial_charge=[1])
    assert m.atoms_ff is None
    assert (
        m.set_parameters(
            partial_charge=[None, 0.2],
            atom_ff_type=["C", None],
            formal_charge=[1, pd.NA],
        )
        is None
    )
    assert pd.isna(m.partial_charge[0]) and pd.isna(m.atom_ff_type[1])
    assert m.formal_charge[0] == 1 and pd.isna(m.formal_charge[1])
    m.partial_charge_assignment = charge = {"source": "original"}
    m.atom_type_assignment = types = {"source": "original"}
    opaque = {
        "atoms_ff": None,
        "atom_type_assignment": None,
        "partial_charge_assignment": None,
        "custom": 42,
    }
    assert m.set_parameters(True, **opaque) == opaque
    assert m.partial_charge_assignment is charge and m.atom_type_assignment is types
    assert m.set_parameters(atom_ff_type=None) is None
    assert m.atom_type_assignment is None and m.partial_charge_assignment is charge
    assert m.atom_ff_type is None
    m.set_parameters(partial_charge=puw.quantity([0.3, -0.3], "elementary_charge"))
    assert m.partial_charge_assignment is None and m.partial_charge.tolist() == [
        0.3,
        -0.3,
    ]
    m.set_parameters(partial_charge=None, formal_charge=None, forcefield=None)
    assert m.atoms_ff is None and m.forcefield is None


@pytest.mark.parametrize(
    "water,implicit,xml,leap",
    [
        (None, None, [], []),
        ("TIP3P", None, ["amber14/tip3p.xml"], ["leaprc.water.tip3p"]),
        (None, "OBC1", ["implicit/obc1.xml"], []),
        ("TIP3P", "OBC1", ["implicit/obc1.xml"], []),
    ],
)
def test_resource_lookup_is_detached_and_respects_implicit_precedence(
    water, implicit, xml, leap
):
    m = MolecularMechanics(
        forcefield="AMBER14", water_model=water, implicit_solvent=implicit
    )
    m.get_openmm_forcefield_names().clear()
    m.get_leap_parameters()["forcefield"].clear()
    assert m.get_openmm_forcefield_names() == ["amber14-all.xml", *xml]
    assert m.get_leap_parameters() == {
        "forcefield": ["leaprc.protein.ff14SB", *leap],
        "water_model": water,
        "implicit_solvent": implicit,
    }


def test_unsupported_model_is_not_replaced():
    m = MolecularMechanics(forcefield="AMBER14", implicit_solvent="OBC2")
    assert m.get_openmm_forcefield_names() == ["amber14-all.xml", "implicit/obc2.xml"]
    with pytest.raises(ArgumentChoiceError):
        m.get_leap_parameters()
    with pytest.raises(ArgumentChoiceError):
        MolecularMechanics(forcefield="GAFF").get_openmm_forcefield_names()


def test_lookup_without_installed_engine():
    code = """
import importlib.abc
import sys
class Absent(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0]=='openmm':
            raise ModuleNotFoundError(fullname)
sys.meta_path.insert(0, Absent())
from molsysmt.native import MolecularMechanics
m = MolecularMechanics(forcefield="AMBER14")
assert m.get_leap_parameters()["forcefield"] == ["leaprc.protein.ff14SB"]
assert m.get_openmm_forcefield_names() == ["amber14-all.xml"]
assert "openmm" not in sys.modules
try:
    m.to_openmm_ForceField()
except ImportError as exc:
    assert "openmm" in str(exc).lower()
else:
    raise AssertionError("Expected a missing OpenMM diagnostic")
"""
    run = subprocess.run([sys.executable, "-c", code], text=True, capture_output=True)
    assert run.returncode == 0, run.stderr


def test_construct_real_force_field_from_registry():
    app = pytest.importorskip("openmm.app")
    m = MolecularMechanics(forcefield="AMBER14", water_model="TIP3P")
    field = m.to_openmm_ForceField()
    assert isinstance(field, app.ForceField) and field is not m.to_openmm_ForceField()
    topology = app.Topology()
    water = topology.addResidue("HOH", topology.addChain())
    oxygen = topology.addAtom("O", app.element.oxygen, water)
    for name in ("H1", "H2"):
        topology.addBond(oxygen, topology.addAtom(name, app.element.hydrogen, water))
    system = field.createSystem(topology)
    assert system.getNumParticles() == 3 and system.getNumConstraints() == 3


def test_recorda_reports_changes_and_loaded_templates(tmp_path, monkeypatch):
    recorda = pytest.importorskip("recorda")
    pytest.importorskip("openmm")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    m = MolecularMechanics(forcefield="old", atom_ff_type=["N"])
    m.atom_type_assignment = {"source": "original"}
    (rest, update) = m.set_parameters(
        True,
        return_recorda=True,
        forcefield="AMBER14",
        atom_ff_type=None,
        cutoff_distance="8 angstrom",
        platform="CPU",
    )
    assert rest == {"platform": "CPU"}
    assert recorda.inspect_operation(update.journal_path, update.operation_id) == update
    row = update.operations[0]["outputs"]["mechanics_update"]
    assert row["assigned"] == ["cutoff_distance", "forcefield"]
    assert row["cleared"] == ["atom_ff_type"] and row["invalidated_reports"] == [
        "atom_type_assignment"
    ]
    assert row["n_unprocessed"] == 1
    assert row["settings"]["forcefield"] == "AMBER14"
    length = puw.QuantityRecord.from_dict(
        row["settings"]["cutoff_distance"]
    ).to_quantity(
        field="molsysmt.MolecularMechanics/cutoff_distance",
        dimensionality=puw.get_dimensionality(puw.quantity(1.0, "nm")),
    )
    assert puw.get_value(length, to_unit="nm") == pytest.approx(0.8)
    _, columns = m.set_parameters(partial_charge=[None, 0.2], return_recorda=True)
    observed = columns.operations[0]["outputs"]["mechanics_update"]
    assert observed["n_present_by_column"] == {"partial_charge": 1}
    assert observed["n_atoms"] == 2 and observed["settings"] == {}
    field, loaded = m.to_openmm_ForceField(return_recorda=True)
    assert recorda.inspect_operation(loaded.journal_path, loaded.operation_id) == loaded
    receipt = loaded.operations[0]["outputs"]["forcefield_resources"]
    assert (
        receipt["resources"] == ["amber14-all.xml"]
        and receipt["outcome"] == "templates_loaded"
    )
    assert field is not None
