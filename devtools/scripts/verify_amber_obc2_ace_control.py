"""Reproduce the supplied four-structure AMBER control with MolSysMT's public importer."""

import argparse
import hashlib
import json
from collections import Counter
from math import fsum
from pathlib import Path

import numpy as np
import openmm as mm
import parmed
from openmm import unit

import molsysmt as msm


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def ordered_impropers(path, particle_to_carrier, carrier_population):
    """Compare this fixture's AMBER impropers on the declared carrier axis."""
    source = parmed.load_file(str(path))
    terms = Counter()
    for term in source.dihedrals:
        if not term.improper:
            continue
        atoms = tuple(
            particle_to_carrier[atom.idx]
            for atom in (term.atom1, term.atom2, term.atom3, term.atom4)
        )
        if set(atoms) <= carrier_population:
            order = min(atoms, atoms[::-1])
            terms[order, term.type.phi_k, term.type.per, term.type.phase] += 1
    return terms


def verify_improper_controls(topologies, atom_maps):
    complex_map = atom_maps["complex"]["output_to_source_atom_indices"]
    observed = {}
    for role in ("receptor", "ligand"):
        mapping = atom_maps[role]["output_to_source_atom_indices"]
        population = set(mapping)
        embedded = ordered_impropers(
            topologies / "complex.prmtop", complex_map, population
        )
        positive = ordered_impropers(topologies / f"{role}.prmtop", mapping, population)
        negative = ordered_impropers(
            topologies / "negative" / f"{role}.prmtop", mapping, population
        )
        assert embedded == positive
        missing = list((embedded - negative).elements())
        added = list((negative - embedded).elements())
        assert len(missing) == len(added) == 2
        changes = []
        for term in missing:
            (replacement,) = [other for other in added if set(other[0]) == set(term[0])]
            assert term[1:] == replacement[1:]
            changes.append(
                dict(
                    complex_carrier_order=term[0], negative_carrier_order=replacement[0]
                )
            )
        observed[role] = changes
    return observed


def _series_energies(row, coords, platform):
    integrator = mm.VerletIntegrator(0.001 * unit.picosecond)
    context = mm.Context(row["system"], integrator, platform)
    mapping = row["atom_map"]["output_to_source_atom_indices"]

    def energy(groups):
        quantity = msm.molecular_mechanics.get_potential_energy(
            context, force_groups=groups
        )
        return float(msm.pyunitwizard.get_value(quantity, to_unit="kJ/mol"))

    values = []
    for xyz in coords:
        context.setPositions(xyz[mapping] * unit.nanometer)
        values.append(
            dict(
                mm=energy(row["report"]["mm_groups"]),
                gbsa=energy([row["report"]["gbsa_group"]]),
                total=energy(None),
            )
        )
    return values


