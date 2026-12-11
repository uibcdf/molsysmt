"""Guard the in-memory Simulation/PDBFixer bridge against PDB scratch I/O."""

from importlib import import_module

import pytest


@pytest.fixture
def simulation():
    mm = pytest.importorskip("openmm")
    pytest.importorskip("pdbfixer")
    from openmm import app, unit

    topology = app.Topology()
    group = topology.addResidue("UNK", topology.addChain())
    topology.addAtom("C", app.element.carbon, group)
    system = mm.System()
    system.addParticle(12 * unit.dalton)
    simulation = app.Simulation(
        topology,
        system,
        mm.VerletIntegrator(0.001 * unit.picosecond),
        mm.Platform.getPlatformByName("Reference"),
    )
    simulation.context.setPositions([[0.1, 0.2, 0.3]] * unit.nanometer)

    return simulation


@pytest.mark.parametrize("stage", ["capture", "construct", "success"])
def test_bridge_does_not_create_intermediates(simulation, monkeypatch, tmp_path, stage):
    import numpy as np
    from openmm import unit

    caller_file = tmp_path / "caller.pdb"
    caller_file.write_text("caller result\n")
    bridge = import_module("molsysmt.form.openmm_Simulation.to_pdbfixer_PDBFixer")
    writer = import_module("molsysmt.form.openmm_Simulation.to_file_pdb")
    reader = import_module("molsysmt.form.file_pdb.to_pdbfixer_PDBFixer")
    initializer = import_module("molsysmt.form.pdbfixer_PDBFixer._from_openmm")
    error = RuntimeError(stage)

    def refused(*args, **kwargs):
        pytest.fail("The live pose must never use a temporary PDB.")

    def fail(*args, **kwargs):
        raise error

    monkeypatch.setattr("tempfile.TemporaryDirectory", refused)
    monkeypatch.setattr("tempfile.tempdir", str(tmp_path))
    monkeypatch.setattr(writer, "to_file_pdb", refused)
    monkeypatch.setattr(reader, "to_pdbfixer_PDBFixer", refused)
    if stage == "capture":
        monkeypatch.setattr(simulation.context, "getState", fail)
    elif stage == "construct":
        monkeypatch.setattr(initializer, "from_owned_openmm", fail)
    if stage == "success":
        fixer = bridge.to_pdbfixer_PDBFixer(simulation)
        assert fixer.topology is not simulation.topology
        assert fixer.topology.getNumAtoms() == 1
        np.testing.assert_array_equal(
            fixer.positions.value_in_unit(unit.nanometer), [[0.1, 0.2, 0.3]]
        )
        fixer.findMissingResidues()
        assert fixer.missingResidues == {}
    else:
        with pytest.raises(RuntimeError) as caught:
            bridge.to_pdbfixer_PDBFixer(simulation)
        assert caught.value is error
    assert list(tmp_path.iterdir()) == [caller_file]
    assert caller_file.read_text() == "caller result\n"
