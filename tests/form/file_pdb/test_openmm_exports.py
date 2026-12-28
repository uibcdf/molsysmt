"""Check PDB model positions, source labels and selected OpenMM particles."""

import numpy as np
import pytest
from argdigest import UnknownArgumentError

import molsysmt as msm
from molsysmt._private.smonitor import (
    ArgumentConflictError,
    ArgumentError,
    NotImplementedMethodError,
    StructuralInconsistencyError,
)
from molsysmt.form import _dict_modules, load_converter

READER = "openmm.PDBFile"
FIXER = "pdbfixer.PDBFixer"
SYSTEM = "openmm.System"
SIMULATION = "openmm.Simulation"
EDGES = {("file:pdb", target) for target in (READER, FIXER, SYSTEM, SIMULATION)}
EDGES.update(("string:pdb_text", target) for target in (SYSTEM, SIMULATION))
ATOMS = [5, 3, 4, 5]
CELL = np.diag([2.0, 3.0, 4.0])
# Positions of atoms 20, 21 and 22 from the second water, in nm.
LAST = np.array([[0.900, 0.200, 0.010], [0.995, 0.200, 0.010], [0.876, 0.292, 0.010]])


@pytest.fixture
def ensemble(tmp_path):
    pytest.importorskip("openmm")
    path = tmp_path / "waters.pdb"
    text = "CRYST1   20.000   30.000   40.000  90.00  90.00  90.00 P 1           1\n"
    for k in range(3):
        text += f"MODEL     {k + 7:4d}\n"
        for i in range(2):
            for j, (name, x, y) in enumerate(
                [("O", 0, 0), ("H1", 0.95, 0), ("H2", -0.24, 0.92)]
            ):
                text += (
                    f"HETATM{10 + 10 * i + j:5d} {(' ' + name):4s} HOH A{7 + i:4d}    "
                    f"{x + 5 * i + 2 * k:8.3f}{y + k:8.3f}{0.1 * i:8.3f}  1.00  0.00"
                    f"          {name[0]:>2s}  \n"
                )
        text += "ENDMDL\n"
    text += "END\n"
    path.write_text(text)
    yield path
    assert path.read_text() == text
    assert list(tmp_path.glob("*.pdb")) == [path]


def _export(path, target, public, *, rows, atoms=ATOMS, **kwargs):
    if target == FIXER:
        pytest.importorskip("pdbfixer")
    if public:
        return msm.convert(
            path, to_form=target, selection=atoms, structure_indices=rows, **kwargs
        )
    module = _dict_modules["file:pdb"]
    adapter = load_converter(module, module._convert_to[target])
    return adapter(path, atom_indices=atoms, structure_indices=rows, **kwargs)


def _inventory(topology):
    from openmm import unit

    atoms = list(topology.atoms())
    assert [(a.id, a.name) for a in atoms] == [("20", "O"), ("21", "H1"), ("22", "H2")]
    assert [(g.chain.id, g.id) for g in topology.residues()] == [("A", "8")]
    assert {tuple(sorted((a.index, b.index))) for a, b in topology.bonds()} == {
        (0, 1),
        (0, 2),
    }
    np.testing.assert_allclose(
        topology.getPeriodicBoxVectors().value_in_unit(unit.nanometer),
        CELL,
        rtol=0,
        atol=1e-12,
    )


def _particles(system):
    import openmm
    from openmm import unit

    assert system.getNumParticles() == 3
    assert system.getNumConstraints() == 3
    masses = [system.getParticleMass(i).value_in_unit(unit.dalton) for i in range(3)]
    np.testing.assert_allclose(masses, [15.999, 1.008, 1.008], atol=0.001)
    (nb,) = [f for f in system.getForces() if isinstance(f, openmm.NonbondedForce)]
    charges = [
        nb.getParticleParameters(i)[0].value_in_unit(unit.elementary_charge)
        for i in range(3)
    ]
    np.testing.assert_allclose(charges, [-0.834, 0.417, 0.417])
    np.testing.assert_allclose(
        [
            v.value_in_unit(unit.nanometer)
            for v in system.getDefaultPeriodicBoxVectors()
        ],
        CELL,
        rtol=0,
        atol=1e-12,
    )


