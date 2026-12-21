"""Check a mapped AMBER peptide on the direct GROMACS topology route."""

import argparse
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from .replay_gromacs_cpu_reference_20261220 import _BOX, _CUTOFF, _gromacs
from .replay_gromacs_pme_cpu_20261220 import (
    _digest,
    _mdp,
    _read_pme_settings,
    _splitting_coefficient,
)

_MESH = 128
_TERMS = (
    "Bond",
    "Angle",
    "Proper-Dih.",
    "Per.-Imp.-Dih.",
    "LJ-14",
    "Coulomb-14",
    "LJ-(SR)",
    "Coulomb-(SR)",
    "Coul.-recip.",
    "Potential",
)
_TOL = {"energy_kj_mol": 0.015, "force_component_kj_mol_nm": 0.06}


def _native_peptide(msm, original):
    peptide = msm.build.build_peptide("AceAlaAlaAlaAlaAlaNme")
    names = peptide.topology.atoms.atom_name
    bonds = peptide.chemical_states.get_bonds()
    orders = [
        2 if {names[left], names[right]} == {"C", "O"} else 1
        for left, right in zip(bonds.atom1_index, bonds.atom2_index, strict=True)
    ]
    assert orders.count(2) == 6
    msm.set(
        peptide, element="bond", bond_type=["covalent"] * len(orders), bond_order=orders
    )
    groups = msm.get(peptide, element="group", atom_index=True)
    order = np.concatenate([indices[::-1] for indices in groups])
    native = msm.permute_atoms(peptide, order)
    table, read = msm.third_party.parmed.get_particle_parameters(
        native, original, match_terminal_caps=True, return_report=True
    )
    np.testing.assert_array_equal(table["atom_to_particle"], order)
    np.testing.assert_array_equal(table["particle_to_atom"], np.argsort(order))
    structure, export = msm.third_party.parmed.build_structure_from_particle_parameters(
        native, table, return_report=True
    )
    return native, structure, table, {"reader": read, "native_export": export}


def _particle_inventory(system, mm):
    unit = mm.unit
    (nonbonded,) = [
        force for force in system.getForces() if isinstance(force, mm.NonbondedForce)
    ]
    properties = [
        [
            mass.value_in_unit(unit.dalton),
            charge.value_in_unit(unit.elementary_charge),
            sigma.value_in_unit(unit.nanometer),
            epsilon.value_in_unit(unit.kilojoule_per_mole),
        ]
        for i in range(nonbonded.getNumParticles())
        for mass in [system.getParticleMass(i)]
        for charge, sigma, epsilon in [nonbonded.getParticleParameters(i)]
    ]
    exceptions = {}
    for i in range(nonbonded.getNumExceptions()):
        a, b, charge, sigma, epsilon = nonbonded.getExceptionParameters(i)
        key = tuple(sorted((a, b)))
        assert key not in exceptions
        exceptions[key] = [
            charge.value_in_unit(unit.elementary_charge**2),
            sigma.value_in_unit(unit.nanometer),
            epsilon.value_in_unit(unit.kilojoule_per_mole),
        ]
    return np.array(properties), exceptions, nonbonded


