"""Validate PDB site correspondence for readers assigning coordinates by position."""

from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError


def checked_records(lines, *, only_model=None):
    """Pass through PDB records, checking model identity before assigning positions.

    A positional reader builds one topology from model zero and appends later coordinates
    by position. Compare fixed-column records without parsing or rewriting any
    coordinates. PDBFixer consumes only one model, so keep the header and
    trailer around that model and skip all other model bodies.
    """
    reference = []
    model = -1
    inside = False
    checking = False
    offset = segment = 0
    for line in lines:
        record = line[:6].strip()
        if inside and record in ("MODEL", "END"):
            raise StructuralInconsistencyError(
                reason=f"PDB model index {model} is missing ENDMDL.",
                caller=checked_records,
            )
        if record == "MODEL":
            model += 1
            inside = True
            checking = only_model is None or model == only_model
            offset = segment = 0
        if inside:
            if record in ("ATOM", "HETATM") and (model == 0 or checking):
                # Record kind, serial, name, altloc, group and chain labels,
                # insertion code, element, formal charge and TER boundaries.
                key = (segment, line[:27], line[76:80].strip())
                if model == 0:
                    reference.append(key)
                elif offset >= len(reference) or reference[offset] != key:
                    raise StructuralInconsistencyError(
                        reason=f"PDB model index {model} differs from model 0 at atom record {offset}. "
                        "This conversion requires matching records in the same order. "
                        "Use the native MolSys reader to match sites by identity.",
                        caller=checked_records,
                    )
                offset += 1
            elif record == "TER":
                segment += 1
            if record == "ENDMDL":
                if checking and offset != len(reference):
                    raise StructuralInconsistencyError(
                        reason=f"PDB model index {model} has {offset} atom records, expected {len(reference)}.",
                        caller=checked_records,
                    )
                inside = False
            if not checking:
                continue
        elif only_model is not None and only_model > max(model, 0):
            if record in ("ATOM", "HETATM", "CONECT", "END"):
                raise ArgumentError(
                    "structure_indices", value=only_model, caller=checked_records
                )
        yield line
    if inside:
        raise StructuralInconsistencyError(
            reason=f"PDB model index {model} is missing ENDMDL.",
            caller=checked_records,
        )
    if only_model is not None and only_model > max(model, 0):
        raise ArgumentError(
            "structure_indices", value=only_model, caller=checked_records
        )


def check_model_order(filename):
    """Validate paths before handing a complete ensemble to a positional reader."""
    for _ in checked_file_records(filename):
        pass


def checked_file_records(filename):
    """Yield checked records for consumers that also inspect source fields."""
    from os import PathLike
    from pathlib import Path

    if isinstance(filename, (str, PathLike)):
        from bz2 import open as bz2_open
        from gzip import open as gzip_open

        opener = {".gz": gzip_open, ".bz2": bz2_open}.get(Path(filename).suffix, open)

        with opener(filename, "rt") as stream:
            yield from checked_records(stream)


def record_projection(reader, rows, **details):
    from molsysmt._recorda import (
        _recorded_indices,
        captures_outputs,
        record_conversion_result,
    )

    if captures_outputs():
        record_conversion_result(
            "pdb_projection",
            reader=reader,
            source_structure_indices=_recorded_indices(rows),
            **details,
        )
