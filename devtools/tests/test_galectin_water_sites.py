"""Reproduce #813 on a pinned trajectory subset using public MolSysMT operations."""

import hashlib
import os
from pathlib import Path

import numpy as np
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError

FILES = {
    "solvated_system.prmtop": "d508d0332104472d67fc4dba03800a46cf70bd48de47491a62426e66eeb156e5",
    "rest_thiolactose_combined_10frames.dcd": "323d61fa6c3aa3609060c4d5d4a02d714ecae549cadc704611b27401c9628f1e",
    "solvated_system.pdb": "aa98baf86da3473f863a182dc77a39c89f7fa5e3eca80400dc51282c942f8545",
    "thiolactose.sdf": "26efa3023784ad86a4ea5cd3d6dafe3750b345cc14fdcf9223c92ace4ab199cd",
}


def _ligand_map(pdb_xyz, sdf_xyz):
    # The PDB rounds the reference Cartesian positions to 0.001 angstrom.
    close = np.all(np.abs(sdf_xyz[:, None] - pdb_xyz[None, :]) <= 0.000050001, axis=2)
    if not (np.all(close.sum(axis=0) == 1) and np.all(close.sum(axis=1) == 1)):
        raise ValueError("Missing or ambiguous ligand correspondence.")
    return np.argmax(close, axis=1)


def test_reject_ambiguous_or_missing_reference_positions():
    xyz = np.eye(3)
    np.testing.assert_array_equal(_ligand_map(xyz, xyz[::-1]), [2, 1, 0])
    for bad in (xyz[[0, 0, 2]], xyz + 0.001):
        with pytest.raises(ValueError, match="correspondence"):
            _ligand_map(xyz, bad)


def _protein(source):
    names = msm.get(source, element="group", group_name=True)[:138]
    assert [i for i, name in enumerate(names) if name == "HIS"] == [45, 95, 104, 110]
    # Explicit test hypotheses anchored by the indexed HD1 or HE2 in each ring.
    for i in (45, 95, 104):
        names[i] = "HID"
    names[110] = "HIE"
    bundle, view = msm.physchem.get_peptide_chemical_template(
        names,
        n_terminal_state="ammonium",
        c_terminal_state="carboxylate",
        hydrogen_policy="explicit_atoms",
        return_recorda=True,
    )
    import recorda

    receipt = recorda.inspect_operation(view.journal_path, view.operation_id)
    details = receipt.operations[0]["outputs"]["peptide_template"]
    assert (
        details["graph_definition_sha256"] == bundle["template_provenance"]["checksum"]
    )
    assert details["n_atoms"] == 2230 and details["hydrogen_policy"] == "explicit_atoms"
    template = bundle["template"]

    def keys(item):
        return list(
            zip(
                *msm.get(
                    item,
                    element="atom",
                    group_index=True,
                    atom_name=True,
                    atom_type=True,
                ),
                strict=True,
            )
        )

    positions = {key: i for i, key in enumerate(keys(source)[:2230])}
    assert len(positions) == 2230
    # The charged N-terminal Pro has H and H2 in this reader, H3 and H2 in the template.
    positions[(0, "H3", "H")] = positions.pop((0, "H", "H"))
    mapped = [positions[key] for key in keys(template)]
    assert sorted(mapped) == list(range(2230))
    return template, mapped, bundle["template_provenance"]


