"""Store an explicit RDKit charge model and a native 1IEP geometric analysis."""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from qualify_1iep_aromatic_reference import (
    SOURCES,
    file_digest,
    read_mapped_pair,
    source_axis_maps,
)
from rdkit import rdBase

import molsysmt as msm
from molsysmt import pyunitwizard as puw

ANALYSIS = "1IEP_cation_pi_rdkit_charge_model"
ATOM_FIELDS = ("formal_charge", "n_implicit_hydrogens", "n_explicit_hydrogens")


def charged_part(path, digest, *, is_receptor):
    if file_digest(path) != digest:
        raise ValueError(f"Unexpected source SHA-256 for {path.name}.")
    system, molecule, _, additional_edges = read_mapped_pair(path, is_receptor)
    chemistry = msm.convert(molecule, to_form="molsysmt.MolSys")
    if is_receptor:
        # The frozen PDB contains ATOM records. RDKit perceives its bond graph.
        msm.set(
            chemistry,
            element="bond",
            bond_evidence=["inferred"] * molecule.GetNumBonds(),
        )
    else:
        np.testing.assert_array_equal(
            system.get(formal_charge=True), chemistry.get(formal_charge=True)
        )

    formal = [atom.GetFormalCharge() for atom in molecule.GetAtoms()]
    implicit = [atom.GetNumImplicitHs() for atom in molecule.GetAtoms()]
    assert all(atom.GetNumRadicalElectrons() == 0 for atom in molecule.GetAtoms())
    assert (len(formal), sum(formal), sum(implicit)) == (
        (4412, 37, 44) if is_receptor else (69, 1, 0)
    )
    system.chemical_states = chemistry.chemical_states
    np.testing.assert_array_equal(system.get(formal_charge=True), formal)
    np.testing.assert_array_equal(system.get(n_implicit_hydrogens=True), implicit)
    return system, dict(
        filename=path.name,
        sha256=digest,
        chemistry=("rdkit_pdb_perception" if is_receptor else "sdf_declared"),
        atom_ids=system.topology.atoms.atom_id.tolist(),
        n_atoms=len(formal),
        net_formal_charge=sum(formal),
        n_implicit_hydrogens=sum(implicit),
        additional_inferred_hydrogen_edges=sorted([list(e) for e in additional_edges]),
    )


def coordinates(system):
    return puw.get_value(system.structures.coordinates, to_unit="nm")


def qualify(source_directory, output):
    paths = [source_directory / name for name, _ in SOURCES]
    receptor, receptor_report = charged_part(paths[0], SOURCES[0][1], is_receptor=True)
    ligand, ligand_report = charged_part(paths[1], SOURCES[1][1], is_receptor=False)
    parts = [receptor, ligand]
    system = msm.merge(parts)
    n_receptor, n_atoms = receptor.get_n_atoms(), system.get_n_atoms()
    selections = [np.arange(n_receptor), np.arange(n_receptor, n_atoms)]
    expected_coordinates = np.concatenate([coordinates(part) for part in parts], axis=1)
    np.testing.assert_array_equal(coordinates(system), expected_coordinates)
    for column in ("atom_name", "atom_type"):
        np.testing.assert_array_equal(
            system.topology.atoms[column],
            np.concatenate([part.topology.atoms[column] for part in parts]),
        )
    state = system.chemical_states.reference_chemical_state_index
    msm.set(system, structure_indices=[0], structure_chemical_state_index=[state])
    for field in ATOM_FIELDS:
        np.testing.assert_array_equal(
            system.get(**{field: True}),
            np.concatenate([part.get(**{field: True}) for part in parts]),
        )
    assert n_atoms == 4481
    assert system.get(n_bonds=True) == 4544

    analysis = msm.interactions.cation_pi.get_cation_pi_interactions(
        system,
        selection=selections[0],
        selection_2=selections[1],
        selection_mode="between",
        structure_indices=[0],
        chemical_state="structure",
        method="centroid_angle_offset",
        distance_threshold="0.55 nm",
        angle_threshold="30 degrees",
        offset_threshold="0.20 nm",
        planarity_threshold="0.02 nm",
        pbc=False,
    )
    assert analysis.parameters["chemical_state_index"] == state
    np.testing.assert_array_equal(analysis.evaluated_structure_indices, [0])
    assert analysis.n_interactions == 0
    scope = analysis.evaluation_scope
    assert len(scope["atom_indices"]) and len(scope["atom_indices_b"])

    report = dict(
        schema="molsysmt.1iep_cation_pi_receiving@1",
        name=ANALYSIS,
        source_uri="https://github.com/ccsb-scripps/AutoDock-Vina/tree/3c65c0b3e6c2c1d183f6a175ecb65e3c5ba91645/example/basic_docking/solution",
        software={"molsysmt": msm.__version__, "rdkit": rdBase.rdkitVersion},
        source_parts=[receptor_report, ligand_report],
        hydrogen_policy="retained indexed H and RDKit implicit counts; generated no positions",
        receptor_scope="RDKit sanitized graph including neutral Asp/Glu oxygens with implicit H",
        output_chemical_state_index=state,
        output_structure_index=0,
        source_structure_indices=[0, 0],
        source_to_output_atom_indices=[selection.tolist() for selection in selections],
        evaluation_scope={
            key: value.tolist() if isinstance(value, np.ndarray) else value
            for key, value in scope.items()
        },
        evaluated_structure_indices=[0],
        n_occurrences=0,
        method=analysis.method,
        parameters=analysis.parameters,
        measurement_units=analysis.measure_units,
        **source_axis_maps(system, parts, selections),
    )
    system.chemical_states.append_preparation_history(
        [
            dict(
                schema="molsysmt.preparation_record@1",
                index_scope="operation",
                output=dict(
                    n_atoms=n_atoms,
                    n_bonds=system.get(n_bonds=True),
                    chemical_state_index=state,
                ),
                report=report,
            )
        ],
        chemical_state=state,
    )
    system.interactions = {ANALYSIS: analysis}
    msm.h5msm.write(system, output, format_version="1.0")

    restored = msm.h5msm.read(output)
    np.testing.assert_allclose(
        coordinates(restored), expected_coordinates, rtol=0, atol=1e-12
    )
    for field in ATOM_FIELDS:
        np.testing.assert_array_equal(
            restored.get(**{field: True}), system.get(**{field: True})
        )
    pd.testing.assert_frame_equal(
        restored.chemical_states.get_bonds(), system.chemical_states.get_bonds()
    )
    np.testing.assert_array_equal(
        restored.get(structure_chemical_state_index=True), [state]
    )
    assert restored.chemical_states.get_preparation_history()[-1]["report"] == report
    retained = restored.interactions[ANALYSIS]
    np.testing.assert_array_equal(retained.evaluated_structure_indices, [0])
    assert retained.n_interactions == 0
    assert retained.parameters == analysis.parameters
    assert retained.measure_units == analysis.measure_units
    assert retained.software == analysis.software
    np.testing.assert_array_equal(retained.atom_source_indices, np.arange(n_atoms))
    np.testing.assert_array_equal(retained.structure_source_indices, [0])
    for key, value in scope.items():
        np.testing.assert_array_equal(retained.evaluation_scope[key], value)
    assert [file_digest(path) for path in paths] == [d for _, d in SOURCES]
    return dict(report, output_sha256=file_digest(output))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_directory", type=Path)
    parser.add_argument("output", type=Path, help="New H5MSM output path")
    args = parser.parse_args()
    print(json.dumps(qualify(args.source_directory, args.output), indent=2))


if __name__ == "__main__":
    main()
