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


def _numbering(container, sequences):
    numbering = {}
    ambiguous = set()
    for chain, position, name, pdb_id, author_id, code in _rows(
        container,
        "pdbx_poly_seq_scheme",
        ("asym_id", "seq_id", "mon_id"),
        optional=("pdb_seq_num", "auth_seq_num", "pdb_ins_code"),
    ):
        key = (chain, position, name)
        value = {
            "pdb_sequence_id": _label(pdb_id),
            "author_sequence_id": _label(author_id),
            "insertion_code": _label(code),
        }
        if key in numbering and numbering[key] != value:
            ambiguous.add(key)
        numbering[key] = value
    for key in ambiguous:
        del numbering[key]
    return {
        chain: [numbering.get((chain, position, name)) for position, name in sequence]
        for chain, sequence in sequences.items()
    }


def read_polymer_reference(container, *, include_numbering=False):
    """Return chain-aligned monomer names and optional deposited numbering."""
    by_entity = defaultdict(list)
    for entity, position, name in _rows(
        container, "entity_poly_seq", ("entity_id", "num", "mon_id")
    ):
        by_entity[entity].append((position, name))
    for residues in by_entity.values():
        residues.sort(key=lambda residue: int(residue[0]))

    chain_entities = dict(_rows(container, "struct_asym", ("id", "entity_id")))
    if not chain_entities:
        for entity, strands in _rows(
            container, "entity_poly", ("entity_id", "pdbx_strand_id")
        ):
            for chain in strands.split(","):
                chain_entities[chain.strip()] = entity
    sequences = {
        chain: by_entity[entity]
        for chain, entity in chain_entities.items()
        if entity in by_entity
    }
    names = {
        chain: [name for _, name in residues] for chain, residues in sequences.items()
    }
    return names or None, _numbering(container, sequences) if include_numbering else {}