def _verify_parameters(original, reopened, mm, app):
    options = dict(
        nonbondedMethod=app.NoCutoff,
        constraints=None,
        rigidWater=False,
        removeCMMotion=False,
    )
    original_system = original.createSystem(**options)
    reopened_system = reopened.createSystem(**options)
    a, a_pairs, _ = _particle_inventory(original_system, mm)
    b, b_pairs, _ = _particle_inventory(reopened_system, mm)
    assert a_pairs.keys() == b_pairs.keys()
    names = ("mass_da", "charge_e", "sigma_nm", "epsilon_kj_mol")
    errors = dict(zip(names, np.abs(a - b).max(axis=0).tolist(), strict=True))
    for name, limit in zip(names, (6e-7, 6e-9, 8e-9, 5e-8), strict=True):
        assert errors[name] <= limit, errors
    active = [key for key, (q, _, lj) in a_pairs.items() if q != 0.0 or lj != 0.0]
    excluded = a_pairs.keys() - set(active)
    assert all(b_pairs[key][0] == b_pairs[key][2] == 0.0 for key in excluded)
    original_values = np.array([a_pairs[key] for key in active])
    recovered_values = np.array([b_pairs[key] for key in active])
    pair_errors = np.abs(original_values - recovered_values).max(axis=0)
    assert np.all(pair_errors <= [2e-8, 8e-9, 5e-8]), pair_errors
    before_torsions = _torsions(original_system, mm)
    after_torsions = _torsions(reopened_system, mm)
    assert len(before_torsions) == len(after_torsions) == 184
    for before, after in zip(before_torsions, after_torsions, strict=True):
        assert before[:5] == after[:5], (before, after)
        np.testing.assert_allclose(before[5:], after[5:], atol=6e-7, rtol=0)
    return {
        "particle_max_abs_errors": errors,
        "active_exceptions": len(active),
        "exclusions": len(excluded),
        "periodic_torsion_terms": len(after_torsions),
        "active_pair_max_abs_errors": dict(
            zip(
                ("charge_product_e2", "sigma_nm", "epsilon_kj_mol"),
                pair_errors.tolist(),
                strict=True,
            )
        ),
    }


def _torsions(system, mm):
    terms = []
    for force in system.getForces():
        if isinstance(force, mm.PeriodicTorsionForce):
            for index in range(force.getNumTorsions()):
                a, b, c, d, order, phase, amplitude = force.getTorsionParameters(index)
                quartet = min((a, b, c, d), (d, c, b, a))
                terms.append(
                    (
                        *quartet,
                        order,
                        phase.value_in_unit(mm.unit.radian),
                        amplitude.value_in_unit(mm.unit.kilojoule_per_mole),
                    )
                )
    return sorted(terms)


def _measure_openmm(original, xyz, settings, mm, app):
    original.box = [10 * _BOX] * 3 + [90.0] * 3
    system = original.createSystem(
        nonbondedMethod=app.PME,
        nonbondedCutoff=_CUTOFF * mm.unit.nanometer,
        constraints=None,
        rigidWater=False,
        removeCMMotion=False,
    )
    (force,) = [
        item for item in system.getForces() if isinstance(item, mm.NonbondedForce)
    ]
    force.setUseDispersionCorrection(False)
    alpha = _splitting_coefficient(settings["rcoulomb"], settings["ewald-rtol"])
    force.setPMEParameters(alpha, *settings["mesh"])
    integrator = mm.VerletIntegrator(0.001)
    context = mm.Context(system, integrator, mm.Platform.getPlatformByName("Reference"))
    context.setPositions(xyz)
    state = context.getState(energy=True, forces=True)
    unit = mm.unit.kilojoule_per_mole
    return (
        state.getPotentialEnergy().value_in_unit(unit),
        state.getForces(asNumpy=True).value_in_unit(unit / mm.unit.nanometer),
    )


