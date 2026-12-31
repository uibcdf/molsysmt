"""Shared declarations and assigned-value boundaries for deposited structures."""

from molsysmt._private.variables import is_all

_WHOLE = {"mmcif.PdbxContainers.DataContainer", "file:bcif", "file:pdb"}
_WHOLE_TARGETS = {
    "string:pdb_id": _WHOLE
    | {"string:pdb_id", "file:cif", "file:bcif.gz", "file:cif.gz", "file:fasta"},
    "string:alphafold_id": _WHOLE | {"string:alphafold_id", "string:amino_acids_1"},
}


def unsupported_entry_axis(source, target, selection, structure_indices, options):
    """Reject whole-resource targets before evaluating a remote selection."""
    if not isinstance(source, str) or source not in _WHOLE_TARGETS:
        return None
    from molsysmt._private.conversion_route import canonical_target_form

    target = canonical_target_form(target)
    if target not in _WHOLE_TARGETS[source]:
        return None
    for field, scope, value in (
        ("selection", "topology", selection),
        ("atom_indices", "topology", options.get("atom_indices", "all")),
        ("structure_indices", "structures", structure_indices),
    ):
        if not is_all(value):
            return field, scope, f"{target} requires a whole entry from {source}."
    return None


def require_whole_entry(atom_indices, structure_indices, *, form):
    if not (is_all(atom_indices) and is_all(structure_indices)):
        from molsysmt._private.smonitor import NotImplementedMethodError

        raise NotImplementedMethodError(
            method=form,
            message="This target represents the entire entry. Convert to MolSys to select a subset.",
        )


def entry_attributes():
    """Keep the existing capability set for remote entry identifiers."""
    return _attributes("partial_charge")


def cif_attributes():
    """Local files and parsed PDBx tables expose the same inventory and chemistry."""
    return _attributes(
        "isotope",
        "connectivity_completeness",
        "bond_is_aromatic",
        "bond_is_conjugated",
        "bond_evidence",
    )


def _attributes(*extra):
    """Each adapter owns its own declaration mapping."""
    from molsysmt.attribute.attributes import attributes

    supported = {
        "atom_index",
        "atom_id",
        "atom_name",
        "atom_type",
        "group_index",
        "group_id",
        "group_name",
        "group_type",
        "component_index",
        "component_id",
        "component_name",
        "component_type",
        "molecule_index",
        "molecule_id",
        "molecule_name",
        "molecule_type",
        "chain_index",
        "chain_id",
        "chain_name",
        "chain_type",
        "entity_index",
        "entity_id",
        "entity_name",
        "entity_type",
        "n_atoms",
        "n_groups",
        "n_components",
        "n_molecules",
        "n_chains",
        "n_entities",
        "n_amino_acids",
        "n_nucleotides",
        "n_ions",
        "n_waters",
        "n_small_molecules",
        "n_peptides",
        "n_proteins",
        "n_dnas",
        "n_rnas",
        "n_lipids",
        "n_polysaccharides",
        "n_saccharides",
        "bond_index",
        "bond_type",
        "bond_order",
        "bonded_atoms",
        "bonded_atom_pairs",
        "inner_bond_index",
        "inner_bonded_atoms",
        "inner_bonded_atom_pairs",
        "n_bonds",
        "n_inner_bonds",
        "structure_index",
        "structure_id",
        "time",
        "box",
        "box_shape",
        "box_angles",
        "box_lengths",
        "box_volume",
        "coordinates",
        "velocities",
        "n_structures",
        "occupancy",
        "b_factor",
        "alternate_location",
        "bioassembly",
        "n_bioassemblies",
        "formal_charge",
        *extra,
    }
    return {name: name in supported for name in attributes}


def has_cif_attribute(item, attribute, include_none, attributes, read):
    """Distinguish local support from assigned values on the selected first block."""
    if include_none or not attributes.get(attribute):
        return attributes.get(attribute, False)
    if attribute in {"time", "velocities"}:
        return False
    from .mmcif_PdbxContainers_DataContainer.has_attribute import has_attribute

    return has_attribute(
        read(item, skip_digestion=True), attribute, skip_digestion=True
    )


def has_entry_attribute(molecular_system, attribute, include_none, attributes, entry):
    """Read inexpensive model metadata before requiring the full inventory."""
    if include_none or not attributes.get(attribute):
        return attributes.get(attribute, False)
    if attribute in {"time", "velocities", "partial_charge"}:
        return False

    if attribute in {
        "n_structures",
        "structure_id",
        "structure_index",
        "bioassembly",
        "n_bioassemblies",
    } or attribute.startswith("box"):
        from .mmcif_PdbxContainers_DataContainer.has_attribute import (
            has_attribute as assigned,
        )

        return assigned(
            entry.container(molecular_system), attribute, skip_digestion=True
        )

    from .molsysmt_MolSys.has_attribute import has_attribute as assigned

    return assigned(entry.native(molecular_system), attribute, skip_digestion=True)
