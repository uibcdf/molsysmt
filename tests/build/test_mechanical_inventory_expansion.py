"""Check atom-changing edits against working and saved mechanical inventories."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import (
    StructuralAttributeDropWarning,
    StructuralInconsistencyError,
)
from tests.build.add_missing_heavy_atoms.test_domain_preservation import (
    incomplete_serine,
)
from tests.build.add_terminal_atoms.test_add_terminal_atoms import system

q = msm.pyunitwizard.quantity


def _prepare(source, mode="both"):
    n = source.get_n_atoms()
    # Put an extra charged particle before the first atom.
    table = dict(
        atom_to_particle=np.arange(1, n + 1),
        mass=q(np.r_[0.0, np.ones(n)], "Da"),
        charge=q(np.r_[-0.25, 0.25, np.zeros(n - 1)], "elementary_charge"),
        sigma=q(np.zeros(n + 1), "nm"),
        epsilon=q(np.zeros(n + 1), "kJ/mol"),
    )
    msm.set(source, particle_parameters=table)
    if mode != "working":
        source.save_mechanical_parameters()
    if mode == "saved":
        msm.set(source, particle_parameters=None)


def _attach(source, **kwargs):
    return msm.build.add_terminal_atoms(
        source,
        [dict(parent_atom_index=1, atom_type="H")],
        q([[[0.14, 0.1, 0]], [[0.14, 0.1, 1]]], "nm"),
        **kwargs,
    )


def _assert_removed(output):
    mechanics = output.molecular_mechanics
    assert mechanics.n_particles is None and mechanics.n_parameter_sets == 0
    assert mechanics.atoms_ff is None
    assert mechanics.partial_charge_assignment is mechanics.atom_type_assignment is None
    assert not hasattr(output.structures, "particle_parameters")
    assert not hasattr(output.structures, "parameter_sets")


def _peptide(*, missing_cb=False):
    selection = 'atom_type != "H"'
    if missing_cb:
        selection += ' and atom_name != "CB"'
    source = msm.extract(
        msm.build.build_peptide("AlaValPro", engine="MolSysMT"), selection=selection
    )
    source.molecular_mechanics = msm.native.MolecularMechanics(
        forcefield="AMBER14", rigid_water=False, cutoff_distance=q(9.0, "angstrom")
    )
    return source


@pytest.mark.parametrize(
    "operation,engine,kwargs,mode",
    [
        ("add_missing_hydrogens", "OpenMM", {"random_seed": 17}, "both"),
        ("add_missing_hydrogens", "PDBFixer", {}, "working"),
        ("add_missing_heavy_atoms", "PDBFixer", {}, "saved"),
        (
            "add_missing_terminal_cappings",
            "PDBFixer",
            {"N_terminal": "ACE", "C_terminal": "NME"},
            "both",
        ),
        ("mutate", "PDBFixer", {"mutations": {1: "GLY"}}, "both"),
    ],
)
def test_external_rebuild_reports_source_fields_and_preserves_requests(
    operation, engine, kwargs, mode, tmp_path, monkeypatch
):
    pytest.importorskip("openmm")
    if engine == "PDBFixer":
        pytest.importorskip("pdbfixer")
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "journals"))
    source = _peptide(missing_cb=operation == "add_missing_heavy_atoms")
    n = source.get_n_atoms()
    expected = set()
    if mode == "both":
        source.molecular_mechanics.partial_charge = np.linspace(-0.1, 0.1, n)
        expected.add("atoms_ff")
    _prepare(source, mode)
    if mode != "saved":
        expected.add("particle_parameters")
    if mode != "working":
        expected.add("parameter_sets")
    with pytest.warns(StructuralAttributeDropWarning) as warnings:
        output, receipt = getattr(msm.build, operation)(
            source, engine=engine, return_recorda=True, **kwargs
        )
    (warning,) = warnings
    assert all(field in str(warning.message) for field in expected)
    assert "strict" not in str(warning.message)
    assert output.get_n_atoms() != n
    _assert_removed(output)
    assert output.molecular_mechanics.forcefield == "AMBER14"
    assert output.molecular_mechanics.rigid_water is False
    assert msm.pyunitwizard.get_value(
        output.molecular_mechanics.cutoff_distance, to_unit="nm"
    ) == pytest.approx(0.9)
    output.molecular_mechanics.forcefield = "CHARMM36"
    assert source.molecular_mechanics.forcefield == "AMBER14"
    assert source.molecular_mechanics.n_particles == (
        None if mode == "saved" else n + 1
    )
    if mode != "working":
        assert source.get_mechanical_parameters().n_particles == n + 1
    journal = recorda.inspect_operation(receipt.journal_path, receipt.operation_id)
    (parent,) = (op for op in journal.operations if op["id"] == receipt.operation_id)
    assert parent["name"] == f"molsysmt.build.{operation}"
    facts = parent["outputs"]["mechanical_inventory_drop"]
    assert set(facts["fields"]) == expected
    assert facts["engine"] == engine and facts["reason"] == "external_topology_rebuild"
    assert (
        facts["n_source_atoms"] == n and facts["n_output_atoms"] == output.get_n_atoms()
    )
    assert facts["n_particles"] == (None if mode == "saved" else n + 1)
    assert facts["n_parameter_sets"] == int(mode != "working")


def test_openmm_rebuilding_the_same_atom_count_is_not_a_native_copy(tmp_path):
    pytest.importorskip("openmm")
    source = msm.build.add_missing_hydrogens(_peptide(), random_seed=17)
    source.molecular_mechanics.forcefield = "AMBER14"
    _prepare(source)
    with pytest.warns(StructuralAttributeDropWarning, match="particle_parameters"):
        addition = msm.build.add_missing_hydrogens(
            source, random_seed=17, return_report=True
        )
    output, report = addition["molecular_system"], addition["report"]
    assert report["generated_output_atom_indices"].size == 0
    assert set(report["dropped_mechanical_attributes"]) == {
        "particle_parameters",
        "parameter_sets",
    }
    path = tmp_path / "rebuilt.h5msm"
    msm.h5msm.write(output, path)
    for item in (output, msm.h5msm.read(path)):
        _assert_removed(item)
        assert item.molecular_mechanics.forcefield == "AMBER14"
    # Projecting zero additions onto the original graph really is a copy.
    copied = msm.build.apply_hydrogen_addition(
        source, addition, attribute_policy="strict"
    )
    assert copied.get_mechanical_parameters().n_particles == source.get_n_atoms() + 1
    assert copied.molecular_mechanics.n_particles == source.get_n_atoms() + 1


@pytest.mark.parametrize(
    "operation,kwargs",
    [
        ("mutate", {"mutations": {}}),
        ("add_missing_terminal_cappings", {"selection": []}),
    ],
)
def test_empty_pdbfixer_request_skips_the_rebuild(operation, kwargs):
    import warnings

    pytest.importorskip("pdbfixer")
    source = _peptide()
    _prepare(source)
    with warnings.catch_warnings():
        warnings.simplefilter("error", StructuralAttributeDropWarning)
        output = getattr(msm.build, operation)(source, engine="PDBFixer", **kwargs)
    assert output is not source
    assert output.get_mechanical_parameters().n_particles == source.get_n_atoms() + 1
    assert output.molecular_mechanics.n_particles == source.get_n_atoms() + 1


def test_openmm_requests_alone_survive_without_a_loss_warning():
    import warnings

    pytest.importorskip("openmm")
    source = _peptide()
    with warnings.catch_warnings():
        warnings.simplefilter("error", StructuralAttributeDropWarning)
        addition = msm.build.add_missing_hydrogens(
            source, random_seed=17, return_report=True
        )
    assert addition["report"]["dropped_mechanical_attributes"] == []
    assert addition["molecular_system"].molecular_mechanics.forcefield == "AMBER14"


@pytest.mark.parametrize(
    "operation,engine,kwargs,kind,reverse",
    [
        ("add_missing_hydrogens", "OpenMM", {"random_seed": 17}, "typed", False),
        ("add_missing_heavy_atoms", "PDBFixer", {}, "native", True),
        (
            "add_missing_terminal_cappings",
            "PDBFixer",
            {"N_terminal": "ACE", "C_terminal": "NME"},
            "flat",
            False,
        ),
        ("mutate", "PDBFixer", {"mutations": {1: "GLY"}}, "typed", True),
    ],
)
def test_external_rebuild_keeps_requests_on_their_own_inputs(
    operation, engine, kwargs, kind, reverse, tmp_path, monkeypatch
):
    pytest.importorskip("openmm")
    if engine == "PDBFixer":
        pytest.importorskip("pdbfixer")
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path / "journals"))
    source = _peptide(missing_cb=operation == "add_missing_heavy_atoms")
    n = source.get_n_atoms()
    _prepare(source)
    companion = source.molecular_mechanics
    companion.forcefield = "CHARMM36"
    source.molecular_mechanics = msm.native.MolecularMechanics(
        forcefield="AMBER14", partial_charge=np.linspace(-0.1, 0.1, n)
    )
    if kind == "typed":
        companion = msm.convert(
            companion, to_form="molsysmt.MolecularMechanicsDict", format_version="1.0"
        )
    elif kind == "flat":
        companion = {"forcefield": "CHARMM36", "rigid_water": False}
        _prepare(source)
    inputs = [companion, source] if reverse else [source, companion]
    with pytest.warns(StructuralAttributeDropWarning) as warnings:
        output, receipt = getattr(msm.build, operation)(
            inputs, engine=engine, return_recorda=True, **kwargs
        )
    (warning,) = warnings
    expected = {"atoms_ff", "particle_parameters", "parameter_sets"}
    assert all(name in str(warning.message) for name in expected)
    repaired, settings = output[::-1] if reverse else output
    assert repaired.get_n_atoms() != n
    assert type(settings) is type(companion)
    assert repaired.molecular_mechanics.forcefield == "AMBER14"
    assert msm.get(settings, forcefield=True) == "CHARMM36"
    assert msm.get(settings, rigid_water=True) is False
    assert msm.get(output, forcefield=True) == ("AMBER14" if reverse else "CHARMM36")
    _assert_removed(repaired)
    assert not msm.has_attribute(settings, "particle_parameters")
    if kind != "flat":
        assert msm.get(settings, n_parameter_sets=True) == 0
        assert msm.get(companion, n_parameter_sets=True) == 1
        assert msm.get(companion, n_particles=True) == n + 1
    msm.set(settings, forcefield="AMBER14")
    assert msm.get(companion, forcefield=True) == "CHARMM36"
    assert source.molecular_mechanics.partial_charge.size == n
    journal = recorda.inspect_operation(receipt.journal_path, receipt.operation_id)
    parent = next(op for op in journal.operations if op["id"] == receipt.operation_id)
    facts = parent["outputs"]
    assert facts["mechanical_sources"]["forcefield"] == [0, 1]
    assert facts["mechanical_sources"]["atoms_ff"] == [int(reverse)]
    owner = int(reverse) if kind == "flat" else int(not reverse)
    assert facts["mechanical_sources"]["parameter_sets"] == [owner]
    loss = facts["mechanical_inventory_drop"]
    assert set(loss["fields"]) == expected
    assert loss["n_particles"] == n + 1 and loss["n_parameter_sets"] == 1
    assert (
        loss["n_source_atoms"] == n and loss["n_output_atoms"] == repaired.get_n_atoms()
    )


@pytest.mark.parametrize(
    "mode,expected",
    [
        ("working", {"particle_parameters"}),
        ("saved", {"parameter_sets"}),
        ("both", {"particle_parameters", "parameter_sets"}),
    ],
)
def test_terminal_attachment_rejects_or_reports_each_inventory(mode, expected):
    source = system()
    _prepare(source, mode)
    with pytest.raises(
        StructuralInconsistencyError, match="particle_parameters|parameter_sets"
    ):
        _attach(source, attribute_policy="strict")
    with pytest.warns(StructuralAttributeDropWarning) as warnings:
        added = _attach(source)
    assert set(added["report"]["dropped_attributes"]) == expected
    assert all(any(name in str(w.message) for w in warnings) for name in expected)
    _assert_removed(added["molecular_system"])
    assert source.get_n_atoms() == 2
    assert source.molecular_mechanics.n_particles == (None if mode == "saved" else 3)
    assert source.molecular_mechanics.n_parameter_sets == int(mode != "working")
    if mode != "working":
        assert source.get_mechanical_parameters().n_particles == 3


def test_attachment_keeps_requests_and_persists_actual_losses(tmp_path):
    source = system()
    source.molecular_mechanics.forcefield = "AMBER14"
    source.molecular_mechanics.partial_charge = [0.1, -0.1]
    _prepare(source)
    same = msm.build.add_terminal_atoms(
        source, [], q(np.zeros((2, 0, 3)), "nm"), attribute_policy="strict"
    )
    assert same["report"]["dropped_attributes"] == []
    copy = same["molecular_system"]
    assert copy.molecular_mechanics.n_particles == 3
    assert copy.get_mechanical_parameters().n_particles == 3
    with pytest.warns(StructuralAttributeDropWarning):
        result = _attach(source)
    output = result["molecular_system"]
    _assert_removed(output)
    path = tmp_path / "expanded.h5msm"
    msm.h5msm.write(output, path)
    for model in (output, msm.h5msm.read(path)):
        assert model.molecular_mechanics.forcefield == "AMBER14"
        _assert_removed(model)
        last = model.chemical_states.get_preparation_history()[-1]["report"]
        assert set(last["dropped_attributes"]) == {
            "particle_parameters",
            "parameter_sets",
            "atoms_ff",
        }
    assert source.get_mechanical_parameters().partial_charge.tolist() == [0.1, -0.1]


@pytest.mark.parametrize("operation", ["heavy", "caps"])
def test_native_repair_checks_particle_only_inputs_before_expansion(operation):
    source = incomplete_serine(missing_og=operation == "heavy")
    source.molecular_mechanics = msm.native.MolecularMechanics()
    _prepare(source)

    def repair(policy):
        opts = dict(attribute_policy=policy, return_report=True, engine="MolSysMT")
        if operation == "heavy":
            return msm.build.add_missing_heavy_atoms(source, **opts)
        return msm.build.add_missing_terminal_cappings(
            source, N_terminal="ACE", C_terminal="NME", **opts
        )

    with pytest.raises(StructuralInconsistencyError, match="particle_parameters"):
        repair("strict")
    with pytest.warns(StructuralAttributeDropWarning, match="parameter_sets"):
        result = repair("intersection")
    assert set(result["report"]["dropped_attributes"]) == {
        "particle_parameters",
        "parameter_sets",
    }
    _assert_removed(result["molecular_system"])
    assert source.get_mechanical_parameters().n_particles == source.get_n_atoms() + 1


def test_fixed_state_hydrogen_addition_records_actual_inventory_loss(
    tmp_path, monkeypatch
):
    recorda = pytest.importorskip("recorda")
    pytest.importorskip("rdkit")
    from tests.build.add_missing_hydrogens.test_fixed_state import hydrogenate, prepared

    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    source = prepared("C", [[0, 0, 0]])
    _prepare(source)
    with pytest.raises(StructuralInconsistencyError, match="particle_parameters"):
        hydrogenate(source, attribute_policy="strict")
    with pytest.warns(StructuralAttributeDropWarning, match="parameter_sets"):
        result, receipt = hydrogenate(source, return_recorda=True)
    assert result["report"]["n_added_hydrogens"] == 4
    assert {"particle_parameters", "parameter_sets"} <= set(
        result["report"]["dropped_attributes"]
    )
    _assert_removed(result["molecular_system"])
    journal = recorda.inspect_operation(receipt.journal_path, receipt.operation_id)
    (operation,) = (op for op in journal.operations if op["id"] == receipt.operation_id)
    assert operation["name"] == "molsysmt.build.add_missing_hydrogens"
    drop = operation["outputs"]["mechanical_inventory_drop"]
    assert set(drop["fields"]) == {"particle_parameters", "parameter_sets"}
    assert drop["n_particles"] == 2 and drop["n_parameter_sets"] == 1
    assert source.get_mechanical_parameters().n_particles == 2


@pytest.mark.parametrize("mode", ["working", "saved"])
def test_charge_aggregation_rejects_complete_models(mode):
    from tests.build.test_merge_nonpolar_hydrogens import declared_methanol, merge

    source = declared_methanol()
    _prepare(source, mode)
    with pytest.raises(StructuralInconsistencyError, match="force-field parameters"):
        merge(source)
    assert source.get_n_atoms() == 6
    model = (
        source.get_mechanical_parameters()
        if mode == "saved"
        else source.molecular_mechanics
    )
    assert model.n_particles == 7


def test_restoring_hydrogens_does_not_restore_previous_parameter_assignments():
    pytest.importorskip("rdkit")
    from tests.build.add_missing_hydrogens.test_fixed_state import hydrogenate
    from tests.build.test_assign_autodock_atom_types import assign, prepared
    from tests.build.test_merge_nonpolar_hydrogens import merge

    source = prepared("CO")
    source.structures.coordinates = q(
        [
            [
                [0.0, 0.0, 0.0],
                [0.14, 0.0, 0.0],
                [-0.035, 0.10, 0.0],
                [-0.035, -0.05, 0.09],
                [-0.035, -0.05, -0.09],
                [0.175, 0.09, 0.0],
            ]
        ],
        "nm",
    )
    typed = msm.build.assign_partial_charges(assign(source), method="gasteiger_marsili")
    reduced = merge(typed)
    assert reduced.get_n_atoms() == 3
    _prepare(reduced)
    with pytest.warns(
        StructuralAttributeDropWarning, match="partial_charge_assignment"
    ):
        restored = hydrogenate(reduced)
    assert restored["molecular_system"].get_n_atoms() == source.get_n_atoms() == 6
    assert set(restored["report"]["dropped_attributes"]) == {
        "atoms_ff",
        "partial_charge_assignment",
        "atom_type_assignment",
        "particle_parameters",
        "parameter_sets",
    }
    _assert_removed(restored["molecular_system"])
    saved = reduced.get_mechanical_parameters()
    assert saved.partial_charge_assignment["status"] == "derived"
    assert saved.atom_type_assignment["status"] == "derived"
