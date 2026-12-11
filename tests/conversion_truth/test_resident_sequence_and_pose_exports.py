"""Check the same atom and sequence evidence at both conversion boundaries."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt.form import _dict_modules, load_converter

EDGES = {
    ("mdtraj.Trajectory", target)
    for target in (
        "string:amino_acids_1",
        "string:amino_acids_3",
        "biopython.Seq",
        "biopython.SeqRecord",
        "pdbfixer.PDBFixer",
    )
} | {("openmm.Modeller", target) for target in ("openmm.System", "openmm.Simulation")}


@pytest.fixture
def pentamer():
    pytest.importorskip("openmm")
    return msm.convert(
        msm.systems["pentalanine"]["traj_pentalanine.h5msm"],
        to_form="molsysmt.MolSys",
        structure_indices=[0],
    )


def _export(source, target, item, public, selection, **kwargs):
    if public:
        return msm.convert(item, to_form=target, selection=selection, **kwargs)
    module = _dict_modules[source]
    return load_converter(module, module._convert_to[target])(
        item, atom_indices=selection, **kwargs
    )


@pytest.mark.parametrize("public", [True, False])
@pytest.mark.parametrize(
    "source,target", sorted(EDGES | {("mdtraj.Trajectory", "openmm.Modeller")})
)
def test_reversed_pentamer_against_source(pentamer, source, target, public):
    from openmm import unit

    if source.startswith("mdtraj"):
        pytest.importorskip("mdtraj")
    if target.startswith("biopython"):
        pytest.importorskip("Bio")
    if target.startswith("pdbfixer"):
        pytest.importorskip("pdbfixer")
    item = msm.convert(pentamer, to_form=source)
    options = {"platform": "Reference"} if target == "openmm.Simulation" else {}
    result = _export(source, target, item, public, list(range(61, -1, -1)), **options)
    if target.startswith("string:"):
        assert result == ("AAAAA" if target.endswith("1") else "AceAlaAlaAlaAlaAlaNme")
        return
    assert msm.get_form(result) == target
    if target.startswith("biopython"):
        assert str(getattr(result, "seq", result)) == "AAAAA"
        return
    if target == "openmm.System":
        assert result.getNumParticles() == 62
        assert result.getParticleMass(0).value_in_unit(unit.dalton) == pytest.approx(
            1.008
        )
        assert result.getParticleMass(1).value_in_unit(unit.dalton) == pytest.approx(
            12.01, abs=0.01
        )
        return
    if target == "openmm.Simulation":
        positions = result.context.getState(getPositions=True).getPositions(
            asNumpy=True
        )
        expected = item.positions.value_in_unit(unit.nanometer)
    else:
        positions = result.positions
        expected = item.xyz[0]
    assert [
        atom.name for atom in result.topology.atoms()
    ] == pentamer.topology.atoms.atom_name.tolist()
    np.testing.assert_array_equal(positions.value_in_unit(unit.nanometer), expected)


def test_explicit_legacy_modeller_options_reach_openmm(pentamer):
    import openmm
    from openmm import unit

    from molsysmt.form.openmm_Modeller.to_openmm_System import to_openmm_System

    item = msm.convert(pentamer, to_form="openmm.Modeller")
    result = to_openmm_System(
        item,
        non_bonded_method="CutoffNonPeriodic",
        non_bonded_cutoff="9 angstrom",
        hydrogen_mass="2 Da",
        remove_cm_motion=False,
    )
    assert result.getParticleMass(0).value_in_unit(unit.dalton) == pytest.approx(2.0)
    assert not any(isinstance(f, openmm.CMMotionRemover) for f in result.getForces())
    (nb,) = [f for f in result.getForces() if isinstance(f, openmm.NonbondedForce)]
    assert nb.getCutoffDistance().value_in_unit(unit.nanometer) == pytest.approx(0.9)


def test_sequence_subsets_distinguish_repeated_groups_and_order():
    pytest.importorskip("mdtraj")
    pytest.importorskip("Bio")
    peptide = msm.build.build_peptide("AceSerValGlyNme")
    traj = msm.convert(peptide, to_form="mdtraj.Trajectory")
    a, b, c = msm.select(peptide, selection='atom_name=="CA"')
    for target in (
        "string:amino_acids_1",
        "string:amino_acids_3",
        "biopython.Seq",
        "biopython.SeqRecord",
    ):
        result = msm.convert(traj, to_form=target, selection=[int(c), int(a), int(c)])
        assert str(getattr(result, "seq", result)) == (
            "SerGly" if target.endswith("3") else "SG"
        )


def test_native_hub_preserves_full_precision_and_source_order(
    pentamer, tmp_path, monkeypatch
):
    pytest.importorskip("mdtraj")
    pytest.importorskip("pdbfixer")
    pytest.importorskip("recorda")
    from openmm import unit

    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    trajectory = msm.convert(pentamer, to_form="mdtraj.Trajectory")
    native = msm.convert(trajectory, to_form="molsysmt.MolSys")
    selection = [12, 3, 0, 9, 7, 5]
    result, view = msm.convert(
        native, to_form="pdbfixer.PDBFixer", selection=selection, return_recorda=True
    )
    path = view.operations[0]["outputs"]["conversion_path"]
    assert path[-1]["pdbfixer_pose"]["positions"] == "native_positions"
    np.testing.assert_array_equal(
        result.positions.value_in_unit(unit.nanometer),
        trajectory.xyz[0, sorted(selection)],
    )
    result.positions[0] = np.zeros(3) * unit.nanometer
    np.testing.assert_array_equal(
        msm.pyunitwizard.get_value(native.structures.coordinates, to_unit="nm"),
        trajectory.xyz,
    )


@pytest.mark.parametrize("target", ["openmm.Modeller", "pdbfixer.PDBFixer"])
def test_single_pose_labels_through_both_routes(pentamer, target):
    pytest.importorskip("mdtraj")
    if target.startswith("pdbfixer"):
        pytest.importorskip("pdbfixer")
    trajectory = msm.convert(pentamer, to_form="mdtraj.Trajectory")
    for a in trajectory.topology.atoms:
        a.serial = 901 + 3 * a.index
    for chain in trajectory.topology.chains:
        chain.chain_id = chr(75 + chain.index)
    indices = [12, 0, 3, 7]
    direct = msm.convert(trajectory, to_form=target, selection=indices)
    native = msm.convert(trajectory, to_form="molsysmt.MolSys", selection=indices)
    options = {"pdb_chain_id": "chain_id"} if target.startswith("pdbfixer") else {}
    alternate = msm.convert(native, to_form=target, **options)
    for result in [direct, alternate]:
        assert [a.id for a in result.topology.atoms()] == [
            str(901 + 3 * i) for i in sorted(indices)
        ]
        assert [a.residue.chain.id for a in result.topology.atoms()] == [
            trajectory.topology.atom(i).residue.chain.chain_id for i in sorted(indices)
        ]
