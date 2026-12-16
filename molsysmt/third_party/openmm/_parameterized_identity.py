"""Capture the immediate prepared source and the exact OpenMM export separately."""

import json
from hashlib import sha256

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt.chemical_states._chemical_graph import chemical_graph_digest
from molsysmt.molecular_mechanics._amber_parameter_identity import (
    map_sha256,
    system_sha256,
)

SCHEMA = "molsysmt.openmm_parameterization_identity@1"
DIGESTS = (
    "chemistry_sha256",
    "source_coordinates_nm_sha256",
    "scope_sha256",
    "coordinates_nm_sha256",
    "atom_map_sha256",
    "immediate_map_sha256",
    "topology_sha256",
    "system_sha256",
    "recipe_sha256",
)


def _json_value(value):
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, np.ndarray) and not np.ma.is_masked(value):
        return value.tolist()
    raise TypeError("Unsupported value in the parameterization identity.")


def _digest(value):
    return sha256(
        json.dumps(
            value,
            default=_json_value,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode()
    ).hexdigest()


def _table(frame):
    if frame is None:
        return None
    return frame.astype(object).where(frame.notna(), None).to_dict(orient="list")


def _chemistry(source, index):
    # Include native labels and stored force-field assignments as well as the
    # chemical graph. The System digest covers the actual mechanical charges.
    topology = source.topology
    return _digest(
        dict(
            graph=chemical_graph_digest(source, index, include_template_names=True),
            atom_ids=topology.atoms["atom_id"].tolist(),
            groups=_table(topology.groups),
            chains=_table(topology.chains),
            state_id=source.chemical_states._resolve_chemical_state(index).state_id,
            atoms_ff=_table(getattr(source.molecular_mechanics, "atoms_ff", None)),
        )
    )


def _recipe(report):
    fields = (
        "schema",
        "group_templates",
        "forcefield",
        "water_model",
        "implicit_solvent",
        "non_bonded_method",
        "constraints",
        "rigid_water",
        "remove_cm_motion",
        "reaction_field_dielectric",
        "recipe_files",
        "parameter_files",
        "software",
    )
    recipe = {name: report[name] for name in fields}
    if "rigid_water_scope" in report:
        recipe["rigid_water_scope"] = report["rigid_water_scope"]
    # Typed index/name pairs keep integer keys distinct from textual IDs.
    recipe["group_templates"] = sorted(recipe["group_templates"].items())
    cutoff = report["cutoff_distance"]
    if cutoff is not None and (
        not puw.is_quantity(cutoff)
        or not puw.check(puw.get_unit(cutoff), dimensionality={"[L]": 1})
        or np.ndim(puw.get_value(cutoff)) != 0
    ):
        raise ValueError("Invalid recipe cutoff.")
    recipe["cutoff_nm"] = (
        None if cutoff is None else float(puw.get_value(cutoff, to_unit="nm"))
    )
    return _digest(recipe)


def _topology(topology):
    from openmm import unit

    box = topology.getPeriodicBoxVectors()
    return _digest(
        dict(
            state=topology._molsysmt_chemical_state_index,
            chains=[(c.index, c.id) for c in topology.chains()],
            groups=[
                (r.index, r.chain.index, r.id, r.name, r.insertionCode)
                for r in topology.residues()
            ],
            atoms=[
                (
                    a.index,
                    a.residue.index,
                    a.id,
                    a.name,
                    None if a.element is None else a.element.symbol,
                    getattr(a, "formalCharge", None),
                )
                for a in topology.atoms()
            ],
            bonds=[
                (b[0].index, b[1].index, str(b.type), b.order) for b in topology.bonds()
            ],
            box_nm=None
            if box is None
            else np.asarray(box.value_in_unit(unit.nanometer)),
        )
    )


def _coordinates(value, size):
    from ._particle_axis import coordinates_nm

    return sha256(coordinates_nm(value, size).tobytes()).hexdigest()


def fingerprint(source, model):
    from openmm import System
    from openmm.app import Topology

    if not isinstance(model["system"], System) or not isinstance(
        model["topology"], Topology
    ):
        raise TypeError("Missing OpenMM model.")
    report = model["report"]
    structure = report["structure_index"]
    state = report["chemical_state_index"]
    for index, count in (
        (structure, source.structures.n_structures),
        (state, source.chemical_states.n_chemical_states),
    ):
        if type(index) is not int or not 0 <= index < count:
            raise ValueError("Invalid parameterization scope.")
    association = source._get_structure_chemical_state_indices([structure]).to_numpy(
        dtype=object, na_value=None
    )
    box = source.structures.get_box(structure_indices=[structure])
    mapping = report["atom_map"]
    return dict(
        chemistry_sha256=_chemistry(source, state),
        source_coordinates_nm_sha256=_coordinates(
            source.structures.get_coordinates(structure_indices=[structure]),
            source.topology.n_atoms,
        ),
        scope_sha256=_digest(
            dict(
                structure=structure,
                state=state,
                association=association,
                reference=source.chemical_states.reference_chemical_state_index,
                box_nm=None if box is None else puw.get_value(box, to_unit="nm"),
            )
        ),
        coordinates_nm_sha256=_coordinates(
            model["coordinates"], model["system"].getNumParticles()
        ),
        atom_map_sha256=map_sha256(mapping),
        immediate_map_sha256=_digest(
            dict(
                mapping=mapping,
                particle_order=report["particle_order"],
                omitted_atom_indices=report["omitted_atom_indices"],
                n_mapped_bonds=report["n_mapped_bonds"],
            )
        ),
        topology_sha256=_topology(model["topology"]),
        system_sha256=system_sha256(model["system"]),
        recipe_sha256=_recipe(report),
    )
