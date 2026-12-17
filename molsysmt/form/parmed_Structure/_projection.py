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


def projection_facts(item, retained, target):
    """Count selected source evidence, independently of unused parameter tables."""
    openmm = target in {"openmm.Topology", "openmm.Modeller"}
    engine = openmm or target in {"mdtraj.Topology", "mdtraj.Trajectory"}
    if not engine and target not in {
        "molsysmt.MolSys",
        "molsysmt.Topology",
        "molsysmt.Structures",
    }:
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
    charges = labels = 0
    types = Counter()
    overrides = set()
    for i, atom in enumerate(item.atoms):
        if retained is not None and i not in retained:
            continue
        if (atom.residue.insertion_code or "").strip():
            insertion_groups.add(atom.residue.idx)
        charges += assigned_partial_charge(atom) is not None
        labels += atom.type not in {None, ""}
        if atom.mass:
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
    omission = _engine_omission if engine else _native_omission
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

    return dict(
        atom_assignments_transferred=target == "molsysmt.MolSys",
        insertion_codes_transferred=openmm,
        n_insertion_codes=len(insertion_groups),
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


def record_projection(item, atom_indices, target):
    """Attach bounded evidence to the actual projection, without enabling capture."""
    from molsysmt._recorda import captures_outputs, record_conversion_result

    if captures_outputs():
        selected = None if is_all(atom_indices) else set(atom_indices)
        record_conversion_result(
            "parmed_projection",
            **projection_facts(item, selected, target),
        )