def _check_compiled_topology(dump, table, output_to_particle):
    particle_to_output = np.argsort(output_to_particle)
    exceptions = table["exceptions"]
    expected_pairs = particle_to_output[exceptions["particle_pairs"]]
    expected_exclusions = {tuple(sorted(pair)) for pair in expected_pairs}
    read_exclusions = set()
    for atom, values in re.findall(
        r"^\s*excls\[(\d+)\](?:\[num=\d+\])?=\{([^}]*)\}", dump, re.M
    ):
        index = int(atom)
        read_exclusions.update(
            tuple(sorted((index, j)))
            for j in map(int, re.findall(r"\d+", values))
            if j != index
        )
    assert read_exclusions == expected_exclusions, (
        len(read_exclusions),
        len(expected_exclusions),
    )

    params = {}
    number = r"\s*([+-]?[\d.]+(?:[eE][+-]?\d+)?)"
    pattern = rf"functype\[(\d+)\]=LJC14_Q,\s*fqq={number},\s*qi={number},\s*qj={number},\s*c6={number},\s*c12={number}"
    for index, fudge, qi, qj, c6, c12 in re.findall(pattern, dump):
        params[int(index)] = (
            float(fudge) * float(qi) * float(qj),
            float(c6),
            float(c12),
        )
    compiled = {}
    for index, a, b in re.findall(
        r"^\s*\d+\s+type=(\d+)\s+\(LJC14_Q\)\s+(\d+)\s+(\d+)", dump, re.M
    ):
        pair = tuple(sorted((int(a), int(b))))
        assert pair not in compiled
        compiled[pair] = params[int(index)]
    units = {
        "charge_product": "elementary_charge**2",
        "sigma": "nm",
        "epsilon": "kJ/mol",
    }
    from molsysmt import pyunitwizard as puw

    columns = [
        puw.get_value(exceptions[key], to_unit=unit) for key, unit in units.items()
    ]
    expected_active = {
        tuple(sorted(pair)): (charge, 4 * epsilon * sigma**6, 4 * epsilon * sigma**12)
        for pair, charge, sigma, epsilon in zip(expected_pairs, *columns, strict=True)
        if charge != 0.0 or epsilon != 0.0
    }
    assert compiled.keys() == expected_active.keys(), (
        len(compiled),
        len(expected_active),
    )
    values = np.array(list(expected_active.values()))
    retrieved = np.array([compiled[pair] for pair in expected_active])
    np.testing.assert_allclose(retrieved, values, rtol=6e-8, atol=0)
    torsion_types = {
        int(i): (float(phase), float(amplitude), int(multiplicity))
        for i, phase, amplitude, multiplicity in re.findall(
            rf"functype\[(\d+)\]=(?:PDIHS|PIDIHS),\s*phiA={number},\s*cpA={number},"
            rf"\s*phiB=\s*[\d.eE+-]+,\s*cpB=\s*[\d.eE+-]+,\s*mult=(\d+)",
            dump,
        )
    }
    torsion_rows = re.findall(
        r"^\s*\d+\s+type=(\d+)\s+\((PDIHS|PIDIHS)\)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)",
        dump,
        re.M,
    )
    compiled_torsions = []
    for i, kind, *atoms in torsion_rows:
        phase, amplitude, multiplicity = torsion_types[int(i)]
        if amplitude != 0.0:
            compiled_torsions.append(
                (kind, *map(int, atoms), multiplicity, phase, amplitude)
            )
    table_torsions = table["periodic_torsions"]
    expected_torsions = sorted(
        ("PDIHS" if kind == "proper" else "PIDIHS", *atoms, period, phase, amplitude)
        for kind, atoms, period, phase, amplitude in zip(
            table_torsions["kind"],
            particle_to_output[table_torsions["particle_indices"]],
            table_torsions["periodicity"],
            puw.get_value(table_torsions["phase"], to_unit="degree"),
            puw.get_value(table_torsions["amplitude"], to_unit="kJ/mol"),
            strict=True,
        )
        if amplitude != 0.0
    )
    for actual, expected in zip(
        sorted(compiled_torsions), expected_torsions, strict=True
    ):
        assert actual[:6] == expected[:6], (actual, expected)
        np.testing.assert_allclose(actual[6:], expected[6:], atol=1e-7, rtol=6e-8)
    return {
        "exclusions": len(read_exclusions),
        "active_pairs": len(compiled),
        "periodic_torsions": len(torsion_rows),
        "nonzero_periodic_torsions": len(compiled_torsions),
        "zero_amplitude_torsions_removed": len(table_torsions["kind"])
        - len(torsion_rows),
        "pair_max_abs_errors_charge_product_c6_c12": np.abs(retrieved - values)
        .max(axis=0)
        .tolist(),
    }


