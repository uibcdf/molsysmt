"""Reading declared polymer sequences and their sequence numbering."""

from collections import defaultdict


def _rows(container, category_name, fields, *, optional=()):
    category = container.getObj(category_name)
    if category is None:
        return
    columns = category.getAttributeList()
    if not all(name in columns for name in fields):
        return
    indices = [
        columns.index(name) if name in columns else None
        for name in (*fields, *optional)
    ]
    for row in category.getRowList():
        yield tuple(
            str(row[index]) if index is not None and row[index] is not None else "?"
            for index in indices
        )


def _label(value):
    return None if value.strip() in {"", ".", "?"} else value


def read_polymer_reference(container):
    """Read declared positions and distinct numbering rows, keyed by chain."""
    by_entity = defaultdict(dict)
    for entity, position, name in _rows(
        container, "entity_poly_seq", ("entity_id", "num", "mon_id")
    ):
        by_entity[entity].setdefault(int(position), set()).add(name)

    chain_entities = dict(_rows(container, "struct_asym", ("id", "entity_id")))
    if not chain_entities:
        chain_entities = dict(
            _rows(container, "pdbx_poly_seq_scheme", ("asym_id", "entity_id"))
        )
    if not chain_entities:
        for entity, strands in _rows(
            container, "entity_poly", ("entity_id", "pdbx_strand_id")
        ):
            for chain in strands.split(","):
                chain_id = _label(chain.strip())
                if chain_id is not None:
                    chain_entities[chain_id] = entity

    scheme = defaultdict(set)
    for chain, position, name, pdb_id, author_id, code in _rows(
        container,
        "pdbx_poly_seq_scheme",
        ("asym_id", "seq_id", "mon_id"),
        optional=("pdb_seq_num", "auth_seq_num", "pdb_ins_code"),
    ):
        scheme[chain, position, name].add(
            (_label(pdb_id), _label(author_id), _label(code))
        )

    return {
        chain: [
            (
                str(position),
                sorted(names),
                {
                    row
                    for name in names
                    for row in scheme.get(
                        (chain, str(position), name), ((None, None, None),)
                    )
                },
            )
            for position, names in sorted(by_entity[entity].items())
        ]
        for chain, entity in chain_entities.items()
        if entity in by_entity
    }
