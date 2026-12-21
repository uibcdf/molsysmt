"""Compare the GROMACS round trip of BindingMT's pinned solvated 181L control."""

import argparse
import json
from hashlib import file_digest, sha256
from pathlib import Path
from time import perf_counter

import numpy as np

from devtools.scripts.replay_gromacs_pme_cpu_20261220 import _mdp

_RECEIPT = "mmgbsa-terminal-controls-20261214"
_MANIFEST = "7d1d25ece7eb0af2983eb5e086cfc001e545ded97b8716803a83bfabf87bf31a"
_SYSTEM = "9d8b70edb05453bb6937527f0048965d87f3af36df786574bbb5b135a95dac50"


def _digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def _input_paths(root, code="181L"):
    receipt = root / _RECEIPT
    manifest = receipt / "SHA256SUMS"
    assert _digest(manifest) == _MANIFEST
    hashes = dict(
        (filename, digest)
        for digest, filename in (
            line.split(maxsplit=1) for line in manifest.read_text().splitlines()
        )
    )
    inputs = [
        f"hydrogen/full/{code}/hydrogens.h5msm",
        f"parents/{code}/preparation.json",
        f"parents/{code}/complex.prmtop",
    ]
    for name in inputs:
        assert _digest(receipt / name) == hashes[name]
    return [receipt / name for name in inputs]