def _check_native_topology(
    msm, recorda, original, carrier, geometry, reference, executable, work
):
    from molsysmt._recorda import recorded_call
    from molsysmt.third_party.gromacs._write_topology import write_topology

    work.mkdir()
    n_atoms = carrier.topology.n_atoms
    interleaved = msm.permute_atoms(
        carrier, np.r_[np.arange(1, n_atoms, 2), np.arange(0, n_atoms, 2)]
    )
    table = msm.third_party.parmed.get_particle_parameters(
        interleaved, original, match_terminal_caps=True
    )
    target = work / "native.top"

    @recorded_call("devtools.replay_native_gromacs_topology", "molecular_mechanics")
    def export(output_filename, *, return_recorda=False):
        return write_topology(interleaved, output_filename, table)

    with recorda.session("gromacs_native_topology", path=work / "native.jsonl"):
        report, view = export(target, return_recorda=True)
    assert recorda.inspect_operation(view.journal_path, view.operation_id) == view
    detail = view.operations[0]["outputs"]["gromacs_topology_export"]
    assert detail == {key: value for key, value in report.items() if key != "atom_map"}
    assert _digest(target) == report["topology_sha256"]
    torsion_lines = re.search(r"\[ dihedrals \]\n(.*?)\n\n", target.read_text(), re.S)[
        1
    ].splitlines()
    assert len(torsion_lines) == report["n_periodic_torsions"] == 184
    assert (
        report["n_explicit_gromacs_exclusions"],
        report["n_active_pair_terms"],
        report["n_zero_exceptions"],
    ) == (310, 141, 169)
    mapping = report["atom_map"]
    output_to_source = mapping["output_to_source_atom_indices"]
    source_to_output = mapping["source_to_output_atom_indices"]
    assert np.any(output_to_source != np.arange(n_atoms))
    np.testing.assert_array_equal(
        output_to_source[source_to_output], np.arange(n_atoms)
    )
    source_to_particle = table["atom_to_particle"]
    output_to_particle = source_to_particle[output_to_source]
    atom_rows = interleaved.topology.atoms.iloc[output_to_source]
    output_groups = atom_rows.group_index.to_numpy(dtype=np.int64)
    labels = list(
        zip(
            output_groups + 1,
            interleaved.topology.groups.group_name.to_numpy()[output_groups],
            atom_rows.atom_name.tolist(),
            strict=True,
        )
    )
    result = _gromacs(
        executable,
        work,
        geometry[output_to_particle],
        mdp=_mdp(_MESH),
        topology=target.read_text(),
        labels=labels,
        energy_terms=_TERMS,
        pme_cpu=True,
    )
    assert result["precision"] == "double"
    settings = _read_pme_settings(result, _MESH)
    compiled = _check_compiled_topology(result["tpr_dump"], table, output_to_particle)
    original_energy, original_forces = reference
    source_forces = result["forces"][source_to_output]
    np.testing.assert_allclose(
        source_forces,
        original_forces[source_to_particle],
        atol=_TOL["force_component_kj_mol_nm"],
        rtol=0,
    )
    np.testing.assert_allclose(
        result["energies"]["Potential"],
        original_energy,
        atol=_TOL["energy_kj_mol"],
        rtol=0,
    )
    return {
        "recorda_reopened_and_matched": True,
        **detail,
        "settings": settings,
        "compiled_inventory": compiled,
        "source_to_output_atom_indices": source_to_output.tolist(),
        "source_to_amber_particle": source_to_particle.tolist(),
        "input_sha256": {
            name: _digest(work / name)
            for name in ("control.mdp", "control.g96", "control.tpr")
        },
        "energies_kj_mol": result["energies"],
        "reference_energy_kj_mol": original_energy,
        "energy_error_kj_mol": abs(
            float(result["energies"]["Potential"]) - original_energy
        ),
        "max_force_component_error_kj_mol_nm": float(
            np.abs(source_forces - original_forces[source_to_particle]).max()
        ),
    }


