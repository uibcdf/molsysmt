"""Read FASTA and PIR records without materializing an atomic topology."""

from depdigest import dep_digest

from .query_readers import read_input


@dep_digest("Bio")
def _parse(item, fmt):
    from Bio import SeqIO

    with open(item, encoding="utf-8") as stream:
        return tuple(SeqIO.parse(stream, fmt))


def sequence_records(item, fmt):
    """Supply record occurrences to read-only queries in source order."""
    return read_input(item, _parse, fmt)


def sequence_values(item, fmt, *, as_text=False):
    """Retain one immutable sequence per record in single or multiple output."""
    records = sequence_records(item, fmt)
    values = [str(record.seq) if as_text else record.seq for record in records]
    return values[0] if len(values) == 1 else values
