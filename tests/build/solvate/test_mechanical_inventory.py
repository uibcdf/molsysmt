"""Check the solute model and the solvent actually built by each provider."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import ArgumentError, StructuralAttributeDropWarning
from tests.build.test_mechanical_inventory_expansion import _assert_removed, _prepare


@pytest.fixture(scope="module")
def solute():
    peptide = msm.build.build_peptide("AlaValPro", engine="MolSysMT")
    peptide.molecular_mechanics = None
    return msm.build.add_missing_terminal_cappings(peptide)


@pytest.mark.parametrize(
    "engine,seed,charge_source",
    [
        ("OpenMM", None, "forcefield"),
        ("OpenMM", 13, "forcefield"),
        ("PDBFixer", None, "pdbfixer_forcefield"),
        ("MolSysMT", 13, "tabulated_physical_pH7_approximation"),
    ],
)
def test_solvation_invalidates_dry_model_once(
    engine, seed, charge_source, solute, tmp_path, monkeypatch
):
    if engine != "MolSysMT":
        pytest.importorskip(engine.lower())
    pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "journals"))
    source = solute.copy()
    n = source.get_n_atoms()
    source.molecular_mechanics = msm.native.MolecularMechanics(
        forcefield="AMBER14",
        rigid_water=False,
        partial_charge=np.zeros(n),
        implicit_solvent="OBC2",
        solute_dielectric=1.0,
        solvent_dielectric=78.5,
        kappa=msm.pyunitwizard.quantity(0.5, "1/nm"),
        salt_concentration=msm.pyunitwizard.quantity(0.1, "mole/liter"),
    )
    _prepare(source)
    with pytest.warns(StructuralAttributeDropWarning) as warnings:
        output, receipt = msm.build.solvate(
            source,
            engine=engine,
            box_shape="cubic",
            clearance="5 angstroms",
            random_seed=seed,
            return_recorda=True,
        )
    (warning,) = warnings
    implicit = {
        "implicit_solvent",
        "salt_concentration",
        "kappa",
        "solute_dielectric",
        "solvent_dielectric",
    }
    expected = implicit | {"atoms_ff", "particle_parameters", "parameter_sets"}
    assert all(name in str(warning.message) for name in expected)
    assert msm.get(output, n_waters=True) > 0
    _assert_removed(output)
    assert output.molecular_mechanics.forcefield == "AMBER14"
    assert output.molecular_mechanics.rigid_water is False
    assert all(getattr(output.molecular_mechanics, name) is None for name in implicit)
    assert source.get_mechanical_parameters().n_particles == n + 1
    assert source.molecular_mechanics.implicit_solvent == "OBC2"
    assert source.get_n_atoms() == n
    parent = next(op for op in receipt.operations if op["id"] == receipt.operation_id)
    assert parent["name"] == "molsysmt.build.solvate"
    facts = parent["outputs"]
    lost = facts["mechanical_inventory_drop"]
    assert lost["reason"] == "explicit_solvation"
    assert set(lost["fields"]) == expected
    assert (
        lost["n_source_atoms"] == n and lost["n_output_atoms"] == output.get_n_atoms()
    )
    route = facts["solvation"]
    assert route["engine"] == engine and route["water_model"] == "TIP3P"
    assert route["charge_source"] == charge_source
    if engine != "MolSysMT":
        assert route["software"]["openmm"] == pytest.importorskip("openmm").__version__
    else:
        assert route["software"] == {}
    if engine == "PDBFixer":
        assert "pdbfixer" in route["software"]
    assert route["clearance_nm"] == pytest.approx(0.5)
    if seed is not None:
        assert route["ion_engine"] == "MolSysMT"
        assert route["ion_placement"]["random"]["seed"] == str(seed)
        assert route["ion_placement"]["added"]["total"] == msm.get(output, n_ions=True)
    else:
        assert route["ion_engine"] == "OpenMM"
        assert route["ion_placement"] is None


def test_openmm_receipt_distinguishes_stored_request_from_argument(
    solute, tmp_path, monkeypatch
):
    pytest.importorskip("openmm")
    pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "journals"))
    source = solute.copy()
    source.molecular_mechanics = msm.native.MolecularMechanics(
        forcefield="AMBER14", water_model="TIP3P"
    )
    result, receipt = msm.build.solvate(
        source,
        engine="OpenMM",
        water_model="TIP4P-EW",
        box_shape="cubic",
        clearance="0.5 nm",
        n_anions=0,
        n_cations=0,
        random_seed=13,
        return_recorda=True,
    )
    route = receipt.operations[0]["outputs"]["solvation"]
    assert route["requested_water_model"] == "TIP4P-EW"
    assert route["water_model"] == result.molecular_mechanics.water_model == "TIP3P"
    assert route["water_template"] == "tip3p"
    assert route["charge_source"] == "not_required"
    report = result.chemical_states._states[0]._preparation_history[-1]["report"]
    assert route["forcefield_files"] == report["solvation"]["forcefield"]
    water_atoms = msm.select(result, selection='group_type=="water"')
    assert len(water_atoms) == 3 * msm.get(result, n_waters=True) > 0


def test_pdbfixer_cannot_request_another_water_model(solute):
    pytest.importorskip("pdbfixer")
    with pytest.raises(ArgumentError, match="TIP3P"):
        msm.build.solvate(solute, engine="PDBFixer", water_model="TIP4P-EW")


def test_conflicting_stored_water_request_is_excluded_even_without_capture(solute):
    pytest.importorskip("pdbfixer")
    source = solute.copy()
    source.molecular_mechanics = msm.native.MolecularMechanics(water_model="TIP4P-EW")
    with pytest.warns(StructuralAttributeDropWarning, match="water_model"):
        result = msm.build.solvate(
            source, engine="PDBFixer", box_shape="cubic", clearance="0.5 nm"
        )
    assert result.molecular_mechanics.water_model is None
    assert source.molecular_mechanics.water_model == "TIP4P-EW"


@pytest.mark.parametrize(
    "engine,target",
    [
        ("OpenMM", "molsysmt.MolSys"),
        ("MolSysMT", "molsysmt.MolSys"),
        ("PDBFixer", "molsysmt.MolSys"),
        ("OpenMM", "openmm.Modeller"),
        ("OpenMM", "molsysmt.Topology"),
    ],
)
def test_solvent_transfer_accounts_for_both_sources_and_destination(
    engine, target, solute, tmp_path, monkeypatch
):
    if engine != "MolSysMT":
        pytest.importorskip(engine.lower())
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "journals"))
    source = solute.copy()
    n = source.get_n_atoms()
    source.molecular_mechanics = msm.native.MolecularMechanics(
        forcefield="CHARMM36", cutoff_distance=msm.pyunitwizard.quantity(9, "angstrom")
    )
    _prepare(source)
    settings = dict(
        forcefield="AMBER14",
        implicit_solvent="OBC2",
        rigid_water=False,
        partial_charge=np.zeros(n),
    )
    with pytest.warns(StructuralAttributeDropWarning) as warnings:
        output, receipt = msm.build.solvate(
            [source, settings],
            engine=engine,
            to_form=target,
            box_shape="cubic",
            clearance="0.5 nm",
            return_recorda=True,
        )
    (warning,) = warnings
    assert msm.get_form(output) == target
    assert msm.get(output, n_atoms=True) > n
    expected = {"atoms_ff", "particle_parameters", "parameter_sets", "implicit_solvent"}
    if target == "molsysmt.MolSys":
        _assert_removed(output)
        assert output.molecular_mechanics.forcefield == "AMBER14"
        assert output.molecular_mechanics.rigid_water is False
        assert output.molecular_mechanics.implicit_solvent is None
        assert msm.pyunitwizard.get_value(
            output.molecular_mechanics.cutoff_distance, to_unit="nm"
        ) == pytest.approx(0.9)
    else:
        expected.update({"forcefield", "cutoff_distance", "rigid_water"})
    assert all(name in str(warning.message) for name in expected)
    assert source.get_mechanical_parameters().n_particles == n + 1
    assert settings["implicit_solvent"] == "OBC2"
    journal = recorda.inspect_operation(receipt.journal_path, receipt.operation_id)
    parent = next(op for op in journal.operations if op["id"] == receipt.operation_id)
    facts = parent["outputs"]
    assert facts["mechanical_sources"]["forcefield"] == [0, 1]
    assert facts["mechanical_sources"]["atoms_ff"] == [1]
    assert facts["mechanical_sources"]["particle_parameters"] == [0]
    loss = facts["mechanical_inventory_drop"]
    assert set(loss["fields"]) == expected and loss["reason"] == "explicit_solvation"
    assert loss["n_source_atoms"] == n
    assert loss["n_output_atoms"] == msm.get(output, n_atoms=True)
    assert facts["solvation"]["to_form"] == target
    if engine == "OpenMM":
        assert facts["solvation"]["forcefield_files"] == [
            "amber14-all.xml",
            "amber14/tip3p.xml",
        ]


@pytest.mark.parametrize("engine", ["MolSysMT", "OpenMM", "PDBFixer"])
def test_solvation_preserves_separate_requests_on_matching_outputs(engine, solute):
    if engine != "MolSysMT":
        pytest.importorskip(engine.lower())
    source = solute.copy()
    source.molecular_mechanics = msm.native.MolecularMechanics(forcefield="AMBER14")
    settings = msm.convert(
        {"water_model": "TIP3P", "rigid_water": False, "implicit_solvent": "OBC2"},
        to_form="molsysmt.MolecularMechanicsDict",
        format_version="1.0",
    )
    with pytest.warns(
        StructuralAttributeDropWarning, match="implicit_solvent"
    ) as warnings:
        box, companion = msm.build.solvate(
            [source, settings], engine=engine, box_shape="cubic", clearance="0.5 nm"
        )
    assert len(warnings) == 1
    assert box.get_n_atoms() > source.get_n_atoms()
    assert box.molecular_mechanics.forcefield == "AMBER14"
    assert box.molecular_mechanics.water_model is None
    assert isinstance(companion, msm.MolecularMechanicsDict)
    assert msm.get(companion, water_model=True) == "TIP3P"
    assert msm.get(companion, rigid_water=True) is False
    assert not msm.has_attribute(companion, "implicit_solvent")
    assert not msm.has_attribute(companion, "forcefield")
    assert msm.get(settings, implicit_solvent=True) == "OBC2"


def test_openmm_foreign_output_reports_even_a_settings_only_loss(solute):
    pytest.importorskip("openmm")
    source = solute.copy()
    source.molecular_mechanics = msm.native.MolecularMechanics(forcefield="AMBER14")
    with pytest.warns(StructuralAttributeDropWarning, match="forcefield") as warnings:
        output = msm.build.solvate(
            source,
            engine="OpenMM",
            to_form="openmm.Modeller",
            box_shape="cubic",
            clearance="0.5 nm",
        )
    assert len(warnings) == 1
    assert output.topology.getNumAtoms() > source.get_n_atoms()
    assert source.molecular_mechanics.forcefield == "AMBER14"


def test_recorda_policy_keeps_solvation_outputs_private(solute, tmp_path):
    recorda = pytest.importorskip("recorda")
    source = solute.copy()
    source.molecular_mechanics = msm.native.MolecularMechanics(water_model="SPC/E")
    _prepare(source)
    policy = recorda.CapturePolicy(profiles=["molecular_preparation"], outputs=False)
    with recorda.session(
        "solvate", path=tmp_path / "solvate.jsonl", capture_policy=policy
    ):
        with pytest.warns(StructuralAttributeDropWarning, match="parameter_sets"):
            result, receipt = msm.build.solvate(
                source,
                engine="MolSysMT",
                water_model="SPC/E",
                box_shape="cubic",
                clearance="0.5 nm",
                random_seed=17,
                return_recorda=True,
            )
    assert receipt.operations[0]["outputs"] == {}
    assert result.molecular_mechanics.water_model == "SPC/E"
    _assert_removed(result)