@pytest.mark.parametrize("public", [False, True])
@pytest.mark.parametrize(
    "target",
    sorted({target for _, target in EDGES}) + ["openmm.Topology", "openmm.Modeller"],
)
def test_openmm_exports(ensemble, target, public):
    from openmm import unit

    kwargs = dict(water_model="TIP3P") if target in (SYSTEM, SIMULATION) else {}
    if target == SIMULATION:
        kwargs["platform"] = "Reference"
    rows = [2] if target == FIXER else [2, 0, 2]
    result = _export(ensemble, target, public, rows=rows, **kwargs)
    assert msm.get_form(result) == target
    if target == SYSTEM:
        _particles(result)
        return
    if target == "openmm.Topology":
        _inventory(result)
        return
    _inventory(result.topology)
    if target == SIMULATION:
        _particles(result.system)
        assert result.context.getPlatform().getName() == "Reference"
        positions = result.context.getState(getPositions=True).getPositions(
            asNumpy=True
        )
    else:
        positions = result.positions
    np.testing.assert_allclose(positions.value_in_unit(unit.nanometer), LAST)
    if target == READER:
        assert result.getNumFrames() == 3
        for i, expected in enumerate([LAST, LAST - [0.4, 0.2, 0], LAST]):
            np.testing.assert_allclose(
                result.getPositions(frame=i, asNumpy=True).value_in_unit(
                    unit.nanometer
                ),
                expected,
                atol=1e-12,
            )
    if target == FIXER:
        assert result.source is None and not result.sequences


@pytest.mark.parametrize("target", [FIXER, "openmm.Modeller", SYSTEM, SIMULATION])
def test_native_route_reopens_selected_positions(ensemble, target, tmp_path):
    from openmm import unit

    if target == FIXER:
        pytest.importorskip("pdbfixer")
    native = msm.convert(
        ensemble, to_form="molsysmt.MolSys", selection=[5, 3, 4], structure_indices=[2]
    )
    archive = tmp_path / "selected.h5msm"
    msm.convert(native, to_form=str(archive))
    reopened = msm.convert(archive, to_form="molsysmt.MolSys")
    assert reopened.topology.atoms.atom_id.tolist() == ["20", "21", "22"]
    np.testing.assert_allclose(
        msm.pyunitwizard.get_value(reopened.structures.coordinates, to_unit="nm"),
        LAST[None],
    )
    kwargs = dict(platform="Reference") if target == SIMULATION else {}
    result = msm.convert(reopened, to_form=target, **kwargs)
    if target == SYSTEM:
        _particles(result)
        return
    _inventory(result.topology)
    if target == SIMULATION:
        _particles(result.system)
        positions = result.context.getState(getPositions=True).getPositions(
            asNumpy=True
        )
    else:
        positions = result.positions
    np.testing.assert_allclose(positions.value_in_unit(unit.nanometer), LAST)


@pytest.mark.parametrize(
    "target", [READER, "openmm.Modeller", FIXER, SYSTEM, SIMULATION]
)
def test_swapped_rows_refused_before_placement(ensemble, target, tmp_path):
    if target == FIXER:
        pytest.importorskip("pdbfixer")
    lines = ensemble.read_text().splitlines(keepends=True)
    lines[-5], lines[-4] = lines[-4], lines[-5]
    other = tmp_path / "reordered"
    other.mkdir()
    path = other / "swapped.pdb"
    path.write_text("".join(lines))
    kwargs = dict(platform="Reference") if target == SIMULATION else {}
    with pytest.raises(
        StructuralInconsistencyError, match="model index 2.*atom record 3"
    ):
        _export(path, target, True, rows=[2], **kwargs)
    native = msm.convert(path, to_form="molsysmt.MolSys", structure_indices=[2])
    assert native.topology.atoms.atom_id.tolist()[3:] == ["20", "21", "22"]
    np.testing.assert_allclose(
        msm.pyunitwizard.get_value(native.structures.coordinates, to_unit="nm")[0, 3:],
        LAST,
    )


def test_fixer_full_model_and_sequence():
    pytest.importorskip("pdbfixer")
    from openmm import app, unit

    path = str(msm.systems["Trp-Cage"]["1l2y.pdb"])
    source = app.PDBFile(path)
    result = msm.convert(path, to_form=FIXER, structure_indices=2)
    assert result.source == path
    assert len(result.sequences) == 1 and len(result.sequences[0].residues) == 20
    assert [a.id for a in result.topology.atoms()] == [
        a.id for a in source.topology.atoms()
    ]
    np.testing.assert_array_equal(
        result.positions.value_in_unit(unit.nanometer),
        source.getPositions(frame=2, asNumpy=True).value_in_unit(unit.nanometer),
    )


@pytest.mark.parametrize("public", [False, True])
def test_fixer_requires_one_valid_model(ensemble, public):
    pytest.importorskip("pdbfixer")
    for rows in ([], [1, 0]):
        with pytest.raises(NotImplementedMethodError):
            _export(ensemble, FIXER, public, rows=rows)
    with pytest.raises(ArgumentError):
        _export(ensemble, FIXER, public, rows=[3])