def main():
    import openmm as mm
    import openmm.app as app
    import parmed
    import recorda

    import molsysmt as msm

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--gmx", required=True, type=Path, help="Path to double-precision gmx"
    )
    parser.add_argument(
        "--check-prepared",
        action="store_true",
        help="Replay the compiled TPR through MolSysMT",
    )
    parser.add_argument(
        "--check-native-topology",
        action="store_true",
        help="Compile and evaluate the directly written native topology",
    )
    args = parser.parse_args()
    files = msm.systems["pentalanine"]
    top, coordinates = (
        str(files[f"pentalanine.{extension}"]) for extension in ("prmtop", "inpcrd")
    )
    original = parmed.load_file(top, xyz=coordinates)
    original.strip([atom.residue.name == "WAT" for atom in original.atoms])
    original.box = None
    original.remake_parm()
    xyz = original.coordinates / 10
    # Supply the same snapshot to both engines and require exact TRR readback.
    xyz = np.rint((xyz - xyz.mean(axis=0) + _BOX / 2) * 2**18) / 2**18
    labels = [
        (atom.residue.idx + 1, atom.residue.name, atom.name) for atom in original.atoms
    ]
    with TemporaryDirectory(prefix="molsysmt-gmx-peptide-replay-") as tmp:
        work = Path(tmp)
        journal_path = work / "molsysmt.jsonl"
        with recorda.session("gromacs_pentalanine", path=journal_path):
            carrier, native, table, reports = _native_peptide(msm, original)
            # Detach the source while preserving individual periodic torsion terms.
            detached = original.copy(parmed.Structure, split_dihedrals=True)
            direct = parmed.gromacs.GromacsTopologyFile.from_structure(detached)
            destination = work / "exported.top"
            _, write = msm.convert(direct, to_form=destination, return_recorda=True)
            reopened, read = msm.convert(
                destination, to_form="parmed.GromacsTopologyFile", return_recorda=True
            )
        for name, view in (("gromacs_write", write), ("gromacs_read", read)):
            assert (
                recorda.inspect_operation(view.journal_path, view.operation_id) == view
            )
            (leg,) = view.operations[0]["outputs"]["conversion_path"]
            reports[name] = leg["gromacs_parameter_inventory"]
        assert [
            (a.residue.idx + 1, a.residue.name, a.name) for a in reopened.atoms
        ] == labels
        inspection = _verify_parameters(original, reopened, mm, app)
        assert (inspection["exclusions"], inspection["active_exceptions"]) == (169, 141)

        joined = parmed.gromacs.GromacsTopologyFile.from_structure(original, copy=True)
        joined_path = work / "joined.top"
        msm.convert(joined, to_form=joined_path)
        joined_reopened = msm.convert(joined_path, to_form="parmed.GromacsTopologyFile")
        before_count = len(_torsions(joined.createSystem(), mm))
        after_count = len(_torsions(joined_reopened.createSystem(), mm))
        assert (before_count, after_count) == (184, 153)
        joined_control = {
            "status": "torsions_changed",
            "before": before_count,
            "after": after_count,
        }

        # Ask the unmodified provider to export the reconstructed native potential.
        zeros = sum(
            term.type.chgscale == 0 and term.type.epsilon == 0
            for term in native.adjusts
        )
        assert zeros == inspection["exclusions"] and len(native.adjusts) == 310
        try:
            parmed.gromacs.GromacsTopologyFile.from_structure(native, copy=True)
        except ZeroDivisionError:
            native_bridge = {
                "status": "provider_rejected",
                "exception": "ZeroDivisionError",
                "explicit_zero_exceptions": int(zeros),
            }
        else:
            raise AssertionError(
                "The native-to-GROMACS path has changed. Check the emitted potential."
            )

        result = _gromacs(
            args.gmx.resolve(strict=True),
            work,
            xyz,
            mdp=_mdp(_MESH),
            labels=labels,
            topology=destination.read_text(),
            energy_terms=_TERMS,
            pme_cpu=True,
        )
        assert result["precision"] == "double"
        settings = _read_pme_settings(result, _MESH)
        reference_energy, reference_forces = _measure_openmm(
            original, xyz, settings, mm, app
        )
        atom_to_particle = table["atom_to_particle"]
        native_forces = result["forces"][atom_to_particle]
        oracle_forces = reference_forces[atom_to_particle]
        error = {
            "energy_kj_mol": abs(result["energies"]["Potential"] - reference_energy),
            "force_component_kj_mol_nm": float(
                np.abs(native_forces - oracle_forces).max()
            ),
        }
        for name, limit in _TOL.items():
            assert error[name] <= limit, (
                name,
                error,
                result["energies"],
                reference_energy,
            )
        receipt = {
            "gromacs": {
                key: result[key]
                for key in ("version", "precision", "commands", "energies")
            },
            "openmm_reference": mm.__version__,
            "parmed": parmed.__version__,
            "input_sha256": {
                name: _digest(work / name)
                for name in ("control.mdp", "control.top", "control.g96")
            },
            "original_sha256": {
                "prmtop": _digest(Path(top)),
                "inpcrd": _digest(Path(coordinates)),
            },
            "native_atom_to_engine_particle": atom_to_particle.tolist(),
            "settings": settings,
            "topology_verification": inspection,
            "provider_reports": reports,
            "native_export_to_gromacs": native_bridge,
            "joined_torsion_export": joined_control,
            "reference_energy_kj_mol": reference_energy,
            "errors": error,
            "tolerances": _TOL,
            "native_order_gromacs_forces_kj_mol_nm": native_forces.tolist(),
            "native_order_openmm_forces_kj_mol_nm": oracle_forces.tolist(),
        }
        if args.check_prepared:
            from molsysmt._recorda import recorded_call
            from molsysmt.third_party.gromacs._rerun import evaluate_tpr

            @recorded_call("devtools.replay_gromacs_prepared", "molecular_mechanics")
            def run_prepared(tpr, snapshot, *, return_recorda=False):
                return evaluate_tpr(
                    args.gmx, tpr, snapshot, atom_to_particle, timeout_seconds=30
                )

            with recorda.session("gromacs_prepared", path=work / "prepared.jsonl"):
                prepared, view = run_prepared(
                    work / "control.tpr", work / "control.g96", return_recorda=True
                )
            assert (
                recorda.inspect_operation(view.journal_path, view.operation_id) == view
            )
            detail = view.operations[0]["outputs"]["gromacs_rerun"]
            assert detail == {
                key: value
                for key, value in prepared["report"].items()
                if key != "commands"
            }
            np.testing.assert_array_equal(
                prepared["source_to_particle"], atom_to_particle
            )
            np.testing.assert_array_equal(
                prepared["particle_to_source"], table["particle_to_atom"]
            )
            coordinate_error_nm = float(
                np.abs(prepared["coordinates_nm"] - xyz[None, atom_to_particle]).max()
            )
            assert coordinate_error_nm <= 0.51e-9, coordinate_error_nm
            force_error = float(
                np.abs(prepared["forces_kj_mol_nm"] - native_forces[None]).max()
            )
            assert force_error <= 1e-10, force_error
            assert prepared["potential_energy_kj_mol"] == float(
                result["energies"]["Potential"]
            )
            receipt["prepared_tpr_replay"] = {
                **prepared["report"],
                "max_coordinate_serialization_difference_nm": coordinate_error_nm,
                "max_force_component_difference_kj_mol_nm": force_error,
                "potential_energy_equal": True,
                "recorda_reopened_and_matched": True,
            }
        if args.check_native_topology:
            # Parameter import precedes the choice of a periodic execution box.
            original.box = None
            receipt["native_topology_replay"] = _check_native_topology(
                msm,
                recorda,
                original,
                carrier,
                xyz,
                (reference_energy, reference_forces),
                args.gmx.resolve(strict=True),
                work / "native-compiler",
            )
    print(json.dumps(receipt, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
