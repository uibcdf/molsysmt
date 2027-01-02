"""Inspect ParmEd source assignments without constructing a target or a System."""

from collections import Counter

from molsysmt._private.variables import is_all

from ._chemical_state import _engine_omission, _native_omission
from ._mechanical import assigned_partial_charge


def _has_lj(atom):
    # As for charges, numeric getters fall back to zero even for absent data.
    return any(
        getattr(atom, field, None) is not None
        for field in ("_rmin", "_epsilon", "_rmin14", "_epsilon14")
    ) or any(
        getattr(atom.atom_type, field, None) is not None
        for field in ("rmin", "epsilon", "rmin_14", "epsilon_14")
    )


FILE_TARGETS = {"file:pdb", "file:mol2", "file:psf"}


def _file_facts(item, retained, target, structure_indices):
    """Inspect the file's numbering rules and decimal fields on the selected atoms."""
    groups = {}
    n_atoms = 0
    serial = 1
    renumbered = rounded_charges = rounded_masses = zero_masses = 0
    nonzero = False
    for i, atom in enumerate(item.atoms):
        if retained is not None and i not in retained:
            continue
        n_atoms += 1
        groups[atom.residue] = None
        renumbered += atom.number != serial
        serial += 1 + (len(atom.other_locations) if target == "file:pdb" else 0)
        if target != "file:pdb":
            charge = assigned_partial_charge(atom)
            if charge is not None:
                nonzero |= charge != 0
                rounded_charges += round(charge, 6) != charge
        if target == "file:psf":
            mass = float(atom.mass)
            rounded_masses += round(mass, 4) != mass
            zero_masses += round(mass, 4) == 0
    if target == "file:mol2":
        changed_groups = sum(g.number != i for i, g in enumerate(groups, 1))
    elif target == "file:psf" and groups and next(iter(groups)).number <= 0:
        changed_groups = len(groups)
    else:
        changed_groups = 0
    from .get_structural_attributes import _read_coordinates

    dropped_poses = 0
    if target == "file:mol2" and is_all(structure_indices):
        # ParmEd.get_coordinates can discard the stored ensemble after
        # an atom edit. A preflight must leave the caller's storage alone.
        coords = getattr(item, "_coordinates", None)
        if coords is not None:
            dropped_poses = max(0, len(coords) - 1)
    return dict(
        n_atoms=n_atoms,
        n_omitted_mol2_structures=dropped_poses,
        n_renumbered_atoms=renumbered,
        n_renumbered_groups=changed_groups,
        n_changed_chain_labels=sum(
            (g.segid or g.chain or "SYS") != g.chain for g in groups
        )
        if target == "file:psf"
        else 0,
        n_rounded_charges=rounded_charges,
        n_rounded_masses=rounded_masses,
        n_zero_masses=zero_masses,
        writes_charge_column=target == "file:psf"
        or (target == "file:mol2" and nonzero),
        omits_coordinates=target == "file:psf" and _read_coordinates(item) is not None,
        omits_box=target == "file:psf" and item.box is not None,
    )


def projection_facts(item, retained, target, structure_indices="all"):
    """Count selected source evidence, independently of unused parameter tables."""
    openmm = target in {"openmm.Topology", "openmm.Modeller"}
    engine = openmm or target in {"mdtraj.Topology", "mdtraj.Trajectory"}
    if (
        not engine
        and target not in FILE_TARGETS
        and target
        not in {
            "molsysmt.MolSys",
            "molsysmt.Topology",
            "molsysmt.Structures",
        }
    ):
        return None
    parameters = Counter()
    # Nondefault pair rules are explicit source settings, even if the
    # selected graph has no additional pair records.
    if (len(item.atoms) if retained is None else len(retained)) >= 2:
        if item.nrexcl != 3:
            parameters["nrexcl"] = 1
        if item.combining_rule != "lorentz":
            parameters["combining_rule"] = 1
    insertion_groups = set()
    segment_groups = set()
    charges = labels = 0
    types = Counter()
    overrides = set()
    for i, atom in enumerate(item.atoms):
        if retained is not None and i not in retained:
            continue
        if (atom.residue.insertion_code or "").strip():
            insertion_groups.add(atom.residue.idx)
        if (atom.residue.segid or "").strip():
            segment_groups.add(atom.residue.idx)
        charges += assigned_partial_charge(atom) is not None
        labels += atom.type not in {None, ""}
        if atom.mass and target != "file:psf":
            parameters["particle_mass"] += 1
        if _has_lj(atom):
            parameters["lennard_jones_parameters"] += 1
        if getattr(atom.atom_type, "name", None) is not None:
            name = atom.atom_type.name
            types[name] += 1
            for other in atom.atom_type.nbfix:
                overrides.add(tuple(sorted((name, other))))
        # ParmEd filters out graph partners and reports both directions.
        for other in atom.exclusion_partners:
            if i < other.idx and (retained is None or other.idx in retained):
                parameters["exclusions"] += 1

    for left, right in overrides:
        if types[left] and types[right] and (left != right or types[left] > 1):
            parameters["nbfix"] += 1

    omitted = Counter()
    omission = (
        _engine_omission if engine or target in FILE_TARGETS else _native_omission
    )
    for bond in item.bonds:
        if retained is not None and (
            bond.atom1.idx not in retained or bond.atom2.idx not in retained
        ):
            continue
        if bond.type is not None:
            parameters["bond_mechanical_parameters"] += 1
        label = omission(bond)
        if label:
            omitted[label] += 1

    carriers = 0
    for family, arity, field in (
        ("angles", 3, "angle_mechanical_parameters"),
        ("dihedrals", 4, "torsion_mechanical_parameters"),
        ("rb_torsions", 4, "torsion_mechanical_parameters"),
        ("impropers", 4, "improper_mechanical_parameters"),
        ("urey_bradleys", 2, "urey_bradleys"),
        ("cmaps", 5, "cmaps"),
        ("adjusts", 2, "exceptions"),
    ):
        for term in getattr(item, family):
            if term.type is None:
                continue
            if retained is not None and not all(
                getattr(term, f"atom{j}").idx in retained for j in range(1, arity + 1)
            ):
                continue
            parameters[field] += 1
            # Keep the same carrier count as the explicit ParmEd builder.
            # An adjustment table takes precedence over these flags.
            if family in {"dihedrals", "rb_torsions"} and not term.ignore_end:
                carriers += 1

    file_facts = (
        _file_facts(item, retained, target, structure_indices)
        if target in FILE_TARGETS
        else {}
    )
    return dict(
        **file_facts,
        atom_assignments_transferred=target == "molsysmt.MolSys"
        or target == "file:psf"
        or (
            target == "file:mol2"
            and (not charges or file_facts["writes_charge_column"])
        ),
        insertion_codes_transferred=openmm or target == "file:pdb",
        n_insertion_codes=len(insertion_groups),
        n_segment_labels=len(segment_groups),
        segment_labels_transferred=target
        in {"mdtraj.Topology", "mdtraj.Trajectory", "file:psf"},
        n_assigned_charges=charges,
        n_atom_ff_types=labels,
        omitted_parameters=dict(parameters),
        omitted_relationships=dict(omitted),
        n_14_carriers=carriers,
        explicit_adjustments_take_precedence=bool(item.adjusts),
        nrexcl=item.nrexcl,
        combining_rule=item.combining_rule,
    )


