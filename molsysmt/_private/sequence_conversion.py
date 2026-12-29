"""Check representable sequence axes and record annotations before conversion."""

from .variables import is_all

SEQUENCE_FILES = frozenset({"file:fasta", "file:pir"})
RECORD = "biopython.SeqRecord"
TEXT = frozenset({"string:amino_acids_1", "string:amino_acids_3"})
RECORD_INVENTORIES = SEQUENCE_FILES | {"string:uniprot_id"}
WHOLE_RECORDS = RECORD_INVENTORIES | {RECORD}
SEQUENCES = WHOLE_RECORDS | TEXT | {"biopython.Seq"}


def unsupported_axis(source, selection, structure_indices, options):
    """Describe an unsupported axis identically in inspection and execution."""
    if source not in SEQUENCES:
        return None
    if not is_all(structure_indices):
        return (
            "structure_indices",
            "structures",
            f"{source} does not contain structures.",
        )
    if source in WHOLE_RECORDS:
        for axis, value in (
            ("selection", selection),
            ("group_indices", options.get("group_indices", "all")),
            ("atom_indices", options.get("atom_indices", "all")),
        ):
            if not is_all(value):
                return (
                    axis,
                    "topology",
                    (
                        f"{source} conversion requires complete records. A positional subset "
                        "cannot preserve record boundaries and feature locations."
                    ),
                )
    return None


def reject_axis(source, target, problem):
    """Keep existing exception types and attach only the rejected axis for Recorda."""
    from .smonitor import NotImplementedMethodError, NotWithThisFormError

    field, scope, reason = problem
    if field == "structure_indices":
        error = NotWithThisFormError(
            caller="molsysmt.convert",
            form=source,
            requested_attribute=field,
            message=reason,
        )
    else:
        error = NotImplementedMethodError(
            caller="molsysmt.convert",
            method="sequence record projection",
            arguments=[field],
            message=reason,
        )
    error.extra["sequence_axis"] = dict(
        source=source,
        target=target,
        scope=scope,
        fields=[field],
        reason="unsupported_selection",
    )
    raise error


def _loses_annotations(annotations, target):
    """Compare supplied annotations with the PIR header the writer can encode."""
    if not annotations:
        return False
    if target != "file:pir" or annotations.keys() - {"PIR-type", "molecule_type"}:
        return True
    # The Biopython writer chooses its header from molecule_type. More
    # specific codes such as F1 (protein fragment) become the generic P1.
    molecule = annotations.get("molecule_type")
    if "molecule_type" not in annotations:
        return annotations["PIR-type"] != "XX"
    if not isinstance(molecule, str):
        return True
    code = {"protein": "P1", "DNA": "D1", "RNA": "RL"}.get(molecule)
    return code is None or annotations.get("PIR-type", code) != code


def audit_protein_input(item, source, target):
    """Check the declared molecule class and the same codes used for construction."""
    from molsysmt.basic.conversion_report import ConversionIssue, ConversionReport
    from molsysmt.form._sequence_topology import file_letters

    from .sequence_reader import require_protein, sequence_records
    from .smonitor import ArgumentError, FormatError

    fmt = source.split(":")[1]
    try:
        if target == "string:amino_acids_1":
            require_protein(sequence_records(item, fmt))
        else:
            file_letters(item, fmt)
    except (ArgumentError, FormatError) as error:
        return ConversionReport(
            from_form=source,
            to_form=target,
            outcome="rejected",
            audited_scopes=("topology",),
            issues=(
                ConversionIssue(
                    attribute="group_name",
                    scope="topology",
                    kind="invalid_input",
                    reason=str(error),
                ),
            ),
        )
    return None


def audit_sequence_export(item, source, target, selection, syntax, options):
    """Inspect the same positions the record writer must serialize."""
    from molsysmt.basic import select
    from molsysmt.basic.conversion_report import ConversionIssue, ConversionReport
    from molsysmt.form._sequence_selection import select_biopython

    from .sequence_writer import require_letters
    from .smonitor import ArgumentError, NotCompatibleConversionError

    if source == RECORD:
        sequence = item.seq
    else:
        indices = options.get("group_indices", "all")
        if not is_all(selection):
            if not is_all(indices):
                raise ArgumentError(
                    "group_indices",
                    caller="molsysmt.get_conversion_report",
                    message="Use selection or group_indices alone.",
                )
            indices = select(item, element="group", selection=selection, syntax=syntax)
        sequence = select_biopython(
            item, indices, caller="molsysmt.get_conversion_report"
        )
    try:
        require_letters(sequence, source, target)
    except NotCompatibleConversionError as error:
        return ConversionReport(
            from_form=source,
            to_form=target,
            outcome="rejected",
            audited_scopes=("topology",),
            issues=(
                ConversionIssue(
                    attribute="group_name",
                    scope="topology",
                    kind="invalid_input",
                    reason=str(error),
                ),
            ),
        )
    return None


