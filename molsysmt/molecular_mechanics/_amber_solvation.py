"""Bind a periodic initial configuration to a dry AMBER carrier."""

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.atom_maps import map_sha256
from molsysmt._private.mechanical_identity import (
    chemistry_sha256,
    coordinates_nm_sha256,
)
from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError

from ._amber_explicit import compile_system, neutralization
from ._amber_parameter_identity import verified_amber_frame

SCHEMA = "molsysmt.solvated_amber_model@1"
POSITION_TOLERANCE_NM = 1e-10


def length_nm(value, name, caller):
    length = np.asarray(puw.get_value(value, to_unit="nm"))
    if length.shape or not np.isfinite(length) or length <= 0:
        raise ArgumentError(
            name, caller=caller, message="Supply a positive finite scalar length."
        )
    return float(length)


def pose(source, model, index, clearance, cutoff, count, caller):
    parent, xyz = verified_amber_frame(
        source, model, index, caller=caller, complete=True
    )
    if (
        source.chemical_states.n_chemical_states != 1
        or source.topology.groups["group_type"].isin(["water", "ion"]).any()
    ):
        raise ArgumentError(
            "molecular_system",
            caller=caller,
            message="Use one dry chemical state without pre-existing solvent or ions.",
        )
    n_ions, charge = neutralization(parent, count, caller)
    side = float(np.ptp(xyz, axis=0).max() + 2 * clearance)
    if not np.isfinite(side) or side <= 2 * cutoff:
        raise ArgumentError(
            "cutoff_distance",
            caller=caller,
            message="The cutoff must be smaller than half the cubic box length.",
        )
    return parent, xyz, n_ions, charge, side


def place(source, parent, index, clearance, n_ions, seed):
    from molsysmt.basic import extract, permute_atoms
    from molsysmt.build import solvate

    # Present the original AMBER order to the native solvation operation.
    single = extract(source, structure_indices=[index])
    ordered = permute_atoms(single, parent["atom_map"]["output_to_source_atom_indices"])
    return solvate(
        ordered,
        engine="MolSysMT",
        box_shape="cubic",
        clearance=puw.quantity(clearance, "nm"),
        water_model="TIP3P",
        n_cations=0,
        anion="Cl-",
        n_anions=n_ions,
        ionic_strength="0 molar",
        random_seed=seed,
    )


def _validate_axis(source, wet, order, n_ions, caller):
    """Verify the native solute prefix, solvent groups and actual bond endpoints."""
    from molsysmt.basic import get

    n = len(order)
    total = wet.topology.n_atoms
    n_waters, remainder = divmod(total - n - n_ions, 3)
    if (
        remainder
        or n_waters < 1
        or wet.structures.n_structures != 1
        or wet.chemical_states.n_chemical_states != 1
        or list(get(wet, structure_chemical_state_index=True)) != [0]
    ):
        raise StructuralInconsistencyError(
            "Invalid solvent inventory or chemical state.", caller=caller
        )
    atoms = wet.topology.atoms
    for col in ("atom_id", "atom_name", "atom_type", "isotope", "group_index"):
        a = source.topology.atoms[col].iloc[order].reset_index(drop=True)
        b = atoms[col].iloc[:n].reset_index(drop=True)
        if not a.astype("string").equals(b.astype("string")):
            raise StructuralInconsistencyError(f"Solute {col} changed.", caller=caller)
    groups = wet.topology.groups
    g = source.topology.n_groups
    for col in ("group_name", "group_id", "group_type"):
        if (
            not groups[col]
            .iloc[:g]
            .astype("string")
            .equals(source.topology.groups[col].astype("string"))
        ):
            raise StructuralInconsistencyError(f"Solute {col} changed.", caller=caller)
    first_ion = n + 3 * n_waters
    group_indices = atoms["group_index"].iloc[n:].to_numpy(dtype=np.int64)
    if (
        len(groups) != g + n_waters + n_ions
        or not np.array_equal(
            group_indices,
            np.r_[
                np.repeat(np.arange(g, g + n_waters), 3),
                np.arange(g + n_waters, len(groups)),
            ],
        )
        or groups.group_type.iloc[g:].tolist()
        != ["water"] * n_waters + ["ion"] * n_ions
        or atoms.atom_type.iloc[n:].tolist()
        != ["O", "H", "H"] * n_waters + ["Cl"] * n_ions
        or atoms.atom_name.iloc[n:].tolist()
        != ["O", "H1", "H2"] * n_waters + ["CL"] * n_ions
    ):
        raise StructuralInconsistencyError(
            "Water or chloride particle order changed.", caller=caller
        )

    def bonds(item):
        return (
            item.chemical_states._states[0]
            .bonds[["atom1_index", "atom2_index"]]
            .to_numpy(dtype=np.int64)
        )

    inverse = np.argsort(order)
    expected = inverse[bonds(source)]
    oxygen = np.arange(n, first_ion, 3)
    added = np.column_stack(
        (np.repeat(oxygen, 2), np.repeat(oxygen, 2) + np.tile([1, 2], n_waters))
    )

    def edges(pairs):
        a, b = np.sort(pairs, axis=1).T
        return np.sort(a * total + b)

    if not np.array_equal(edges(bonds(wet)), edges(np.vstack((expected, added)))):
        raise StructuralInconsistencyError(
            "Solvated bond endpoints disagree with the dry model or TIP3P.",
            caller=caller,
        )
    return n_waters