def _ligand(source, pdb, sdf):
    template = msm.convert(
        sdf, to_form="molsysmt.MolSys", stereo_engine="rdkit", discard_properties=True
    )
    axis = list(range(2230, 2275))
    ref = msm.get(
        pdb,
        selection=axis,
        element="atom",
        atom_name=True,
        atom_type=True,
        coordinates=True,
        output_type="dictionary",
    )
    for key in ("atom_name", "atom_type"):
        assert ref[key] == msm.get(
            source, element="atom", selection=axis, **{key: True}
        )
    mapped = _ligand_map(
        ref["coordinates"].to("nm").magnitude[0],
        msm.get(template, coordinates=True).to("nm").magnitude[0],
    )
    np.testing.assert_array_equal(mapped, np.arange(45))
    assert msm.get(template, element="atom", atom_type=True) == ref["atom_type"]
    assert msm.get(template, element="bond", bond_order=True) == [1] * 46
    # This pinned SDF explicitly indexes every H. Declare the absent fields
    # only on this saturated ligand reference, never on the trajectory.
    msm.set(
        template,
        element="atom",
        atom_is_aromatic=[False] * 45,
        n_explicit_hydrogens=[0] * 45,
        n_implicit_hydrogens=[0] * 45,
        allows_implicit_hydrogens=[False] * 45,
    )
    msm.set(template, element="bond", bond_is_aromatic=[False] * 46)
    return (
        template,
        [axis[i] for i in mapped],
        dict(
            identity="thiolactose.sdf",
            version="2",
            source_uri="https://zenodo.org/records/20086271",
            checksum=FILES["thiolactose.sdf"],
            hydrogen_policy="explicit_atoms",
        ),
    )


def test_original_amber_water_constraints_and_recorda(tmp_path, monkeypatch):
    """Reproduce #814 without coordinates, simulation or an engine Context."""
    root = os.getenv("MOLSYS_GALECTIN_INPUTS")
    if not root:
        pytest.skip(
            "Set MOLSYS_GALECTIN_INPUTS to the original galectin-3 input directory."
        )
    mm = pytest.importorskip("openmm")
    app = pytest.importorskip("openmm.app")
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    path = Path(root) / "solvated_system.prmtop"
    assert hashlib.sha256(path.read_bytes()).hexdigest() == FILES[path.name]
    reader = app.AmberPrmtopFile(str(path))
    measurements = []
    for rigid in (True, False):
        system = reader.createSystem(
            nonbondedMethod=app.PME,
            nonbondedCutoff=1 * mm.unit.nanometer,
            constraints=app.HBonds,
            rigidWater=rigid,
            ewaldErrorTolerance=0.0005,
        )
        report, view = msm.third_party.openmm.get_water_constraints(
            system,
            reader.topology,
            constraints="hbonds",
            rigid_water=rigid,
            return_recorda=True,
        )
        result = report["effective"]
        assert report["status"] == "evaluated"
        assert result["n_constraints"] == 15472
        assert result["n_particles"] == 23767
        assert result["n_water_constraints"] == 14328
        assert result["distance_counts"] == {"two_oh": 7164}
        assert result["angle_counts"] == {"harmonic": 7164}
        assert report["groups"][0]["ohh_particle_indices"] == [2275, 2276, 2277]
        for row in report["groups"]:
            assert row["oh_nm"] == pytest.approx([0.09572, 0.09572])
            assert row["hh_nm"] is None
            (term,) = row["harmonic_angles"]
            assert term["angle_rad"] == pytest.approx(1.82421813)
            assert term["k_kj_mol_rad2"] == pytest.approx(836.8)
        saved = recorda.inspect_operation(
            view.journal_path, view.operation_id
        ).operations[0]["outputs"]["water_constraints"]
        assert saved["requested"] == {"constraints": "hbonds", "rigid_water": rigid}
        assert saved["effective"] == result
        assert saved["groups_sha256"] == report["groups_sha256"]
        assert len(saved["examples"]) == 1 and "groups" not in saved
        measurements.append(report["groups_sha256"])
    assert measurements[0] == measurements[1]