@pytest.mark.parametrize("target", [FIXER, READER, SYSTEM, SIMULATION])
def test_recorda_projection(ensemble, target, tmp_path, monkeypatch):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "journal"))
    kwargs = dict(platform="Reference") if target == SIMULATION else {}
    rows = [2] if target == FIXER else [2, 0]
    result, view = _export(
        ensemble, target, True, rows=rows, return_recorda=True, **kwargs
    )
    assert msm.get_form(result) == target
    operation = recorda.inspect_operation(
        view.journal_path, view.operation_id
    ).operations[0]
    leg = operation["outputs"]["conversion_path"][-1]
    assert leg["openmm_inventory"]["source_atom_indices"] == [3, 4, 5]
    assert leg["pdb_projection"]["source_structure_indices"] == (
        rows if target == READER else [2]
    )
    if target == FIXER:
        assert leg["pdb_projection"]["n_sequences"] == 0
        assert leg["pdb_projection"]["n_modified_residues"] == 0
    if target in (SYSTEM, SIMULATION):
        model = leg["openmm_parameterization"]
        assert model["n_particles"] == model["n_constraints"] == 3
        assert model["forcefield"] == "AMBER14" and model["water_model"] == "TIP3P"
        assert model["nonbonded"][0]["method"] == "no_cutoff"
        assert model["nonbonded"][0]["cutoff_distance_nm"] is None
        assert model["implicit_solvent"] is None


@pytest.mark.parametrize("via_modeller", [False, True])
def test_system_controls(ensemble, via_modeller):
    import openmm
    from openmm import unit

    item = (
        msm.convert(ensemble, to_form="openmm.Modeller") if via_modeller else ensemble
    )
    _particles(msm.convert(item, to_form=SYSTEM, selection=ATOMS))
    result = msm.convert(
        item,
        to_form=SYSTEM,
        selection=ATOMS,
        water_model="TIP3P",
        non_bonded_method="CutoffNonPeriodic",
        non_bonded_cutoff="9 angstrom",
        hydrogen_mass="2 Da",
        rigid_water=False,
        flexible_constraints=True,
        remove_cm_motion=False,
        dispersion_correction=False,
    )
    assert result.getNumConstraints() == 2
    (bonds,) = [
        f for f in result.getForces() if isinstance(f, openmm.HarmonicBondForce)
    ]
    assert bonds.getNumBonds() == 2
    assert result.getParticleMass(1).value_in_unit(unit.dalton) == pytest.approx(2)
    assert not any(isinstance(f, openmm.CMMotionRemover) for f in result.getForces())
    (nb,) = [f for f in result.getForces() if isinstance(f, openmm.NonbondedForce)]
    assert nb.getCutoffDistance().value_in_unit(unit.nanometer) == pytest.approx(0.9)
    assert not nb.getUseDispersionCorrection()
    with pytest.raises(UnknownArgumentError, match="rigid_water"):
        msm.convert(item, to_form=SIMULATION, rigid_water=False, platform="Reference")
    for invalid_mass in ("2 nm", 2.0):
        with pytest.raises(ArgumentError, match="hydrogen_mass"):
            msm.convert(item, to_form=SYSTEM, hydrogen_mass=invalid_mass)
    with pytest.raises(ArgumentConflictError):
        msm.convert(item, to_form=SYSTEM, water_model="TIP3P", implicit_solvent="OBC2")


def test_compiled_solvent_and_nonbonded_settings(ensemble, tmp_path, monkeypatch):
    import openmm

    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "journal"))
    implicit = msm.convert(
        msm.systems["trialanine"]["ala3.pdb"], to_form=SYSTEM, implicit_solvent="OBC2"
    )
    assert any(isinstance(f, openmm.CustomGBForce) for f in implicit.getForces())
    system, view = msm.convert(
        ensemble,
        to_form=SYSTEM,
        selection=ATOMS,
        non_bonded_method="PME",
        non_bonded_cutoff="8 angstrom",
        switch_distance="6 angstrom",
        ewald_error_tolerance=0.00075,
        return_recorda=True,
    )
    (nb,) = [f for f in system.getForces() if isinstance(f, openmm.NonbondedForce)]
    assert nb.getNonbondedMethod() == nb.PME
    assert nb.getEwaldErrorTolerance() == pytest.approx(0.00075)
    operation = recorda.inspect_operation(
        view.journal_path, view.operation_id
    ).operations[0]
    settings = operation["outputs"]["conversion_path"][-1]["openmm_parameterization"]
    assert settings["periodic"]
    (effective,) = settings["nonbonded"]
    assert effective["method"] == "particle_mesh_ewald"
    assert effective["cutoff_distance_nm"] == pytest.approx(0.8)
    assert effective["switch_distance_nm"] == pytest.approx(0.6)
    assert effective["ewald_error_tolerance"] == pytest.approx(
        nb.getEwaldErrorTolerance()
    )