def _particle_table(system, topology, expected_system_sha256=_SYSTEM):
    """Read the portable terms without changing the supplied PME System."""
    import openmm as mm
    import parmed

    from molsysmt.third_party.openmm._particle_transfer import read_table

    xml = mm.XmlSerializer.serialize(system)
    assert sha256(xml.encode()).hexdigest() == expected_system_sha256
    detached = mm.XmlSerializer.deserialize(xml)
    (nonbonded,) = (
        force for force in detached.getForces() if isinstance(force, mm.NonbondedForce)
    )
    assert nonbonded.getNonbondedMethod() == mm.NonbondedForce.PME
    nonbonded.setNonbondedMethod(mm.NonbondedForce.NoCutoff)
    for index in reversed(range(detached.getNumForces())):
        force = detached.getForce(index)
        if isinstance(force, mm.CMMotionRemover):
            detached.removeForce(index)
        else:
            # The imported GROMACS model represents the sum of OpenMM force groups.
            force.setForceGroup(0)
    table, _ = read_table(detached, np.arange(detached.getNumParticles()))
    amber = parmed.load_file(str(topology))
    raw = np.asarray(
        amber.parm_data["DIHEDRALS_INC_HYDROGEN"]
        + amber.parm_data["DIHEDRALS_WITHOUT_HYDROGEN"],
        dtype=np.int64,
    ).reshape(-1, 5)
    torsions = table["periodic_torsions"]
    np.testing.assert_array_equal(torsions["particle_indices"], np.abs(raw[:, :4]) // 3)
    torsions["kind"] = np.where(raw[:, 3] < 0, "improper", "proper")
    return table


def _compare_terms(puw, actual, source, mapping):
    pairs, expected = (table["exceptions"] for table in (actual, source))
    a = np.sort(mapping[pairs["particle_pairs"]], axis=1)
    b = np.sort(expected["particle_pairs"], axis=1)
    first = np.lexsort(a.T[::-1])
    second = np.lexsort(b.T[::-1])
    np.testing.assert_array_equal(a[first], b[second])
    for name, unit in (
        ("charge_product", "elementary_charge**2"),
        ("epsilon", "kJ/mol"),
        ("sigma", "nm"),
    ):
        measured = puw.get_value(pairs[name], to_unit=unit)[first]
        wanted = puw.get_value(expected[name], to_unit=unit)[second]
        if name == "sigma":
            active = puw.get_value(expected["epsilon"], to_unit="kJ/mol")[second] != 0.0
            measured, wanted = measured[active], wanted[active]
        np.testing.assert_allclose(measured, wanted, rtol=4e-13, atol=0)

    a, b = (table["periodic_torsions"] for table in (actual, source))
    amplitudes = np.asarray(puw.get_value(b["amplitude"], to_unit="kJ/mol"))
    active = amplitudes != 0.0

    def ordered_rows(table, quads, retained):
        quads = quads[retained]
        period, kind = (
            np.asarray(table[field])[retained] for field in ("periodicity", "kind")
        )
        phase = np.asarray(puw.get_value(table["phase"], to_unit="radian"))[retained]
        amplitude = np.asarray(puw.get_value(table["amplitude"], to_unit="kJ/mol"))[
            retained
        ]
        sort = np.lexsort((amplitude, phase, kind, period, *quads.T[::-1]))
        return quads[sort], period[sort], kind[sort], phase[sort], amplitude[sort]

    measured = ordered_rows(a, mapping[a["particle_indices"]], slice(None))
    wanted = ordered_rows(b, b["particle_indices"], active)
    for first, second in zip(measured[:3], wanted[:3], strict=True):
        np.testing.assert_array_equal(first, second)
    np.testing.assert_allclose(measured[3], wanted[3], atol=2e-14, rtol=4e-13)
    np.testing.assert_allclose(measured[4], wanted[4], atol=0, rtol=4e-13)
    return int((~active).sum())


def main():
    import molsysmt as msm

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bindingmt-data", required=True, type=Path)
    parser.add_argument("--gmx", required=True, type=Path)
    parser.add_argument("--workdir", required=True, type=Path)
    options = parser.parse_args()
    work = options.workdir
    work.mkdir(exist_ok=False)
    timings = {}
    tick = perf_counter()

    def checkpoint(name):
        nonlocal tick
        now = perf_counter()
        timings[name] = now - tick
        tick = now

    source, preparation, prmtop = _input_paths(options.bindingmt_data)
    carrier = msm.h5msm.read(source)
    amber = msm.third_party.openmm.amber
    maps = json.loads(preparation.read_text())["atom_maps"]
    dry = amber.import_amber_model(
        carrier, prmtop, maps["complex"], structure_indices=[0]
    )
    wet = amber.build_solvated_amber_model(carrier, dry, random_seed=732, n_anions=9)
    source_system = wet["molecular_system"]
    table = _particle_table(wet["system"], prmtop)
    checkpoint("prepare_openmm_input")
    mdp = work / "replay.mdp"
    parameters = _mdp(80).replace("DispCorr = no", "DispCorr = EnerPres")
    mdp.write_text(parameters + "continuation = yes\nld-seed = 732\n")
    gromacs = msm.third_party.gromacs
    original = work / "source.tpr"
    prepared = gromacs.prepare_tpr(
        source_system, original, mdp, table, executable=options.gmx
    )
    checkpoint("compile_source_tpr")

    imported = gromacs.import_tpr_parameters(original)
    readback = imported["report"]
    assert readback["n_particles"] == 38364
    assert readback["n_molecule_occurrences"] == 11913
    assert readback["n_settle_terms"] == 11902
    assert readback["n_distance_constraints"] == 37043
    atom_indices = prepared["atom_map"]["output_to_source_atom_indices"]
    molsys = imported["molecular_system"]
    puw = msm.pyunitwizard
    values = msm.get(molsys, particle_parameters=True)
    for key, unit in (
        ("mass", "Da"),
        ("charge", "elementary_charge"),
        ("epsilon", "kJ/mol"),
    ):
        np.testing.assert_allclose(
            puw.get_value(values[key], to_unit=unit),
            puw.get_value(table[key], to_unit=unit)[atom_indices],
            rtol=4e-13,
            atol=0,
        )
    zero_torsions = _compare_terms(puw, values, table, atom_indices)
    pair = np.sort(
        atom_indices[values["distance_constraints"]["particle_indices"]], axis=1
    )
    source_pair = np.sort(table["distance_constraints"]["particle_indices"], axis=1)
    order = np.lexsort(pair.T[::-1])
    expected = np.lexsort(source_pair.T[::-1])
    np.testing.assert_array_equal(pair[order], source_pair[expected])
    np.testing.assert_array_equal(
        puw.get_value(values["distance_constraints"]["distance"], to_unit="nm")[order],
        puw.get_value(table["distance_constraints"]["distance"], to_unit="nm")[
            expected
        ],
    )
    checkpoint("import_and_check_tpr")
    h5msm = work / "compiled.h5msm"
    msm.convert(molsys, to_form=h5msm)
    reopened = msm.convert(h5msm)
    checkpoint("h5msm_write_reopen")
    rebuilt = work / "recompiled.tpr"
    result = gromacs.prepare_tpr(
        reopened,
        rebuilt,
        mdp,
        msm.get(reopened, particle_parameters=True),
        executable=options.gmx,
    )
    assert (
        result["report"]["topology_export"]["particle_parameters_sha256"]
        == readback["particle_parameters_sha256"]
    )
    compiled_keys = (
        "pbc",
        "coulombtype",
        "fourier-nx",
        "fourier-ny",
        "fourier-nz",
        "pme-order",
        "rcoulomb",
        "rvdw",
        "dispcorr",
        "rlist",
        "ld-seed",
        "ewald-rtol",
    )
    initial_settings, rebuilt_settings = (
        model["report"]["effective_settings"] for model in (prepared, result)
    )
    inspected_settings = {key: initial_settings[key] for key in compiled_keys}
    assert inspected_settings == {key: rebuilt_settings[key] for key in compiled_keys}
    checkpoint("recompile_h5msm")
    before = gromacs.evaluate_tpr(original, executable=options.gmx)
    after = gromacs.evaluate_tpr(rebuilt, executable=options.gmx)
    checkpoint("evaluate_both_tprs")
    order = result["atom_map"]["output_to_source_atom_indices"]
    energy = [
        float(puw.get_value(item["potential_energy"], to_unit="kJ/mol"))
        for item in (before, after)
    ]
    forces_before = puw.get_value(before["forces"], to_unit="kJ/mol/nm")
    forces_after = puw.get_value(after["forces"], to_unit="kJ/mol/nm")
    max_force = float(np.max(np.abs(forces_before[order] - forces_after)))
    assert abs(energy[0] - energy[1]) <= 1e-6, energy
    assert max_force <= 1e-6, max_force
    print(
        json.dumps(
            {
                "control": "181L",
                "input_manifest_sha256": _MANIFEST,
                "openmm_system_sha256": _SYSTEM,
                "gromacs": prepared["report"]["provider"],
                "compiled": readback,
                "n_molecule_types_exported": prepared["report"]["topology_export"][
                    "n_molecule_types"
                ],
                "n_tpr_bytes": original.stat().st_size,
                "n_zero_torsions_pruned": zero_torsions,
                "effective_settings": inspected_settings,
                "n_h5msm_bytes": h5msm.stat().st_size,
                "timings_seconds": timings,
                "potential_energies_kj_mol": energy,
                "max_force_difference_kj_mol_nm": max_force,
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