def test_mapped_explicit_waters_across_ten_structures(tmp_path):
    root = os.getenv("MOLSYS_GALECTIN_INPUTS")
    if not root:
        pytest.skip("Set MOLSYS_GALECTIN_INPUTS to the four original files for #813.")
    for name, expected in FILES.items():
        assert hashlib.sha256((Path(root) / name).read_bytes()).hexdigest() == expected
    prmtop, dcd, pdb, sdf = [str(Path(root) / name) for name in FILES]
    recorda = pytest.importorskip("recorda")
    journal = tmp_path / "galectin.jsonl"
    with recorda.session("galectin_input", path=journal):
        raw, view = msm.convert(
            [prmtop, dcd], to_form="molsysmt.MolSys", return_recorda=True
        )
    receipt = recorda.inspect_operation(journal, view.operation_id)
    legs = receipt.operations[0]["outputs"]["conversion_path"]
    assert any(
        leg.get("amber_molecule_partition", {}).get("n_declared_molecules") == 7166
        for leg in legs
    )
    assert msm.select(raw, 'molecule_type=="protein"') == list(range(2230))
    assert msm.select(raw, 'group_name=="UNK"') == list(range(2230, 2275))
    assert msm.get(raw, n_structures=True) == 10
    # Closed components only. Make the second water nonconsecutive on purpose.
    axis = list(range(2278)) + [23764, 23765, 23766]
    source = msm.extract(raw, selection=axis)
    with pytest.raises(StructuralInconsistencyError, match="formal_charge"):
        msm.physchem.get_water_sites(source, structure_indices=0)
    with recorda.session("galectin_protein", path=tmp_path / "template.jsonl"):
        protein = _protein(source)
    ligand = _ligand(source, pdb, sdf)
    smiles = "O([H])[H]"
    water = msm.convert("smiles:" + smiles, to_form="molsysmt.MolSys")
    provenance = dict(
        identity="neutral indexed water",
        version="1",
        source_uri="smiles:" + smiles,
        checksum=hashlib.sha256(smiles.encode()).hexdigest(),
        hydrogen_policy="explicit_atoms",
    )

    def options(template, mapped, provenance):
        return dict(
            template=template,
            selection=sorted(mapped),
            atom_correspondence=list(enumerate(mapped)),
            template_provenance=provenance,
            connectivity_policy="require_same_graph",
        )

    # Exchanging the first two C atoms changes the edge map. A duplicate
    # cannot be accepted even if all elements still match.
    bad = options(*ligand)
    bad["atom_correspondence"][:2] = [(0, 2231), (1, 2230)]
    with pytest.raises(StructuralInconsistencyError):
        msm.physchem.apply_chemical_template(source, **bad)
    bad["atom_correspondence"][:2] = [(0, 2230), (1, 2230)]
    with pytest.raises(ArgumentError):
        msm.physchem.apply_chemical_template(source, **bad)

    result = source
    for reference in (
        protein,
        ligand,
        (water, [2275, 2276, 2277], provenance),
        (water, [2278, 2279, 2280], provenance),
    ):
        application = msm.physchem.apply_chemical_template(
            result, **options(*reference)
        )
        assert application["report"]["status"] == "applied"
        result = application["molecular_system"]
    output = tmp_path / "mapped.h5msm"
    msm.h5msm.write(result, output)
    assert (
        msm.physchem.get_chemical_readiness(source, structure_indices=0)["fields"][
            "formal_charge"
        ]["status"]
        == "missing"
    )
    for item in (result, msm.h5msm.read(output)):
        history = item.chemical_states.get_preparation_history()
        assert [step["report"]["status"] for step in history] == ["applied"] * 4
        sites = msm.physchem.get_water_sites(item, chemical_state="structure")
        assert np.asarray(axis)[sites["water_atom_indices"]].tolist() == [
            [2275, 2276, 2277],
            [23764, 23765, 23766],
        ]
        assert msm.get(item, structure_chemical_state_index=True) == [0] * 10
        assert msm.get(item, element="atom", atom_id=True) == msm.get(
            raw, element="atom", selection=axis, atom_id=True
        )
        assert msm.get(item, bonded_atom_pairs=True) == msm.get(
            source, bonded_atom_pairs=True
        )
        np.testing.assert_array_equal(
            msm.get(item, coordinates=True).to("nm").magnitude,
            msm.get(raw, coordinates=True).to("nm").magnitude[:, axis],
        )
        np.testing.assert_array_equal(
            msm.get(item, box=True).to("nm").magnitude,
            msm.get(raw, box=True).to("nm").magnitude,
        )