@pytest.mark.parametrize(
    "target", [READER, FIXER, "openmm.Modeller", SYSTEM, SIMULATION]
)
def test_empty_pdb_axes(ensemble, target):
    from openmm import unit

    kwargs = dict(platform="Reference") if target == SIMULATION else {}
    for rows in ([], None):
        with pytest.raises(NotImplementedMethodError):
            _export(ensemble, target, True, rows=rows, **kwargs)
    if target == SIMULATION:
        with pytest.raises(ArgumentError, match="at least one particle"):
            _export(ensemble, target, True, rows=[1], atoms=[], **kwargs)
        return
    result = _export(ensemble, target, True, rows=[1], atoms=[])
    if target == SYSTEM:
        assert result.getNumParticles() == 0
    else:
        assert result.topology.getNumAtoms() == 0
        assert np.asarray(result.positions.value_in_unit(unit.nanometer)).shape == (
            0,
            3,
        )


@pytest.mark.parametrize("target", [READER, FIXER])
def test_missing_model_records_are_diagnosed(ensemble, target, tmp_path):
    other = tmp_path / "incomplete"
    other.mkdir()
    path = other / "short.pdb"
    lines = ensemble.read_text().splitlines(keepends=True)
    del lines[-3]
    path.write_text("".join(lines))
    with pytest.raises(
        StructuralInconsistencyError, match="5 atom records, expected 6"
    ):
        _export(path, target, True, rows=[2])


@pytest.mark.parametrize("target", [READER, FIXER])
def test_nonstandard_bond_survives_projection_and_model_selection(tmp_path, target):
    pytest.importorskip("openmm")
    text = ""
    for i in (7, 8):
        text += f"MODEL     {i:4d}\n"
        for j in (1, 2, 3):
            text += f"HETATM{j:5d}  C{j}  LIG B   9    {i + j:8.3f}   1.000   2.000  1.00  0.00           C  \n"
        text += "ENDMDL\n"
    path = tmp_path / "explicit.pdb"
    path.write_text(text + "CONECT    1    3\nEND\n")
    result = _export(path, target, True, rows=[1], atoms=[2, 0, 2])
    assert [a.id for a in result.topology.atoms()] == ["1", "3"]
    assert [(a.index, b.index) for a, b in result.topology.bonds()] == [(0, 1)]


@pytest.mark.parametrize("target", [SYSTEM, SIMULATION])
def test_text_uses_selected_openmm_pose_and_records_the_reader(
    ensemble, target, tmp_path, monkeypatch
):
    recorda = pytest.importorskip("recorda")
    from openmm import unit

    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "journal"))
    kwargs = dict(platform="Reference") if target == SIMULATION else {}
    result, view = msm.convert(
        ensemble.read_text(),
        to_form=target,
        selection=ATOMS,
        structure_indices=[2, 0, 2],
        water_model="TIP3P",
        return_recorda=True,
        **kwargs,
    )
    _particles(result if target == SYSTEM else result.system)
    if target == SIMULATION:
        _inventory(result.topology)
        pose = result.context.getState(getPositions=True).getPositions(asNumpy=True)
        np.testing.assert_allclose(pose.value_in_unit(unit.nanometer), LAST, atol=1e-8)
    operation = recorda.inspect_operation(
        view.journal_path, view.operation_id
    ).operations[0]
    leg = operation["outputs"]["conversion_path"][-1]
    assert leg["pdb_projection"]["source_structure_indices"] == [2]
    assert leg["pdb_projection"]["source_bond_count"] == 4
    assert leg["openmm_inventory"]["source_atom_indices"] == [3, 4, 5]
    assert leg["openmm_parameterization"]["n_particles"] == 3


@pytest.mark.parametrize("as_text", [False, True])
@pytest.mark.parametrize(
    "target", [READER, "openmm.Topology", "openmm.Modeller", SYSTEM, SIMULATION, FIXER]
)
def test_direct_reader_refuses_conflicting_connectivity_options(
    ensemble, as_text, target
):
    from molsysmt._private.smonitor import NotCompatibleConversionError

    if target == FIXER:
        pytest.importorskip("pdbfixer")
    source = ensemble.read_text() if as_text else ensemble
    with pytest.raises(NotCompatibleConversionError, match="standard bonds"):
        msm.convert(source, to_form=target, get_missing_bonds=False)
    with pytest.raises(UnknownArgumentError, match="bond_inference_engine"):
        msm.convert(source, to_form=target, bond_inference_engine="MolSysMT")
    if target == "openmm.Topology":
        native = msm.convert(source, get_missing_bonds=False, structure_indices=[0])
        assert msm.convert(native, to_form=target).getNumBonds() == 0
        assert (
            msm.convert(source, to_form=target, get_missing_bonds=True).getNumBonds()
            == 4
        )
