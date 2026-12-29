"""Read FASTA and PIR records without materializing an atomic topology."""

from io import TextIOWrapper

from depdigest import dep_digest

from .query_readers import read_input
from .smonitor import ArgumentError, FormatError


class _PirStream(TextIOWrapper):
    """Detect a last header that SeqIO can consume as an ordinary end of file."""

    trailing_header = False

    def __next__(self):
        line = super().__next__()
        self.trailing_header = line.startswith(">")
        return line


@dep_digest("Bio")
def _parse(item, fmt):
    from Bio import SeqIO

    if fmt == "pir":
        with _PirStream(open(item, "rb"), encoding="utf-8") as stream:
            try:
                records = tuple(SeqIO.parse(stream, fmt))
            except (IndexError, ValueError) as error:
                raise FormatError(
                    reason="Invalid PIR record. Check its header, description and terminal asterisk.",
                    caller=__name__,
                ) from error
            if stream.trailing_header:
                raise FormatError(
                    reason="Incomplete final PIR record.", caller=__name__
                )
            return records
    with open(item, encoding="utf-8") as stream:
        return tuple(SeqIO.parse(stream, fmt))


def sequence_records(item, fmt):
    """Supply record occurrences to read-only queries in source order."""
    return read_input(item, _parse, fmt)


def detached_records(item, fmt):
    """Return independently editable SeqRecord objects, including repeated targets."""
    from copy import deepcopy

    records = sequence_records(item, fmt)
    return deepcopy(records[0]) if len(records) == 1 else deepcopy(list(records))


def require_protein(records):
    """Respect explicit molecule types before interpreting overlapping alphabets."""
    for index, record in enumerate(records):
        kind = record.annotations.get("molecule_type")
        if kind not in (None, "protein"):
            raise ArgumentError(
                "item",
                caller=__name__,
                message=f"PIR record {index} declares {kind}. Amino-acid projection requires a protein sequence.",
            )


def sequence_values(item, fmt, *, as_text=False):
    """Retain one immutable sequence per record in single or multiple output."""
    records = sequence_records(item, fmt)
    if as_text and fmt == "pir":
        require_protein(records)
    values = [str(record.seq) if as_text else record.seq for record in records]
    return values[0] if len(values) == 1 else values
