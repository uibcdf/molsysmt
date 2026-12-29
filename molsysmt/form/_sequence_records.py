"""Read record occurrences on their original axes and labels."""

import numpy as np

from molsysmt._private.argdigest.argument._correspondence_axes import flat_axis
from molsysmt._private.query_readers import read_input, with_query_readers
from molsysmt._private.sequence_reader import sequence_records
from molsysmt._private.smonitor import ArgumentError, NotWithThisFormError
from molsysmt._private.variables import is_all
from molsysmt.element.group.amino_acid.codes import aa1_to_aa3

from ._sequence_topology import file_letters, file_records

RECORD_ELEMENTS = frozenset({"group", "molecule", "chain", "entity"})


def check_record_query(form, element, fields, *, cursor=False):
    """Reject impossible record queries before reading a file or fetching a response."""
    from molsysmt.form import _dict_modules

    declared = _dict_modules[form].attributes
    if cursor:
        if element not in RECORD_ELEMENTS:
            missing = f"{element}_index"
        elif not fields:
            missing = "coordinates"
        else:
            missing = next((name for name in fields if not declared.get(name)), None)
    elif element != "system" and element not in RECORD_ELEMENTS:
        # get() keeps None for a field the form does not advertise at any level.
        missing = next((name for name in fields if declared.get(name)), None)
    else:
        return
    if missing is not None:
        raise NotWithThisFormError(
            form=form,
            requested_attribute=missing,
            caller="molsysmt.Iterator" if cursor else "molsysmt.get",
            message=f"{form} cannot supply {missing!r} on the {element!r} axis.",
        )


def record_attributes():
    """Declare the atom-free hierarchy shared by sequence files and UniProt."""
    from molsysmt.attribute.attributes import attributes

    fields = {
        f"{level}_{field}"
        for level in RECORD_ELEMENTS
        for field in ("index", "id", "name", "type")
    }
    fields.update(
        {"n_groups", "n_amino_acids", "n_molecules", "n_chains", "n_entities"}
    )
    return {key: key in fields for key in attributes}


def record_queries():
    """Use only native getter signatures on represented sequence axes."""
    from .molsysmt_Topology import get_topological_attributes as native

    fields = record_attributes()
    for name in native.__all__:
        attribute, element = name[4:].rsplit("_from_", 1)
        if fields.get(attribute) and (
            element == "system" or element in RECORD_ELEMENTS
        ):
            yield getattr(native, name), attribute, element


def _source_hierarchy(item, fmt):
    """Keep direct file labels on the native relations used for selection and reads."""
    from molsysmt.native._sequence_topology import from_group_records

    records = file_records(item, fmt)
    inventory = from_group_records(records)
    # Only the public native conversion assigns local entity IDs and classifies
    # short chains by length. File queries retain the source conventions.
    if not records:
        return inventory
    inventory.entities.loc[:, "entity_id"] = [record["id"] for record in records]
    inventory.entities.loc[:, "entity_type"] = "protein"
    inventory.chains.loc[:, "chain_type"] = "protein"
    return inventory


def source_hierarchy(item, fmt):
    return read_input(item, _source_hierarchy, fmt)


@with_query_readers
def present(item, fmt, attribute):
    """Distinguish an empty file, an empty record and readable group data."""
    records = sequence_records(item, fmt)
    if attribute.startswith("group_") or attribute in {
        "molecule_type",
        "n_groups",
        "n_amino_acids",
    }:
        try:
            entries = file_letters(item, fmt)
        except ArgumentError:
            return False
        if attribute.startswith("group_"):
            return any(entries)
    return attribute.startswith("n_") or bool(records)


def _positions(count, indices):
    if is_all(indices):
        return range(count)
    axis = flat_axis(indices, "indices", __name__)
    if np.any(axis >= count):
        raise ArgumentError(
            "indices",
            caller=__name__,
            message="Position outside the sequence inventory.",
        )
    return axis.tolist()


def _labels(records, fmt, attribute, positions):
    from molsysmt.element.chain.chain_names import _alphabetic_chain_id

    if attribute.endswith("_index"):
        return list(positions)
    if attribute == "molecule_id":
        return [str(i) for i in positions]
    if attribute == "chain_id" and fmt == "fasta":
        return [_alphabetic_chain_id(i) for i in positions]
    if attribute == "entity_name":
        return [records[i].description for i in positions]
    if attribute.endswith("_type"):
        return [
            records[i].annotations.get("molecule_type", "protein").lower()
            for i in positions
        ]
    return [records[i].id for i in positions]


