"""Import the exposed OpenMM inventory without running a force-field builder."""

from molsysmt._private.variables import is_all
from molsysmt._recorda import record_conversion_result
from molsysmt.form._gromacs_inventory import assign_occurrences


def _occurrences(item):
    # OpenMM's GROMACS parser creates one Chain per molecule occurrence.
    # Require the parser's ordered declarations and matching particle counts.
    # This convention does not apply to a generic openmm.Topology.
    ordered = getattr(item, "_molecules", None)
    templates = getattr(item, "_moleculeTypes", None)
    if not ordered or not templates:
        return None
    chains = iter(item.topology.chains())
    result = []
    for name, count in ordered:
        template = templates.get(name)
        if template is None or not hasattr(template, "atoms"):
            return None
        for _ in range(count):
            chain = next(chains, None)
            if chain is None or sum(1 for _ in chain.atoms()) != len(template.atoms):
                return None
            result.append((name, sum(1 for _ in chain.residues())))
    return result if result and next(chains, None) is None else None


def read_native(item, atom_indices, structure_indices, *, topology_only):
    from molsysmt.form.openmm_Topology._read_native import read_native as from_topology
    from molsysmt.form.openmm_Topology._selection import retained_atoms
    from molsysmt.form.openmm_Topology.get_structural_attributes import (
        get_box_from_system,
    )
    from molsysmt.native import Structures

    atoms = retained_atoms(item.topology, atom_indices, read_native)
    system = from_topology(
        item.topology,
        get_missing_bonds=False,
        retained_for_report=atoms,
        assign_hierarchy=lambda top: assign_occurrences(
            top, _occurrences(item), source="openmm_molecule_list"
        ),
    )
    top = system.topology
    # OpenMM exposes a bond list, but it need not include constraints
    # from the input. Do not fill in missing edges from residue names.
    system.chemical_states._states[0].connectivity_completeness = "partial"
    if topology_only:
        result = top.extract(atom_indices=atoms, copy_if_all=False, skip_digestion=True)
        n_atoms = result.n_atoms
    else:
        box = get_box_from_system(item.topology, skip_digestion=True)
        system.structures = Structures(box=box)
        result = system
        if not is_all(atoms) or not is_all(structure_indices):
            result = system.extract(
                atom_indices=atoms,
                structure_indices=structure_indices,
                skip_digestion=True,
            )
        n_atoms = result.topology.n_atoms
    record_projection(
        item, "molsysmt.Topology" if topology_only else "molsysmt.MolSys", n_atoms
    )
    return result


def record_projection(item, target, n_atoms):
    record_conversion_result(
        "openmm_gromacs_projection",
        target=target,
        n_selected_atoms=n_atoms,
        n_source_atoms=item.topology.getNumAtoms(),
        force_field_parameters_transferred=False,
        source_has_box=item.topology.getPeriodicBoxVectors() is not None,
        bond_source="openmm.Topology",
        inferred_bonds=False,
    )