def materialize(source, wet, initial, request, caller):
    """Reconstruct the expected mechanics from trusted sources, never the submitted System."""
    from molsysmt.element.atom import compose_atom_maps
    from molsysmt.third_party.openmm._system_identity import system_sha256

    parent, xyz, n_ions, charge, side = initial
    order = parent["atom_map"]["output_to_source_atom_indices"]
    n = len(order)
    n_waters = _validate_axis(source, wet, order, n_ions, caller)
    history = wet.chemical_states.get_preparation_history()
    replacement = history[-1]["report"] if history else {}
    if (
        replacement.get("schema") != "molsysmt.ion_replacement@1"
        or replacement["random"]["seed"] != str(request["random_seed"])
        or replacement["added"]
        != dict(cation=0, anion=n_ions, salt_pairs=0, total=n_ions)
        or replacement["solvation"]["engine"] != "MolSysMT"
        or replacement["solvation"]["water_model"] != "TIP3P"
    ):
        raise StructuralInconsistencyError(
            "The solvent placement history disagrees with the request.", caller=caller
        )
    total = wet.topology.n_atoms
    positions = np.asarray(
        puw.get_value(wet.structures.coordinates, to_unit="nm"), dtype=float
    )
    box = np.asarray(puw.get_value(wet.structures.box, to_unit="nm"), dtype=float)
    if (
        positions.shape != (1, total, 3)
        or not np.isfinite(positions).all()
        or box.shape != (1, 3, 3)
        or not np.allclose(box[0], np.eye(3) * side, atol=POSITION_TOLERANCE_NM, rtol=0)
    ):
        raise StructuralInconsistencyError(
            "Incorrect cubic box or particle coordinates.", caller=caller
        )
    translation = positions[0, 0] - xyz[0]
    error = float(np.abs(positions[0, :n] - translation - xyz).max())
    if error > POSITION_TOLERANCE_NM:
        raise StructuralInconsistencyError(
            "Solute moved beyond a single translation.", caller=caller
        )
    mapping = compose_atom_maps(
        [
            dict(
                schema="molsysmt.atom_map@1",
                n_source_atoms=n,
                n_output_atoms=total,
                output_to_source_atom_indices=np.pad(
                    order, (0, total - n), constant_values=-1
                ),
                source_to_output_atom_indices=parent["atom_map"][
                    "source_to_output_atom_indices"
                ],
            )
        ]
    )
    system, inheritance, effective = compile_system(
        parent, box[0], n_waters, n_ions, request["cutoff_nm"], caller
    )
    dry = parent["report"]
    report = dict(
        schema=SCHEMA,
        structure_index=request["structure_index"],
        chemical_state_index=dry["chemical_state_index"],
        request=request,
        ion_placement=replacement["random"],
        software=dry["software"],
        source_chemistry_sha256=chemistry_sha256(source, dry["chemical_state_index"]),
        source_coordinates_nm_sha256=coordinates_nm_sha256(xyz[np.argsort(order)]),
        source_system_sha256=dry["system_sha256"],
        source_topology_sha256=dry["topology_sha256"],
        source_atom_map_sha256=dry["atom_map_sha256"],
        source_charge_e=charge,
        chemistry_sha256=chemistry_sha256(wet, 0),
        coordinates_nm_sha256=coordinates_nm_sha256(positions),
        atom_map_sha256=map_sha256(mapping),
        system_sha256=system_sha256(system),
        translation_nm=translation.tolist(),
        box_nm=box[0].tolist(),
        max_abs_solute_error_nm=error,
        solute_tolerance_nm=POSITION_TOLERANCE_NM,
        additions=dict(
            water_particle_range=[n, n + 3 * n_waters],
            chloride_particle_range=[n + 3 * n_waters, total],
        ),
        effective=effective,
        inheritance=inheritance,
    )
    return dict(
        molecular_system=wet,
        coordinates=wet.structures.coordinates,
        system=system,
        atom_map=mapping,
        report=report,
    )