def construction_assignments(item):
    """Identify force-field inputs a fresh OpenMM construction would replace."""
    facts = projection_facts(item, None, "molsysmt.MolSys")
    if facts["n_atom_ff_types"]:
        yield "atom_ff_type"
    # The generic charge query already covers assigned zero. Ordinary
    # structure readers also provide elemental masses without a force field.
    for field in facts["omitted_parameters"]:
        if field != "particle_mass":
            yield field


def record_projection(item, atom_indices, target, structure_indices="all"):
    """Attach bounded evidence to the actual projection, without enabling capture."""
    from molsysmt._recorda import captures_outputs, record_conversion_result

    if captures_outputs():
        selected = None if is_all(atom_indices) else set(atom_indices)
        record_conversion_result(
            "parmed_projection",
            **projection_facts(item, selected, target, structure_indices),
        )


def file_issues(facts, target):
    """Distinguish field omission, renumbering and finite decimal precision."""
    from molsysmt.basic.conversion_report import ConversionIssue

    for key, field, scope, reason in (
        ("n_renumbered_atoms", "atom_id", "topology", "assigns new atom serials"),
        ("n_renumbered_groups", "group_id", "topology", "renumbers groups"),
        (
            "n_changed_chain_labels",
            "chain_id",
            "topology",
            "uses segment IDs in place of chain labels",
        ),
        (
            "n_rounded_charges",
            "partial_charge",
            "molecular_mechanics",
            "rounds partial charges to six decimal places",
        ),
        (
            "n_rounded_masses",
            "particle_mass",
            "molecular_mechanics",
            "rounds particle masses to four decimal places",
        ),
        (
            "n_zero_masses",
            "atom_type",
            "topology",
            "writes zero masses, preventing reliable element recovery from mass",
        ),
        (
            "n_omitted_mol2_structures",
            "coordinates",
            "structures",
            "writes only the first requested structure",
        ),
        ("omits_coordinates", "coordinates", "structures", "omits coordinates"),
        ("omits_box", "box", "structures", "omits the periodic cell"),
    ):
        if facts[key]:
            yield ConversionIssue(
                attribute=field,
                scope=scope,
                kind="adapter_limitation",
                reason=f"The {target} writer {reason}.",
            )
    if target == "file:pdb":
        return
    n = facts["n_assigned_charges"]
    if n != facts["n_atoms"] and (n or target == "file:psf"):
        yield ConversionIssue(
            attribute="partial_charge",
            scope="molecular_mechanics",
            kind="adapter_limitation",
            reason="The writer cannot supply missing partial charges.",
        )
    elif n and not facts["writes_charge_column"]:
        yield ConversionIssue(
            attribute="partial_charge",
            scope="molecular_mechanics",
            kind="adapter_limitation",
            reason="ParmEd writes NO_CHARGES for an all-zero MOL2 column.",
        )
    if target == "file:psf" and facts["n_atom_ff_types"] != facts["n_atoms"]:
        yield ConversionIssue(
            attribute="atom_ff_type",
            scope="molecular_mechanics",
            kind="adapter_limitation",
            reason="PSF requires an assigned atom type for each selected atom.",
        )
