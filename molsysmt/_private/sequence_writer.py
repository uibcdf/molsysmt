"""Serialize only complete sequence records, publishing after SeqIO succeeds."""

from pathlib import Path

from depdigest import dep_digest

from .smonitor import NotCompatibleConversionError


def require_letters(sequence, source, target):
    """Keep an absent sequence distinct from a known length with missing letters."""
    if sequence is not None and sequence.defined:
        return
    absent = sequence is None
    error = NotCompatibleConversionError(
        source,
        target,
        {"group_name"},
        caller="molsysmt.convert",
        message=(
            "A record without a sequence cannot be exported to FASTA or PIR."
            if absent
            else "FASTA and PIR require letters for every selected position."
        ),
    )
    error.extra["sequence_loss"] = dict(
        source=source,
        target=target,
        reason="missing_sequence" if absent else "undefined_sequence",
        scope="topology",
        fields=["group_name"],
    )
    raise error


@dep_digest("Bio")
def write_records(records, output_filename, fmt, *, source):
    """Stage one complete UTF-8 document in the destination directory."""
    import os
    import tempfile

    from Bio import SeqIO

    for record in records:
        require_letters(record.seq, source, "file:" + fmt)
    destination = Path(output_filename)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="",
            delete=False,
            dir=destination.parent,
            prefix=".molsysmt-sequence-",
            suffix="." + fmt,
        ) as stream:
            temporary = Path(stream.name)
            SeqIO.write(records, stream, fmt)
        os.replace(temporary, destination)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return output_filename
