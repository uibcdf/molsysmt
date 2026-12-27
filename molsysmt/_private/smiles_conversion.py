"""Check SMILES axes and metadata independently of destination creation."""

from .variables import is_all

SMILES = frozenset({"string:smiles", "file:smi"})


def unsupported_smiles_axis(source, target, selection, structure_indices, options):
    if source not in SMILES:
        return None
    # Topological getters deliberately request a structure-free projection.
    if (
        structure_indices is not None
        and not is_all(structure_indices)
        and len(structure_indices)
    ):
        return "structure_indices", "structures", f"{source} has no structures."
    if source == target == "file:smi":
        for field, value in (
            ("selection", selection),
            ("atom_indices", options.get("atom_indices", "all")),
        ):
            if not is_all(value):
                return (
                    field,
                    "topology",
                    "Copying a SMILES file requires complete records.",
                )
    return None


def reject_smiles_axis(source, target, problem):
    from .smonitor import NotCompatibleConversionError, NotImplementedMethodError

    field, scope, reason = problem
    if field == "structure_indices":
        error = NotCompatibleConversionError(
            source, target, {field}, caller="molsysmt.convert", message=reason
        )
    else:
        error = NotImplementedMethodError(
            caller="molsysmt.convert",
            method="SMILES record projection",
            arguments=[field],
            message=reason,
        )
    error.extra["smiles_axis"] = dict(
        source=source,
        target=target,
        scope=scope,
        fields=[field],
        reason="unsupported_selection",
    )
    raise error


def metadata_issues(item, source, first, retained):
    """Audit annotation losses on selected records without calling a writer."""
    import re

    from molsysmt.basic.conversion_report import ConversionIssue
    from molsysmt.form._smiles import parse, records

    native = first in {"molsysmt.MolSys", "molsysmt.Topology"}
    rows = (
        records(item)
        if source == "file:smi"
        else [(None, item.removeprefix("smiles:"), None)]
    )
    named = mapped = False
    offset = 0
    for line, token, name in rows:
        if retained is None:
            named |= bool(name)
            if native:
                mapped |= bool(
                    re.search(r":0*[1-9][0-9]*\]", token.strip().partition(" ")[0])
                )
        else:
            graph = parse(item, token, line=line)
            for atom in graph.GetAtoms():
                if atom.GetIdx() + offset in retained:
                    named |= bool(name)
                    mapped |= bool(atom.GetAtomMapNum())
            offset += graph.GetNumAtoms()
    issues = []
    if named:
        issues.append(
            ConversionIssue(
                attribute="record_name",
                scope="source_metadata",
                reason=f"{first} omits selected SMILES record names.",
            )
        )
    if native and mapped:
        issues.append(
            ConversionIssue(
                attribute="atom_map",
                scope="source_metadata",
                reason=f"{first} omits SMILES atom map labels. Native atom IDs are independent.",
            )
        )
    return issues


def audit_smiles(item, source, first, selection, syntax, options):
    """Check the same atom inventory and hydrogen policy as the requested reader."""
    from molsysmt.basic import select
    from molsysmt.basic.conversion_report import ConversionIssue

    normalizing = first == "rdkit.Mol" and "remove_hs" in options
    annotations = first in {"molsysmt.MolSys", "molsysmt.Topology"} or (
        source == "file:smi" and first == "string:smiles"
    )
    if not (normalizing or annotations):
        return [], ()

    atoms = (
        "all"
        if is_all(selection)
        else select(item, selection=selection, syntax=syntax, skip_digestion=True)
    )
    if annotations:
        retained = None if is_all(atoms) else set(atoms)
        return metadata_issues(item, source, first, retained), ("source_metadata",)

    from molsysmt.form._smiles import ordinary_hydrogens_to_counts, selected_graph

    from .argdigest.argument.remove_hs import digest_remove_hs

    if not digest_remove_hs(options["remove_hs"], caller="molsysmt.convert"):
        return [], ()
    original = selected_graph(item, source, atoms)
    count = (
        original.GetNumAtoms() - ordinary_hydrogens_to_counts(original).GetNumAtoms()
    )
    if not count:
        return [], ("topology",)
    return [
        ConversionIssue(
            attribute="n_atoms",
            kind="representation_change",
            scope="topology",
            reason=f"RDKit converts {count} ordinary hydrogen atoms to counts, losing their individual positions.",
        )
    ], ("topology",)
