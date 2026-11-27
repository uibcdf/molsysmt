"""Prepare the dependent sites of declared explicit-water templates."""

import numpy as np

from molsysmt._private.smonitor import (
    NotImplementedMethodError,
    StructuralInconsistencyError,
)

CALLER = "molsysmt.build.add_missing_virtual_sites"

# ForceField residue names, generated site names and original model references.
TEMPLATES = {
    ("AMBER14", "TIP4P-EW"): ("HOH", ("M",), "horn_2004_tip4pew"),
    ("CHARMM36", "TIP5P"): ("TIP5", ("LP1", "LP2"), "mahoney_2000_tip5p"),
}

_SITE_ATOL_NM = 1e-6


def _water_inventory(source, water_groups, site_names):
    """Find ordered O/H triplets and the compatible extra sites already declared."""
    atoms = source.topology.atoms
    selected = atoms["group_index"].isin(water_groups)
    triplets, existing = [], []
    for group, rows in atoms[selected].groupby("group_index", sort=True):
        elements = rows["atom_type"]
        oxygens = rows.index[elements == "O"].tolist()
        hydrogens = rows.index[elements == "H"].tolist()
        extra = rows[elements.isna()]
        names = extra["atom_name"]
        if (
            len(oxygens) != 1
            or len(hydrogens) != 2
            or len(rows) != 3 + len(extra)
            or names.duplicated().any()
            or not names.isin(site_names).all()
            or rows.loc[oxygens + hydrogens, "atom_name"].isin(site_names).any()
        ):
            raise StructuralInconsistencyError(
                reason=f"Water group index {group} needs one O, two H and only the "
                f"requested template's elementless sites {site_names}.",
                caller=CALLER,
            )
        triplets.append(oxygens + hydrogens)
        existing.append(dict(zip(names, extra.index)))
    if len(triplets) != len(water_groups):
        raise StructuralInconsistencyError(
            reason="A declared water group has no atoms.", caller=CALLER
        )

    triplets = np.asarray(triplets, dtype=np.int64)
    bonds = source.chemical_states._get_chemical_state_bonds()
    pairs = bonds[["atom1_index", "atom2_index"]].to_numpy(dtype=np.int64)
    expected = np.sort(
        np.column_stack((np.repeat(triplets[:, 0], 2), triplets[:, 1:].ravel())),
        axis=1,
    )
    actual = np.sort(pairs[selected.to_numpy()[pairs].any(axis=1)], axis=1)
    if not np.array_equal(
        actual[np.lexsort(actual.T)], expected[np.lexsort(expected.T)]
    ):
        raise StructuralInconsistencyError(
            reason="Each water group must have its two declared O–H bonds and no other bonds.",
            caller=CALLER,
        )
    return triplets, existing


def _validate_water_geometry(xyz, triplets, box):
    from molsysmt import pyunitwizard as puw
    from molsysmt._private.pbc_validation import validate_box_array
    from molsysmt.pbc._whole_participants import require_whole_participants

    sides = xyz[triplets[:, 1:]] - xyz[triplets[:, :1]]
    area = np.linalg.norm(np.cross(sides[:, 0], sides[:, 1]), axis=1)
    scale = np.prod(np.linalg.norm(sides, axis=-1), axis=1)
    if not np.isfinite(area).all() or np.any(area <= 1e-12 * scale):
        raise StructuralInconsistencyError(
            reason="Virtual-site placement requires a nondegenerate O–H–H geometry.",
            caller=CALLER,
        )
    if box is not None:
        cell = validate_box_array(puw.get_value(box, to_unit="nm"), 1, caller=CALLER)
        indices = triplets.ravel()
        try:
            require_whole_participants(
                xyz, cell[0], np.arange(0, len(indices) + 1, 3), indices, CALLER
            )
        except NotImplementedMethodError as error:
            raise StructuralInconsistencyError(
                reason="Water is split across periodic images. Supply whole waters before adding sites.",
                caller=CALLER,
            ) from error


def _modeller_positions(water_coordinates, template, site_names, resources):
    """Run one OpenMM calculation on the isolated waters, with exact index order."""
    from openmm import app, unit

    topology = app.Topology()
    chain = topology.addChain()
    for _ in water_coordinates:
        residue = topology.addResidue(template, chain)
        oxygen = topology.addAtom("O", app.element.oxygen, residue)
        for name in ("H1", "H2"):
            hydrogen = topology.addAtom(name, app.element.hydrogen, residue)
            topology.addBond(oxygen, hydrogen)
    modeller = app.Modeller(
        topology, unit.Quantity(water_coordinates.reshape(-1, 3), unit.nanometer)
    )
    forcefield = app.ForceField(*resources)
    try:
        modeller.addExtraParticles(
            forcefield, residueTemplates=dict.fromkeys(topology.residues(), template)
        )
    except ValueError as error:
        raise StructuralInconsistencyError(
            reason=f"OpenMM could not match the requested water template: {error}",
            caller=CALLER,
        ) from error

    names = ("O", "H1", "H2", *site_names)
    elements = (app.element.oxygen, app.element.hydrogen, app.element.hydrogen)
    expected = tuple(zip(names, (*elements, *([None] * len(site_names)))))
    positions = np.asarray(modeller.positions.value_in_unit(unit.nanometer))
    if (
        positions.shape != (len(water_coordinates) * len(names), 3)
        or not np.isfinite(positions).all()
        or any(
            tuple((atom.name, atom.element) for atom in residue.atoms()) != expected
            for residue in modeller.topology.residues()
        )
    ):
        raise StructuralInconsistencyError(
            reason="OpenMM returned an unexpected water-site inventory or coordinates.",
            caller=CALLER,
        )
    positions = positions.reshape(len(water_coordinates), len(names), 3)
    if not np.array_equal(positions[:, :3], water_coordinates):
        raise StructuralInconsistencyError(
            reason="OpenMM did not retain the input water coordinate axis.",
            caller=CALLER,
        )
    return positions[:, 3:]


def missing_sites(source, xyz, water_groups, template, site_names, resources):
    """Return only new sites. Existing sites must agree with the same geometry."""
    triplets, existing = _water_inventory(source, water_groups, site_names)
    _validate_water_geometry(xyz, triplets, source.structures.box)
    positions = _modeller_positions(xyz[triplets], template, site_names, resources)
    additions = []
    for group, stored, sites in zip(water_groups, existing, positions):
        for name, position in zip(site_names, sites):
            source_index = stored.get(name)
            if source_index is None:
                additions.append((group, name, position[None], None))
            elif not np.allclose(
                xyz[source_index], position, rtol=0, atol=_SITE_ATOL_NM
            ):
                raise StructuralInconsistencyError(
                    reason=f"Existing site {name} in water group index {group} does not "
                    "agree with the requested template and current O/H coordinates.",
                    caller=CALLER,
                )
    return additions
