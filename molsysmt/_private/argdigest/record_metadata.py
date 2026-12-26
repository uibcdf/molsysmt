"""Scalar metadata in sequence and SMILES conversion records."""

from molsysmt._private.smonitor import ArgumentError


def is_record_writer(caller):
    return isinstance(caller, str) and (
        caller == "molsysmt.basic.convert.convert"
        or caller.startswith(
            (
                "molsysmt.form.biopython_Seq.to_",
                "molsysmt.form.string_smiles.to_file_smi",
            )
        )
    )


def record_text(value, field, caller):
    if value is None or (
        isinstance(value, str) and "\n" not in value and "\r" not in value
    ):
        return value
    raise ArgumentError(
        field,
        value=value,
        caller=caller,
        message=f"Supply a single-line record {field}.",
    )