@with_query_readers
def _read(item, target, fmt, indices="all"):
    """Use sequence offsets for flat reads and the native hierarchy for nested ones."""
    if indices is None:
        return None
    attribute, element = target.__name__[4:].rsplit("_from_", 1)
    if element == "system":
        if attribute in {"n_groups", "n_amino_acids"}:
            return sum(map(len, file_letters(item, fmt)))
        return len(sequence_records(item, fmt))

    if element == "group" and attribute != "molecule_type":
        records = file_letters(item, fmt)
        lengths = list(map(len, records))
        positions = _positions(sum(lengths), indices)
        if attribute == "group_index":
            return list(positions)
        if attribute == "group_id":
            return [str(i) for i in positions]
        if attribute == "group_type":
            return ["amino acid"] * len(positions)
        if attribute.startswith("n_"):
            return [1] * len(positions)
        if attribute == "group_name" and is_all(indices):
            return [aa1_to_aa3[letter] for record in records for letter in record]
        # Right insertion skips every empty record at a boundary.
        ends = np.cumsum(lengths, dtype=np.int64)
        owners = np.searchsorted(ends, positions, side="right").tolist()
        if attribute == "group_name":
            return [
                aa1_to_aa3[records[i][pos - (ends[i - 1] if i else 0)]]
                for i, pos in zip(owners, positions, strict=True)
            ]
        return _labels(sequence_records(item, fmt), fmt, attribute, owners)

    if element in {"chain", "molecule", "entity"}:
        if attribute in {"n_groups", "n_amino_acids"}:
            records = file_letters(item, fmt)
            return [len(records[i]) for i in _positions(len(records), indices)]
        if attribute.startswith(element + "_") and attribute != "molecule_type":
            records = sequence_records(item, fmt)
            return _labels(records, fmt, attribute, _positions(len(records), indices))
    return target(source_hierarchy(item, fmt), indices=indices, skip_digestion=True)


def _doc(fmt, name, attribute, element):
    indices = ""
    if element != "system":
        indices = f"""
indices : int, list, tuple, numpy.ndarray or 'all', default='all'
    Zero-based {element} positions in the source. Order and repetitions are retained."""
    labels = {
        "group_name": "Three-letter names from the one-letter protein sequence.",
        "group_id": "String labels for positions across the complete sequence collection.",
        "group_type": "Amino-acid classification after validation of the complete collection.",
        "chain_id": "Alphabetic chain labels in record order, continuing with AA after Z."
        if fmt == "fasta"
        else "PIR record identifiers, which may repeat.",
        "chain_name": "Record identifiers in file order.",
        "molecule_name": "Record identifiers, including repeated labels.",
        "molecule_id": "Local string labels for distinct record occurrences.",
        "molecule_type": "Native classification from the sequence of each occurrence.",
        "entity_id": "Source identifiers, which may repeat across independent records.",
        "entity_name": "Full FASTA headers without the marker."
        if fmt == "fasta"
        else "Descriptions on the second line of each PIR record.",
    }
    if attribute.endswith("_index"):
        result = (
            "Source positions on the requested axis, retaining each record boundary."
        )
    elif attribute.startswith("n_"):
        result = "Count on the sequence inventory. Each record defines one chain, molecule and entity."
    else:
        result = labels.get(
            attribute, "Source sequence class under the protein interpretation."
        )
    example = ""
    if name in {
        "get_chain_index_from_chain",
        "get_entity_index_from_entity",
        "get_group_index_from_chain",
    }:
        data = (
            ">x first\\nAC\\n>x second\\nG\\n"
            if fmt == "fasta"
            else ">P1;x\\nfirst\\nAC*\\n>P1;x\\nsecond\\nG*\\n"
        )
        expected = "[[2], [0, 1], [2]]" if attribute == "group_index" else "[1, 0, 1]"
        example = f"""
Examples
--------
>>> from pathlib import Path
>>> from tempfile import TemporaryDirectory
>>> with TemporaryDirectory() as directory:
...     path = Path(directory) / 'input.{fmt}'
...     _ = path.write_text('{data}')
...     {name}(str(path), indices=[1, 0, 1])
{expected}
"""
    return f"""Reading ``{attribute}`` at {element} level from {fmt.upper()} records.

Parameters
----------
item : str or pathlib.Path
    Source {fmt.upper()} sequence file.{indices}
skip_digestion : bool, default=False
    Whether to skip MolSysMT's internal argument digestion mechanism.

Returns
-------
{"int" if element == "system" else "list or None"}
    {result}
{example}
.. versionadded:: 1.0.0
"""
