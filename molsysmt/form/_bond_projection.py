"""Project source bonds onto selected membership rows without changing the bond axis."""

from molsysmt._private.variables import is_all

PARENTS = frozenset(("group", "component", "molecule", "entity", "chain"))
FIELDS = frozenset(
    (
        "bond_index",
        "bond_order",
        "bond_type",
        "bonded_atoms",
        "bonded_atom_pairs",
        "inner_bond_index",
        "inner_bonded_atoms",
        "inner_bonded_atom_pairs",
        "n_bonds",
        "n_inner_bonds",
    )
)


def engine_members(parents, indices):
    """Keep source rows, including empty chains and groups, in request order."""
    if not is_all(indices):
        source = list(parents)
        parents = (source[i] for i in indices)
    rows = []
    for parent in parents:
        atoms = parent.atoms
        rows.append([atom.index for atom in (atoms() if callable(atoms) else atoms)])
    return rows


def atom_bond_indices(pairs, indices, *, internal):
    """Keep original edge positions per atom, including isolated or repeated atoms."""
    rows = {i: [] for i in indices}
    for position, (left, right) in enumerate(pairs):
        if internal and (left not in rows or right not in rows):
            continue
        if left in rows:
            rows[left].append(position)
        if right != left and right in rows:
            rows[right].append(position)
    return [rows[i].copy() for i in indices]


def atom_neighbors(pairs, indices, *, internal):
    """Keep one neighbor list per requested atom in the source edge order."""
    rows = {i: {} for i in indices}
    for left, right in pairs:
        if internal and (left not in rows or right not in rows):
            continue
        if left in rows:
            rows[left][right] = None
        if right in rows:
            rows[right][left] = None
    return [list(rows[i]) for i in indices]


def project(members, pairs, fields, annotations):
    """Gather incident and internal edge indices in one pass over the source.

    The two endpoints of an incident edge belong to at most two distinct
    parents at a given level. Repeated selections can give each parent
    several output rows. Keep parallel edges separate by their positions.
    """
    owners = {}
    for row, atoms in enumerate(members):
        for atom in atoms:
            owners.setdefault(atom, []).append(row)

    incident = [[] for _ in members]
    internal = [[] for _ in members]
    for index, (left, right) in enumerate(pairs):
        first = owners.get(left, ())
        second = owners.get(right, ())
        for row in first:
            incident[row].append(index)
        if first == second:
            for row in first:
                internal[row].append(index)
        else:
            for row in second:
                incident[row].append(index)

    output = {}
    for field in fields:
        if field == "atom_index":
            output[field] = members
            continue
        rows = internal if "inner_" in field else incident
        if field.startswith("n_"):
            output[field] = [len(row) for row in rows]
        elif field.endswith("bond_index"):
            output[field] = rows
        elif field.endswith("bonded_atoms"):
            output[field] = [
                sorted({atom for i in row for atom in pairs[i]}) for row in rows
            ]
        elif field.endswith("bonded_atom_pairs"):
            output[field] = [[list(pairs[i]) for i in row] for row in rows]
        else:
            values = annotations[field]
            output[field] = (
                None if values is None else [[values[i] for i in row] for row in rows]
            )
    return output


def read(adapter, item, element, indices, fields):
    """Use the provider's own membership, edge order and annotation semantics."""
    membership = getattr(adapter, f"get_atom_index_from_{element}")
    members = membership(item, indices=indices, skip_digestion=True)
    if members is None:
        return dict.fromkeys(fields)
    if len(members) == 0:
        return {field: [] for field in fields}
    pairs = adapter.get_bonded_atom_pairs_from_bond(item, skip_digestion=True)
    if pairs is None:
        return dict.fromkeys(fields)
    annotations = {}
    for field in ("bond_type", "bond_order"):
        if field in fields:
            getter = getattr(adapter, f"get_{field}_from_bond")
            annotations[field] = getter(item, skip_digestion=True)
    return project(members, pairs, fields, annotations)


def read_one(form, item, element, indices, field):
    """Serve the individual adapter getter with the same projection as bulk reads."""
    from molsysmt.form import _dict_modules

    return read(_dict_modules[form], item, element, indices, (field,))[field]


def chemical_bulk(adapter, item, element, indices, fields):
    """Share one component projection for a joint read from a chemical domain."""
    if element != "component" or len(fields) < 2:
        return None
    requested = {
        name for name in fields if name in FIELDS and adapter.attributes.get(name)
    }
    if not requested or requested == {"n_bonds"}:
        return None
    if "atom_index" in fields:
        requested.add("atom_index")
    return read(adapter, item, element, indices, requested)


def borrowed_bulk(adapter, item, element, indices, fields):
    """Read joint requests directly from the live topology of its owner."""
    from molsysmt.form import _dict_modules

    requested = [field for field in fields if adapter.attributes.get(field, False)]
    if not requested:
        return None
    topology = _dict_modules[adapter.piped_topological_attribute]
    return engine_bulk(topology, item.topology, element, indices, requested)


def engine_bulk(adapter, item, element, indices, fields):
    """Keep the source positions and type labels when a bulk pipe would reorder edges."""
    if len(fields) == 1:
        return None
    requested = {field for field in fields if adapter.attributes.get(field, False)}
    if element in PARENTS and requested.intersection(FIELDS):
        return read(
            adapter, item, element, indices, requested & (FIELDS | {"atom_index"})
        )
    if element in ("atom", "system") and "formal_charge" in requested:
        # Leave normalization of unrelated metadata and geometry to get().
        return {
            "formal_charge": adapter.get_formal_charge_from_atom(
                item, indices=indices, skip_digestion=True
            )
        }
    if element == "atom" and requested.intersection(FIELDS):
        return {
            field: getattr(adapter, f"get_{field}_from_atom")(
                item, indices=indices, skip_digestion=True
            )
            for field in requested.intersection(FIELDS)
        }
    if element == "bond":
        source = requested & {
            "bond_index",
            "bonded_atom_pairs",
            "bonded_atoms",
            "bond_order",
            "bond_type",
            "n_bonds",
        }
        result = {
            field: getattr(adapter, f"get_{field}_from_bond")(
                item, indices=indices, skip_digestion=True
            )
            for field in source
        }
        if "bond_is_aromatic" in requested:
            from ._engine_bonds import aromatic_label

            labels = result.get("bond_type")
            if labels is None:
                labels = adapter.get_bond_type_from_bond(
                    item, indices=indices, skip_digestion=True
                )
            result["bond_is_aromatic"] = [aromatic_label(label) for label in labels]
        return result
    if element == "system" and requested.intersection(FIELDS):
        return {
            field: getattr(
                adapter,
                f"get_{'n_bonds' if field == 'n_inner_bonds' else field}_from_system",
            )(item, skip_digestion=True)
            for field in requested.intersection(FIELDS)
        }
    return None
