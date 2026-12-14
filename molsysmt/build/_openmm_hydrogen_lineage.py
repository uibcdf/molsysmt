"""Verify the atom correspondence through OpenMM Modeller hydrogen addition."""

import numpy as np

from molsysmt._private.smonitor import StructuralInconsistencyError

_CALLER = "molsysmt.build.add_missing_hydrogens"


def _reject(reason):
    raise StructuralInconsistencyError(reason=reason, caller=_CALLER)


def _snapshot(modeller):
    from openmm.unit import nanometer

    topology = modeller.topology
    coordinates = np.asarray(modeller.positions.value_in_unit(nanometer))
    if (
        coordinates.shape != (topology.getNumAtoms(), 3)
        or not np.isfinite(coordinates).all()
    ):
        _reject("Hydrogen-addition lineage requires a complete finite coordinate axis.")
    atoms = sorted(topology.atoms(), key=lambda atom: atom.index)
    keys = [
        (atom.residue.index, atom.name, atom.element, tuple(coordinates[atom.index]))
        for atom in atoms
    ]
    return atoms, keys


def capture_source(molecular_system, modeller):
    """Check the exported OpenMM indices against the native atom inventory."""
    atoms, keys = _snapshot(modeller)
    inventory = molecular_system.topology.atoms
    if len(atoms) != len(inventory) or any(
        (atom.name, atom.id, atom.residue.index, atom.residue.chain.index)
        != (row.atom_name, row.atom_id, row.group_index, row.chain_index)
        for atom, row in zip(atoms, inventory.itertuples(index=False))
    ):
        _reject("Cannot verify the native-to-OpenMM atom axis for hydrogen addition.")
    if len(set(keys)) != len(keys):
        _reject(
            "Coincident atoms with identical labels in one group have ambiguous lineage."
        )
    return keys


def report(
    molecular_system, output, modeller, source_keys, variants, pH, placement_policy
):
    """Map fixed retained atoms and record each added hydrogen's bonded parent."""
    from openmm import version
    from openmm.app.element import hydrogen

    from molsysmt import __version__
    from molsysmt._private.scientific_attribution import credit_executed_software

    atoms, keys = _snapshot(modeller)
    inventory = output.topology.atoms
    if len(atoms) != len(inventory) or any(
        (atom.name, atom.id, atom.residue.index, atom.residue.chain.index)
        != (row.atom_name, row.atom_id, row.group_index, row.chain_index)
        for atom, row in zip(atoms, inventory.itertuples(index=False))
    ):
        _reject("Cannot verify the OpenMM-to-native atom axis for hydrogen addition.")

    indices_by_key = {key: index for index, key in enumerate(source_keys)}
    output_to_source = np.asarray(
        [indices_by_key.get(key, -1) for key in keys], dtype=np.int64
    )
    retained = np.flatnonzero(output_to_source >= 0)
    if len(retained) != len(source_keys) or len(set(output_to_source[retained])) != len(
        source_keys
    ):
        _reject(
            "OpenMM did not preserve a unique identity and coordinates for every input atom."
        )
    source_to_output = np.empty(len(source_keys), dtype=np.int64)
    source_to_output[output_to_source[retained]] = retained
    generated = np.flatnonzero(output_to_source < 0)

    neighbors = {index: [] for index in generated}
    for first, second in modeller.topology.bonds():
        if first.index in neighbors:
            neighbors[first.index].append(second.index)
        if second.index in neighbors:
            neighbors[second.index].append(first.index)
    parents = np.empty(len(generated), dtype=np.int64)
    for row, index in enumerate(generated):
        bonded = neighbors[index]
        if (
            atoms[index].element != hydrogen
            or len(bonded) != 1
            or output_to_source[bonded[0]] < 0
        ):
            _reject(
                "An OpenMM addition is not a hydrogen with one retained bonded parent."
            )
        parents[row] = bonded[0]

    credit_executed_software(
        "openmm",
        version.version,
        _CALLER,
        method="Modeller.addHydrogens",
        pH=float(pH),
    )
    return dict(
        schema="molsysmt.ph_hydrogen_addition@1",
        atom_map=dict(
            schema="molsysmt.atom_map@1",
            n_source_atoms=len(source_keys),
            n_output_atoms=len(atoms),
            source_to_output_atom_indices=source_to_output,
            output_to_source_atom_indices=output_to_source,
            source_atom_ids=molecular_system.topology.atoms["atom_id"].to_numpy(
                copy=True
            ),
            output_atom_ids=inventory["atom_id"].to_numpy(copy=True),
            parent_atom_pairs=np.column_stack((output_to_source[parents], generated)),
            generated_atom_ids=inventory["atom_id"].iloc[generated].to_numpy(copy=True),
        ),
        generated_output_atom_indices=generated,
        generated_parent_output_atom_indices=parents,
        generated_parent_source_atom_indices=output_to_source[parents],
        source_structure_indices=np.array([0], dtype=np.int64),
        source_chemical_state_index=molecular_system.chemical_states.reference_chemical_state_index,
        selected_group_variants=tuple(variants),
        placement_policy=placement_policy,
        method="OpenMM Modeller.addHydrogens",
        parameters={"pH": float(pH), "variants": "automatic"},
        software={"molsysmt": __version__, "openmm": version.version},
    )


def project_observations(source, output, report, policy):
    """Restore requested observations only after proving retained atom identity."""
    from molsysmt.native._atom_attribute_projection import (
        measurement_coverage,
        project_partial_atom_attribute,
    )

    fields = source.structures._frame_payload()
    mapping = report["atom_map"]
    for name in policy:
        if fields[name] is not None:
            projected = project_partial_atom_attribute(
                fields[name],
                mapping["n_output_atoms"],
                mapping["source_to_output_atom_indices"],
            )
            setattr(output.structures, name, projected)
    report["parameters"]["attribute_policy"] = dict(policy)
    report["structural_attributes"] = measurement_coverage(output.structures)
