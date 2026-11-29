"""Write and verify a scoped aromaticity reference for the frozen 1IEP pair."""

import argparse
from hashlib import sha256
from pathlib import Path

SOURCES = (
    (
        "1iep_receptorH.pdb",
        "5f6aee6029f9a2a2c2be32d4eb948ae70808690573e1b69a0850cdffd7048ca7",
    ),
    (
        "1iep_ligand.sdf",
        "051b8742c32adc05c07fb486a4e7c9327f84e131cee33ac4e6a568d07553eb38",
    ),
)
RECEPTOR_H_EDGES = {(0, 3427), (4398, 4399)}
ANALYSIS = "1IEP_aromatic_ring_contact_control"


def file_digest(path):
    return sha256(path.read_bytes()).hexdigest()


def read_mapped_pair(path, is_receptor):
    import numpy as np
    from rdkit import Chem

    import molsysmt as msm
    from molsysmt import pyunitwizard as puw

    if is_receptor:
        source = msm.convert(path)
        probe = Chem.MolFromPDBFile(str(path), removeHs=False)
    else:
        source = msm.convert(path, discard_properties=True)
        probe = Chem.SDMolSupplier(str(path), removeHs=False)[0]
    if probe is None:
        raise ValueError(f"RDKit could not read the frozen reference {path.name}.")

    atoms = source.topology.atoms
    np.testing.assert_array_equal(
        atoms["atom_type"], [a.GetSymbol() for a in probe.GetAtoms()]
    )
    np.testing.assert_allclose(
        puw.get_value(source.structures.coordinates, to_unit="angstrom")[0],
        probe.GetConformer().GetPositions(),
        rtol=0,
        atol=1e-12,
    )
    if is_receptor:
        np.testing.assert_array_equal(
            atoms["atom_id"].astype(int),
            [a.GetPDBResidueInfo().GetSerialNumber() for a in probe.GetAtoms()],
        )
    native_bonds = [tuple(pair) for pair in msm.get(source, bonded_atom_pairs=True)]
    native_edges = {tuple(sorted(pair)) for pair in native_bonds}
    rdkit_edges = {
        tuple(sorted((bond.GetBeginAtomIdx(), bond.GetEndAtomIdx())))
        for bond in probe.GetBonds()
    }
    extra_edges = rdkit_edges - native_edges
    expected = RECEPTOR_H_EDGES if is_receptor else set()
    if native_edges - rdkit_edges or extra_edges != expected:
        raise ValueError(f"Unexpected bond correspondence for {path.name}.")
    if any(
        "H" not in atoms.loc[list(pair), "atom_type"].values for pair in extra_edges
    ):
        raise ValueError("Only the recorded hydrogen-edge discrepancy is supported.")
    return source, probe, native_bonds, extra_edges


def aromatic_part(path, is_receptor):
    import numpy as np
    from rdkit import rdBase

    import molsysmt as msm

    source, probe, native_bonds, extra_edges = read_mapped_pair(path, is_receptor)
    atoms = source.topology.atoms
    native_edges = {tuple(sorted(pair)) for pair in native_bonds}

    perceived = msm.physchem.get_aromaticity(probe)
    np.testing.assert_array_equal(perceived["atom_indices"], np.arange(len(atoms)))
    aromatic_bonds = {
        tuple(sorted(pair))
        for pair, is_aromatic in zip(
            perceived["bonded_atom_pairs"],
            perceived["bond_is_aromatic"],
            strict=True,
        )
        if is_aromatic
    }
    if aromatic_bonds - native_edges:
        raise ValueError(
            f"An aromatic bond is missing from the native graph of {path.name}."
        )
    msm.set(source, atom_is_aromatic=perceived["atom_is_aromatic"])
    msm.set(
        source,
        element="bond",
        bond_is_aromatic=[
            tuple(sorted(pair)) in aromatic_bonds for pair in native_bonds
        ],
    )
    return source, dict(
        source_filename=path.name,
        source_sha256=file_digest(path),
        reader=("RDKit MolFromPDBFile" if is_receptor else "RDKit SDMolSupplier"),
        rdkit_version=rdBase.rdkitVersion,
        aromaticity_method=perceived["method"],
        n_aromatic_atoms=int(np.count_nonzero(perceived["atom_is_aromatic"])),
        n_aromatic_bonds=len(aromatic_bonds),
        unmapped_provider_hydrogen_bonds=sorted(extra_edges),
    )


def source_axis_maps(merged_system, parts, intervals):
    import numpy as np

    maps = {}
    for axis in ("group_index", "chain_index"):
        indices = []
        for source, positions in zip(parts, intervals, strict=True):
            origin = source.topology.atoms[axis].to_numpy(dtype=np.int64, na_value=-1)
            merged = (
                merged_system.topology.atoms[axis]
                .iloc[positions]
                .to_numpy(dtype=np.int64, na_value=-1)
            )
            defined = origin >= 0
            source_size = source.get(**{f"n_{axis.removesuffix('_index')}s": True})
            axis_map = np.full(source_size or 0, -1, dtype=np.int64)
            unique, first = np.unique(origin[defined], return_index=True)
            targets = merged[defined][first]
            if np.any(targets < 0) or np.unique(targets).size != len(targets):
                raise ValueError(f"The merge did not preserve the {axis} source axis.")
            axis_map[unique] = targets
            np.testing.assert_array_equal(axis_map[origin[defined]], merged[defined])
            indices.append(axis_map.tolist())
        maps[f"source_to_output_{axis.removesuffix('_index')}_indices"] = indices
    return maps