def verify_partners_and_polar(carrier, imported, coords, reference, platform):
    """Rebuild partners and check the full Reference rows, including the polar split."""
    from tempfile import TemporaryDirectory

    amber = msm.third_party.openmm.amber
    partners = ("receptor", "ligand")
    axes = [
        imported[role]["atom_map"]["output_to_source_atom_indices"] for role in partners
    ]
    rows = []
    largest = 0.0
    with TemporaryDirectory() as tmp:
        derived = amber.derive_amber_partner_models(
            carrier, imported["complex"], *axes, output_directory=Path(tmp) / "partners"
        )
        models = dict(
            complex=imported["complex"],
            **dict(zip(partners, derived["models"], strict=True)),
        )
        polar = {role: amber.get_amber_polar_model(row) for role, row in models.items()}
        for role, row in models.items():
            original = imported[role]["report"]
            companion = polar[role]["report"]
            assert companion["source_system_sha256"] == row["report"]["system_sha256"]
            assert companion["effective"]["surface_model"] is None
            assert original["effective"]["surface_model"] == "ACE"
            assert row["report"]["topology_sha256"] == digest(
                Path(row["source_filename"])
            )
            for field in (
                "structure_indices",
                "chemical_state_index",
                "atom_map_sha256",
                "carrier_sha256",
            ):
                assert companion[field] == row["report"][field] == original[field]
            for field in ("gb_charge_e", "gb_radius_nm", "gb_screen"):
                assert (
                    companion["effective"][field]
                    == row["report"]["effective"][field]
                    == original["effective"][field]
                )
            for direction in (
                "source_to_output_atom_indices",
                "output_to_source_atom_indices",
            ):
                for model in (row, polar[role]):
                    np.testing.assert_array_equal(
                        model["atom_map"][direction],
                        imported[role]["atom_map"][direction],
                    )
            if role != "complex":
                assert amber.compare_amber_parameter_inheritance(
                    polar["complex"], polar[role]
                )["inherited"]
            combined = _series_energies(row, coords, platform)
            polar_only = _series_energies(polar[role], coords, platform)
            for control, energies, gb in zip(
                reference["structures"], combined, polar_only, strict=True
            ):
                np.testing.assert_allclose(energies["mm"], gb["mm"], atol=1e-8, rtol=0)
                energies.update(polar_gb=gb["gbsa"], ace=energies["gbsa"] - gb["gbsa"])
                for term, value in energies.items():
                    expected = control["roles"][role][term]
                    np.testing.assert_allclose(
                        value, expected, rtol=0, atol=1e-6, err_msg=f"{role}/{term}"
                    )
                    largest = max(largest, abs(value - expected))
                rows.append(
                    dict(
                        structure_index=control["structure_index"],
                        role=role,
                        **energies,
                    )
                )
        return dict(
            derivation=derived["report"],
            polar_models={k: v["report"] for k, v in polar.items()},
            rows=rows,
            max_abs_reference_error_kj_per_mol=largest,
        )


