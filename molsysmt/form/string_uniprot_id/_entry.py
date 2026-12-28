"""Resolve a single UniProtKB record for the duration of a query."""

from molsysmt._private.query_readers import read_input
from molsysmt._private.smonitor import FormatError


def require_record(atom_indices, structure_indices="all"):
    from molsysmt._private.sequence_conversion import reject_axis, unsupported_axis

    form = "string:uniprot_id"
    problem = unsupported_axis(form, atom_indices, structure_indices, {})
    if problem:
        reject_axis(form, form, problem)


def _fetch(item):
    from urllib.request import Request, urlopen

    from ..file_fasta.parse_records import parse_records
    from .is_form import is_form

    if not is_form(item):
        raise FormatError(reason="Invalid UniProt accession.", caller=__name__)
    accession = item.removeprefix("uniprot_id:")
    request = Request(
        f"https://rest.uniprot.org/uniprotkb/{accession}.fasta",
        headers={"User-Agent": "MolSysMT/1.0 (+https://uibcdf.org)"},
    )
    with urlopen(request, timeout=30) as response:
        text = response.read().decode("utf-8")
    records = parse_records(text, skip_digestion=True)["records"]
    if len(records) != 1:
        raise FormatError(reason="Expected one UniProt FASTA record.", caller=__name__)
    record = records[0]
    header = record["header"].strip()
    token = header.split(maxsplit=1)[0] if header else ""
    parts = token.split("|")
    resolved = parts[1] if len(parts) == 3 and parts[0] in {"sp", "tr"} else token
    sequence = record["sequence"]
    if resolved != accession or not (sequence.isascii() and sequence.isalpha()):
        raise FormatError(
            reason=f"Expected a nonempty FASTA sequence for UniProt {accession}.",
            caller=__name__,
        )
    return text, token, header, sequence


def record(item):
    from molsysmt._recorda import captures_outputs, record_conversion_result

    data = read_input(item, _fetch)
    if captures_outputs():
        from hashlib import sha256

        record_conversion_result(
            "uniprot_entry",
            accession=item.removeprefix("uniprot_id:"),
            format="fasta",
            sha256=sha256(data[0].encode("utf-8")).hexdigest(),
            n_positions=len(data[3]),
        )
    return data


def topology(item):
    from molsysmt.native._sequence_topology import from_group_records

    from .._sequence_topology import group_names

    _, token, header, sequence = record(item)
    return from_group_records(
        [
            {
                "id": token,
                "description": header,
                "groups": group_names(sequence, 1, caller=__name__),
            }
        ]
    )


def native(item):
    return read_input(item, topology)