def main():
    import numpy as np

    import molsysmt as msm
    from molsysmt import pyunitwizard as puw

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_directory", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    paths = [args.source_directory / name for name, _ in SOURCES]
    for path, (_, expected) in zip(paths, SOURCES, strict=True):
        if file_digest(path) != expected:
            raise ValueError(f"Source SHA-256 mismatch for {path.name}.")
    if (
        args.output.exists()
        or args.output.is_symlink()
        or args.output.suffix != ".h5msm"
    ):
        raise ValueError("Provide a new .h5msm output path.")

    receptor, receptor_provenance = aromatic_part(paths[0], is_receptor=True)
    ligand, ligand_provenance = aromatic_part(paths[1], is_receptor=False)
    complex_molsys = msm.merge([receptor, ligand])
    n_receptor, n_ligand = receptor.get_n_atoms(), ligand.get_n_atoms()
    n_atoms = n_receptor + n_ligand
    receptor_indices = np.arange(n_receptor)
    ligand_indices = np.arange(n_receptor, n_atoms)
    state_index = complex_molsys.chemical_states.reference_chemical_state_index
    coordinates = np.concatenate(
        [
            puw.get_value(system.structures.coordinates, to_unit="nm")
            for system in (receptor, ligand)
        ],
        axis=1,
    )
    np.testing.assert_array_equal(
        puw.get_value(complex_molsys.structures.coordinates, to_unit="nm"), coordinates
    )
    analysis = msm.interactions.pi_pi.get_pi_pi_interactions(
        complex_molsys,
        selection=receptor_indices,
        selection_2=ligand_indices,
        selection_mode="between",
        structure_indices=0,
        chemical_state=state_index,
        pbc=False,
        assume_complete_connectivity=True,
        distance_threshold="0.55 nm",
        angle_threshold="30 degrees",
        offset_threshold="0.20 nm",
        planarity_threshold="0.02 nm",
    )
    np.testing.assert_array_equal(analysis.evaluated_structure_indices, [0])
    if analysis.n_interactions != 1:
        raise ValueError(
            f"The frozen geometry should produce one observation, found {analysis.n_interactions}."
        )

    source_axes = source_axis_maps(
        complex_molsys, [receptor, ligand], [receptor_indices, ligand_indices]
    )

    report = dict(
        schema="molsysmt.1iep_aromaticity_receiving@1",
        molsysmt_version=msm.__version__,
        scope="aromaticity and pi-pi geometry",
        output_structure_index=0,
        source_structure_indices=[0, 0],
        source_to_output_atom_indices=[receptor_indices, ligand_indices],
        sources=[receptor_provenance, ligand_provenance],
        **source_axes,
    )
    complex_molsys.chemical_states.append_preparation_history(
        [
            dict(
                schema="molsysmt.preparation_record@1",
                index_scope="operation",
                output=dict(
                    n_atoms=n_atoms,
                    n_bonds=complex_molsys.get(n_bonds=True),
                    chemical_state_index=state_index,
                ),
                report=report,
            )
        ],
        chemical_state=state_index,
    )
    complex_molsys.interactions = {ANALYSIS: analysis}

    msm.h5msm.write(complex_molsys, args.output)
    recovered = msm.h5msm.read(args.output)
    np.testing.assert_array_equal(
        puw.get_value(recovered.structures.coordinates, to_unit="nm"), coordinates
    )
    assert recovered.get(bonded_atom_pairs=True) == complex_molsys.get(
        bonded_atom_pairs=True
    )
    np.testing.assert_array_equal(
        recovered.get(atom_is_aromatic=True),
        complex_molsys.get(atom_is_aromatic=True),
    )
    np.testing.assert_array_equal(
        recovered.get(element="bond", bond_is_aromatic=True),
        complex_molsys.get(element="bond", bond_is_aromatic=True),
    )
    restored = recovered.interactions[ANALYSIS]
    np.testing.assert_array_equal(
        restored.occurrence_relations, analysis.occurrence_relations
    )
    np.testing.assert_array_equal(restored.evaluated_structure_indices, [0])
    np.testing.assert_array_equal(restored.occurrence_structures, [0])
    for key in analysis.measurements:
        np.testing.assert_array_equal(
            restored.measurements[key], analysis.measurements[key]
        )
    history = recovered.chemical_states.get_preparation_history()[-1]["report"]
    for i, (path, (_, expected)) in enumerate(zip(paths, SOURCES, strict=True)):
        assert history["sources"][i]["source_sha256"] == file_digest(path) == expected
        for axis in ("atom", "group", "chain"):
            key = f"source_to_output_{axis}_indices"
            np.testing.assert_array_equal(history[key][i], report[key][i])
    print(
        f"{n_atoms} atoms | 1 structure | {restored.n_interactions} pi-pi observation"
    )
    print(
        "Provider aromatic atom/bond counts:",
        [
            (source["n_aromatic_atoms"], source["n_aromatic_bonds"])
            for source in report["sources"]
        ],
    )
    print(
        "Measurements:",
        {key: list(value) for key, value in restored.measurements.items()},
    )
    print("H5MSM SHA-256:", file_digest(args.output))


if __name__ == "__main__":
    main()