def audit_record(item, source, target):
    """Report concrete fields absent from the destination record schema."""
    from molsysmt.basic.conversion_report import ConversionIssue

    if source == RECORD and target in SEQUENCE_FILES:
        dropped = [
            field
            for field in ("features", "letter_annotations", "dbxrefs")
            if getattr(item, field)
        ]
        if _loses_annotations(item.annotations, target):
            dropped.append("annotations")
        if target == "file:fasta" and any(ch.isspace() for ch in item.id):
            dropped.append("id")
        if item.name not in {item.id, "<unknown name>"}:
            dropped.append("name")
    elif source in SEQUENCE_FILES and target in {
        "molsysmt.Topology",
        "molsysmt.MolSys",
    }:
        from .sequence_reader import sequence_records

        dropped = (
            ["annotations"]
            if source == "file:pir" and sequence_records(item, "pir")
            else []
        )
    elif source == "file:pir" and target == "file:fasta":
        from .sequence_reader import sequence_records

        dropped = (
            ["annotations"]
            if any(r.annotations for r in sequence_records(item, "pir"))
            else []
        )
    elif source in SEQUENCE_FILES and target in {
        "biopython.Seq",
        "string:amino_acids_1",
    }:
        from .sequence_reader import sequence_records

        records = sequence_records(item, source.split(":")[1])
        dropped = (
            ["record_header"] if any(r.id or r.description for r in records) else []
        )
    else:
        return None
    return [
        ConversionIssue(
            attribute=field,
            scope="source_metadata",
            kind="schema_limitation",
            reason=f"{target} does not preserve the supplied {field} field independently.",
        )
        for field in dropped
    ]


NATIVE_INVENTORIES = frozenset({"molsysmt.Topology", "molsysmt.MolSys"})
TEXT_PROJECTIONS = frozenset((s, t) for s in TEXT for t in TEXT | NATIVE_INVENTORIES)


def audit_text(item, source, target, selection, syntax, options, scheme):
    """Check selected sequence semantics using the adapter's alphabet and resolver."""
    from molsysmt.basic import select
    from molsysmt.basic.conversion_report import ConversionIssue
    from molsysmt.element.group.amino_acid.codes import aa1_to_aa3, aa3_to_aa1
    from molsysmt.element.group.terminal_capping import group_names as caps
    from molsysmt.form._sequence_selection import extract
    from molsysmt.form._sequence_topology import group_names

    from .name_resolution import one_letter
    from .smonitor import ArgumentError

    caller = "molsysmt.get_conversion_report"
    width = int(source[-1])
    prefix = f"amino_acids_{width}:"
    indices = options.get("group_indices", "all")
    if not is_all(selection):
        if not is_all(indices):
            raise ArgumentError(
                "group_indices",
                caller=caller,
                message="Use selection or group_indices alone.",
            )
        indices = select(item, element="group", selection=selection, syntax=syntax)

    # Native constructors and the direct three-to-one adapter validate the
    # complete alphabet before selection. The Bio adapter first selects tokens.
    if target in NATIVE_INVENTORIES or (
        width == 3 and target == "string:amino_acids_1"
    ):
        group_names(item.removeprefix(prefix), width, caller=caller)
    selected = extract(item, width, "all", indices, "all", caller=caller).removeprefix(
        prefix
    )
    if source == target or target in NATIVE_INVENTORIES:
        return []
    omitted = changed = 0
    if width == 1:
        if target == "string:amino_acids_3":
            changed = sum(
                symbol.upper() not in aa1_to_aa3 and symbol != "*"
                for symbol in selected
            )
    else:
        for name in group_names(selected, 3, caller=caller):
            if name in caps:
                omitted += 1
                continue
            vocabulary = (
                scheme
                if scheme is not None
                else ("sequence" if name in aa3_to_aa1 else None)
            )
            letter, _ = one_letter(name, vocabulary, caller=caller)
            changed += aa1_to_aa3[letter] != name
    issues = []
    if omitted:
        issues.append(
            ConversionIssue(
                attribute="terminal_capping",
                scope="topology",
                kind="schema_limitation",
                reason=f"The one-letter alphabet omits {omitted} selected terminal groups.",
            )
        )
    if changed:
        issues.append(
            ConversionIssue(
                attribute="group_name",
                scope="topology",
                kind="schema_limitation",
                reason=f"The target alphabet replaces {changed} selected codes with a parent or unknown code.",
            )
        )
    return issues
