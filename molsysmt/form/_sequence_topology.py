"""Interpret declared sequence codes; atom construction belongs to explicit tools."""

from molsysmt._private.query_readers import with_query_readers
from molsysmt._private.smonitor import ArgumentError, NotWithThisFormError
from molsysmt._private.variables import is_all
from molsysmt.element.group.amino_acid.codes import aa1_to_aa3


def _letters(text, caller):
    """Validate all source symbols before interpreting individual positions."""
    letters = text.upper()
    if not text.isascii() or not set(letters).issubset(aa1_to_aa3):
        raise ArgumentError(
            "item",
            caller=caller,
            message="Topology conversion requires native amino-acid codes. Gaps, stops and unsupported symbols need explicit interpretation.",
        )
    return letters


def group_names(text, width, *, caller):
    if len(text) % width:
        raise ArgumentError(
            "item",
            caller=caller,
            message="Sequence text must contain complete group codes.",
        )
    if width == 1:
        return [aa1_to_aa3[letter] for letter in _letters(text, caller)]
    codes = [text[i : i + width].upper() for i in range(0, len(text), width)]
    if any(not code.isascii() or not code.isalpha() for code in codes):
        raise ArgumentError(
            "item",
            caller=caller,
            message="Three-letter sequence groups must be complete alphabetic codes.",
        )
    return codes


def from_string(
    item, width, group_indices, structure_indices, *, caller, naming_scheme=None
):
    from molsysmt.native._sequence_topology import from_group_records

    from ._sequence_selection import extract

    # Validate the whole source before selection: an empty output cannot hide a
    # malformed suffix or silently remove a stop/gap from the declared sequence.
    group_names(item.removeprefix(f"amino_acids_{width}:"), width, caller=caller)
    selected = extract(
        item, width, "all", group_indices, structure_indices, caller=caller
    )
    names = group_names(
        selected.removeprefix(f"amino_acids_{width}:"), width, caller=caller
    )
    return from_group_records([{"groups": names}], naming_scheme=naming_scheme)


def require_no_structures(structure_indices, *, caller, form):
    if not is_all(structure_indices):
        raise NotWithThisFormError(
            caller=caller,
            form=form,
            requested_attribute="structure_indices",
            message="Sequence forms do not contain structures.",
        )


def _interpret_records(item, fmt):
    from molsysmt._private.sequence_reader import require_protein, sequence_records

    source = sequence_records(item, fmt)
    require_protein(source)
    return tuple(_letters(str(r.seq), __name__) for r in source)


def file_letters(item, fmt):
    """Validate all positions once without expanding them into group rows."""
    from molsysmt._private.query_readers import read_input

    return read_input(item, _interpret_records, fmt)


@with_query_readers
def file_records(item, fmt):
    """Build new records for native construction, keeping original occurrence order."""
    from molsysmt._private.sequence_reader import sequence_records

    source = sequence_records(item, fmt)
    records = []
    for record, letters in zip(source, file_letters(item, fmt), strict=True):
        entry = {
            "id": record.id,
            "description": record.description,
            "groups": [aa1_to_aa3[letter] for letter in letters],
        }
        if fmt == "pir":
            entry["chain_id"] = record.id
        records.append(entry)
    return records


def from_file(item, fmt, atom_indices, structure_indices, *, caller):
    """Build independent native tables while sharing only decoded input."""
    from molsysmt._recorda import captures_outputs, record_conversion_result
    from molsysmt.native._sequence_topology import from_group_records

    require_no_structures(structure_indices, caller=caller, form=f"file:{fmt}")
    if not is_all(atom_indices):
        raise ArgumentError(
            "atom_indices",
            value=atom_indices,
            caller=caller,
            message="Sequence-only topology has no atomic selection axis.",
        )
    records = file_records(item, fmt)
    topology = from_group_records(records)
    if captures_outputs():
        record_conversion_result(
            "sequence_inventory",
            format=fmt,
            reader="Bio.SeqIO",
            alphabet="amino_acids_1",
            n_records=len(records),
            n_groups=topology.n_groups,
            n_empty_records=sum(not r["groups"] for r in records),
            n_repeated_ids=len(records) - len({r["id"] for r in records}),
            chain_id_source="record_id" if fmt == "pir" else "alphabetic",
            entity_id_source="record_index",
            omitted_fields=["annotations"] if fmt == "pir" and records else [],
        )
    return topology