def main(topologies, series, output):
    amber = msm.third_party.openmm.amber
    carrier = series / "series.h5msm"
    preparation = json.loads((series / "preparation.json").read_text())
    reference = json.loads((series / "reference-frames.json").read_text())
    endpoint = json.loads((series / "endpoint.json").read_text())
    prescription = (
        series
        / "recipes"
        / "free_energy_lysozyme_relaxation_2026-12-02"
        / "prescription.json"
    )
    checks = json.loads(prescription.read_text())["checks"]
    signed_tolerance = checks[
        "cuda_vs_reference_each_signed_MM_GBSA_total_abs_kJ_per_mol"
    ]
    assert reference["platform"] == "Reference"
    assert endpoint["evaluator"]["platform"] == "CUDA (double)"
    structure_indices = [3, 0, 2, 1]
    assert endpoint["structure_indices"] == structure_indices
    assert [
        row["structure_index"] for row in reference["structures"]
    ] == structure_indices
    assert (
        digest(carrier)
        == reference["carrier_sha256"]
        == preparation["input_sha256"]["carrier"]
    )
    coords = msm.pyunitwizard.get_value(
        msm.get(carrier, structure_indices=structure_indices, coordinates=True),
        to_unit="nm",
    )
    frames = [dict(structure_index=i, roles={}) for i in structure_indices]
    models, imported = {}, {}
    largest_error = 0.0
    platform = mm.Platform.getPlatformByName("Reference")
    for role in ("complex", "receptor", "ligand"):
        path = topologies / f"{role}.prmtop"
        assert (
            digest(path)
            == reference["topology_sha256"][role]
            == preparation["input_sha256"][role]
        )
        row = amber.import_amber_model(
            carrier,
            path,
            preparation["atom_maps"][role],
            structure_indices=structure_indices,
        )
        assert (
            row["report"]["chemical_state_index"] == preparation["chemical_state_index"]
        )
        assert row["report"]["structure_indices"] == structure_indices
        assert row["report"]["topology_sha256"] == digest(path)
        mapping = row["atom_map"]["output_to_source_atom_indices"]
        for direction in (
            "output_to_source_atom_indices",
            "source_to_output_atom_indices",
        ):
            np.testing.assert_array_equal(
                row["atom_map"][direction], preparation["atom_maps"][role][direction]
            )
        source = parmed.load_file(str(path))
        observed = row["report"]["effective"]
        np.testing.assert_allclose(
            observed["gb_charge_e"], source.parm_data["CHARGE"], atol=1e-8, rtol=0
        )
        np.testing.assert_allclose(
            observed["gb_radius_nm"],
            np.asarray(source.parm_data["RADII"]) / 10,
            atol=1e-15,
            rtol=0,
        )
        np.testing.assert_array_equal(observed["gb_screen"], source.parm_data["SCREEN"])
        model = row["system"]
        integrator = mm.VerletIntegrator(0.001 * unit.picosecond)
        context = mm.Context(model, integrator, platform)
        gb = row["report"]["gbsa_group"]
        for f, xyz, control in zip(
            frames, coords, reference["structures"], strict=True
        ):
            context.setPositions(xyz[mapping] * unit.nanometer)
            terms = msm.molecular_mechanics.get_potential_energy(
                context, decomposition=True
            )
            gbsa = msm.pyunitwizard.get_value(
                terms[row["report"]["forces"][gb]["name"]], to_unit="kJ/mol"
            )
            total = msm.pyunitwizard.get_value(
                msm.molecular_mechanics.get_potential_energy(context), to_unit="kJ/mol"
            )
            mm_value = fsum(
                msm.pyunitwizard.get_value(
                    terms[row["report"]["forces"][i]["name"]], to_unit="kJ/mol"
                )
                for i in row["report"]["mm_groups"]
            )
            f["roles"][role] = dict(mm=mm_value, gbsa=float(gbsa), total=float(total))
            for term, value in f["roles"][role].items():
                error = abs(control["roles"][role][term] - value)
                largest_error = max(largest_error, error)
                np.testing.assert_allclose(
                    value,
                    control["roles"][role][term],
                    atol=1e-6,
                    rtol=0,
                    err_msg=f"{role}/{term}/{f['structure_index']}",
                )
        del context, integrator
        models[role] = row["report"]
        imported[role] = row
    largest_cuda_error = 0.0
    for frame, control in zip(frames, endpoint["frames"], strict=True):
        frame["difference"] = {
            term: fsum(
                frame["roles"][role][term] * sign
                for role, sign in (("complex", 1), ("receptor", -1), ("ligand", -1))
            )
            for term in ("mm", "gbsa", "total")
        }
        assert frame["structure_index"] == control["structure_index"]
        for term, value in frame["difference"].items():
            expected = control["difference"][term]
            largest_cuda_error = max(largest_cuda_error, abs(value - expected))
            np.testing.assert_allclose(value, expected, atol=signed_tolerance, rtol=0)
    independent = verify_improper_controls(topologies, preparation["atom_maps"])
    inheritance = {}
    for role, oracle in independent.items():
        positive = amber.compare_amber_parameter_inheritance(
            imported["complex"], imported[role]
        )
        assert positive["inherited"]
        original = amber.import_amber_model(
            carrier,
            topologies / "negative" / f"{role}.prmtop",
            preparation["atom_maps"][role],
            structure_indices=structure_indices,
        )
        negative = amber.compare_amber_parameter_inheritance(
            imported["complex"], original
        )
        assert not negative["inherited"]
        observed = set()
        for difference in negative["differences"]:
            assert difference["kind"] == "improper"
            (left,) = difference["reference"]
            (right,) = difference["partner"]
            observed.add((tuple(left["atom_indices"]), tuple(right["atom_indices"])))
        assert observed == {
            (row["complex_carrier_order"], row["negative_carrier_order"])
            for row in oracle
        }
        inheritance[role] = {"positive": positive, "negative": negative}
    receipt = dict(
        source_carrier_sha256=digest(carrier),
        platform="Reference",
        max_abs_reference_role_error_kj_per_mol=largest_error,
        max_abs_cuda_signed_error_kj_per_mol=largest_cuda_error,
        cuda_signed_tolerance_kj_per_mol=signed_tolerance,
        models=models,
        frames=frames,
        negative_reordered_impropers=independent,
        parameter_inheritance=inheritance,
        partners_and_polar=verify_partners_and_polar(
            carrier, imported, coords, reference, platform
        ),
    )
    with output.open("x", encoding="utf-8") as stream:
        json.dump(receipt, stream, indent=2)
        stream.write("\n")
    print(
        "Energy order", structure_indices, "Reference role maximum error", largest_error
    )
    print(
        "CUDA double signed maximum error",
        largest_cuda_error,
        "limit",
        signed_tolerance,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("topologies", "series", "output"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    main(args.topologies, args.series, args.output)
