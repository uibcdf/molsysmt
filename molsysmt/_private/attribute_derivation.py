"""Resolving form-independent attributes from declared source attributes."""

NOT_DERIVABLE = object()

DERIVED_ATTRIBUTE_DEPENDENCIES = {
    "box_shape": "box",
    "box_angles": "box",
    "box_lengths": "box",
    "box_volume": "box",
}


def can_derive_attribute(module, attribute_name, element):
    """Return whether a form can derive an attribute at the requested level."""
    if element == "atom" and attribute_name in {"atom_index", "n_atoms"}:
        return (
            module.attributes.get(attribute_name, False)
            and module.attributes.get("n_atoms", False)
            and callable(getattr(module, "get_n_atoms_from_system", None))
        )
    if element != "system":
        return False

    if attribute_name in ("coordinates", "velocities"):
        # A coordinate-only form can intentionally restrict access to atoms.
        return (
            attribute_name in getattr(module, "_system_vector_attributes", ())
            and module.attributes.get(attribute_name, False)
            and callable(getattr(module, f"get_{attribute_name}_from_atom", None))
        )

    if attribute_name == "n_inner_bonds":
        # The entire system contains both endpoints of every stored edge.
        return module.attributes.get("n_bonds", False) and callable(
            getattr(module, "get_n_bonds_from_system", None)
        )

    if attribute_name == "structure_index":
        # The count describes the stored axis. It does not supply structure IDs.
        return module.attributes.get("n_structures", False) and callable(
            getattr(module, "get_n_structures_from_system", None)
        )

    source_attribute = DERIVED_ATTRIBUTE_DEPENDENCIES.get(attribute_name)
    if source_attribute is None:
        return False

    from molsysmt.attribute import attributes

    if attributes[attribute_name]["depends_on"] != [source_attribute]:
        return False

    source_getter = getattr(module, f"get_{source_attribute}_from_system", None)
    return callable(source_getter) and module.attributes.get(source_attribute, False)


def derive_attribute(
    module, item, attribute_name, element, structure_indices="all", *, indices="all"
):
    """Derive an attribute or return ``NOT_DERIVABLE`` when no route exists."""
    if not can_derive_attribute(module, attribute_name, element):
        return NOT_DERIVABLE

    if attribute_name in {"atom_index", "structure_index"}:
        from molsysmt._private.variables import is_all

        positions = indices if attribute_name == "atom_index" else structure_indices
        if positions is None:
            return None
        if not is_all(positions):
            return list(positions)
        count = (
            module.get_n_atoms_from_system(item, skip_digestion=True)
            if attribute_name == "atom_index"
            else module.get_n_structures_from_system(item, skip_digestion=True)
        )
        return None if count is None else list(range(count))

    if attribute_name == "n_atoms":
        from molsysmt._private.variables import is_all

        if indices is None:
            return None
        if is_all(indices):
            return module.get_n_atoms_from_system(item, skip_digestion=True)
        # Selection already validated the source positions and preserved repeats.
        return len(indices)

    if attribute_name in ("coordinates", "velocities"):
        if indices is None or structure_indices is None:
            return None
        # The system view of these fields has the same two axes as the
        # atom view. Delegate without materializing a second molecular system.
        query = getattr(module, f"get_{attribute_name}_from_atom")
        return query(
            item,
            indices=indices,
            structure_indices=structure_indices,
            skip_digestion=True,
        )

    if attribute_name == "n_inner_bonds":
        return module.get_n_bonds_from_system(item, skip_digestion=True)

    source_attribute = DERIVED_ATTRIBUTE_DEPENDENCIES[attribute_name]
    source_getter = getattr(module, f"get_{source_attribute}_from_system")
    source_value = source_getter(
        item,
        structure_indices=structure_indices,
        skip_digestion=True,
    )
    return derive_box_attribute(attribute_name, source_value)


def derive_box_attribute(attribute_name, source_value):
    """Compute a cell property from a box already read for this query."""
    if source_value is None:
        return None

    if attribute_name == "box_shape":
        from molsysmt.pbc import get_shape_from_box

        return get_shape_from_box(source_value, skip_digestion=True)
    if attribute_name == "box_angles":
        from molsysmt.pbc import get_angles_from_box

        return get_angles_from_box(source_value, skip_digestion=True)
    if attribute_name == "box_lengths":
        from molsysmt.pbc import get_lengths_from_box

        return get_lengths_from_box(source_value, skip_digestion=True)
    if attribute_name == "box_volume":
        from molsysmt.pbc import get_volume_from_box

        return get_volume_from_box(source_value)

    return NOT_DERIVABLE
