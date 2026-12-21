"""Compare an ordered GROMACS batch with individual evaluations of solvated 187L."""

import argparse
import json
from pathlib import Path
from time import perf_counter

import numpy as np

from devtools.scripts.replay_gromacs_pme_cpu_20261220 import _mdp
from devtools.scripts.replay_gromacs_solvated_181l_20261221 import (
    _MANIFEST,
    _input_paths,
    _particle_table,
)

_SYSTEM = "fb51805617c95bed73134bd977c77ba74aa7b255dd7e3030d8b5503394388287"
_ROWS = [2, 0, 2]


def main():
    import molsysmt as msm
    from molsysmt.native import Structures

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bindingmt-data", required=True, type=Path)
    parser.add_argument("--gmx", required=True, type=Path)
    parser.add_argument("--workdir", required=True, type=Path)
    options = parser.parse_args()
    work = options.workdir
    work.mkdir()
    puw = msm.pyunitwizard
    carrier_file, preparation, prmtop = _input_paths(options.bindingmt_data, "187L")
    carrier = msm.h5msm.read(carrier_file)
    maps = json.loads(preparation.read_text())["atom_maps"]
    amber = msm.third_party.openmm.amber
    dry = amber.import_amber_model(
        carrier, prmtop, maps["complex"], structure_indices=[0]
    )
    wet = amber.build_solvated_amber_model(carrier, dry, random_seed=732, n_anions=9)
    source = wet["molecular_system"]
    table = _particle_table(wet["system"], prmtop, expected_system_sha256=_SYSTEM)
    assert source.topology.n_atoms == 38280
    mdp = work / "replay.mdp"
    mdp.write_text(
        _mdp(80).replace("DispCorr = no", "DispCorr = EnerPres")
        + "continuation = yes\nld-seed = 732\n"
    )
    gromacs = msm.third_party.gromacs
    target = work / "source.tpr"
    prepared = gromacs.prepare_tpr(source, target, mdp, table, executable=options.gmx)
    atom_map = prepared["atom_map"]
    from_source = atom_map["output_to_source_atom_indices"]
    to_particle = atom_map["source_to_output_atom_indices"]
    np.testing.assert_array_equal(from_source[to_particle], np.arange(len(from_source)))

    positions = np.repeat(
        puw.get_value(source.structures.coordinates, to_unit="nm"), 3, axis=0
    )
    original_box = puw.get_value(source.structures.box, to_unit="nm")
    boxes = original_box * np.array([1.0, 1.002, 1.004])[:, None, None]
    # Move the solute and solvent together by half the change in box lengths.
    # The three geometries provide controlled single-point inputs.
    translation = 0.5 * (np.diagonal(boxes, axis1=1, axis2=2) - np.diag(boxes[0]))
    coordinates = puw.quantity(positions + translation[:, None, :], "nm")
    original_times = [72.0, 22.0, 15.0]
    trajectory = Structures(
        coordinates=coordinates,
        box=puw.quantity(boxes, "nm"),
        time=puw.quantity(original_times, "ps"),
    )
    path = work / "geometries.trr"
    msm.convert(trajectory, to_form=path)
    reference = trajectory.extract(atom_indices=from_source)
    reference_path = work / "geometries-in-tpr-order.trr"
    msm.convert(reference, to_form=reference_path)
    assert reference_path.stat().st_size == path.stat().st_size
    start = perf_counter()
    batch = gromacs.evaluate_tpr(
        target,
        trajectory=path,
        structure_indices=_ROWS,
        atom_map=atom_map,
        executable=options.gmx,
    )
    batch_wall = perf_counter() - start
    start = perf_counter()
    singles = [
        gromacs.evaluate_tpr(
            target,
            trajectory=reference_path,
            structure_indices=[row],
            executable=options.gmx,
        )
        for row in _ROWS
    ]
    singles_wall = perf_counter() - start
    report = batch["report"]
    assert report["source_structure_indices"] == _ROWS
    assert report["source_time_ps"] == [original_times[i] for i in _ROWS]
    assert (
        report["source_atom_map_sha256"]
        == prepared["report"]["topology_export"]["atom_map_sha256"]
    )
    assert [command[0] for command in report["commands"]].count("mdrun") == 1
    np.testing.assert_array_equal(report["source_boxes_nm"], boxes[_ROWS])
    energies = puw.get_value(batch["potential_energy"], to_unit="kJ/mol")
    individual_energies = [
        float(puw.get_value(item["potential_energy"], to_unit="kJ/mol")[0])
        for item in singles
    ]
    energy_error = float(np.max(np.abs(energies - individual_energies)))
    forces = puw.get_value(batch["forces"], to_unit="kJ/mol/nm")
    force_error = max(
        float(
            np.max(
                np.abs(
                    forces[i]
                    - puw.get_value(item["forces"], to_unit="kJ/mol/nm")[0, to_particle]
                )
            )
        )
        for i, item in enumerate(singles)
    )
    np.testing.assert_array_equal(forces[0], forces[2])
    assert energy_error <= 1e-6 and force_error <= 1e-6

    # Independently check the third distinct geometry and canonical order.
    unique = gromacs.evaluate_tpr(
        target, trajectory=path, atom_map=atom_map, executable=options.gmx
    )
    middle = gromacs.evaluate_tpr(
        target, trajectory=reference_path, structure_indices=[1], executable=options.gmx
    )
    unique_energies = puw.get_value(unique["potential_energy"], to_unit="kJ/mol")
    unique_forces = puw.get_value(unique["forces"], to_unit="kJ/mol/nm")
    assert len(set(unique_energies)) == 3
    np.testing.assert_allclose(unique_energies[_ROWS], energies, rtol=0, atol=1e-6)
    np.testing.assert_allclose(unique_forces[_ROWS], forces, rtol=0, atol=1e-6)
    np.testing.assert_allclose(
        unique_energies[1],
        puw.get_value(middle["potential_energy"], to_unit="kJ/mol")[0],
        rtol=0,
        atol=1e-6,
    )
    np.testing.assert_allclose(
        unique_forces[1],
        puw.get_value(middle["forces"], to_unit="kJ/mol/nm")[0, to_particle],
        rtol=0,
        atol=1e-6,
    )
    print(
        json.dumps(
            {
                "control": "187L solvated PME",
                "input_manifest_sha256": _MANIFEST,
                "openmm_system_sha256": _SYSTEM,
                "source_trajectory_bytes": path.stat().st_size,
                "max_energy_difference_kj_mol": energy_error,
                "max_force_difference_kj_mol_nm": force_error,
                "individual_energies_kj_mol": individual_energies,
                "requested_energies_kj_mol": energies.tolist(),
                "distinct_energies_kj_mol": unique_energies.tolist(),
                "batch_wall_s": batch_wall,
                "individual_wall_s": singles_wall,
                "individual_timings_s": [
                    item["report"]["timings_s"] for item in singles
                ],
                "report": report,
            },
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
