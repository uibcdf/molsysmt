"""Check the selected native graph and assignments before PSF export."""

from molsysmt._private.variables import is_all
from molsysmt.basic.conversion_report import ConversionIssue


def inventory(item, atom_indices):
    """Use one reference graph and atom axis for both preflight and writing."""
    import pandas as pd

    selected = (
        item
        if is_all(atom_indices)
        else item.extract(
            atom_indices=atom_indices, structure_indices=[], skip_digestion=True
        )
    )
    issues = []
    states = selected.chemical_states
    bonds = None
    if states is None or states.reference_chemical_state_index is None:
        issues.append(
            ConversionIssue(
                attribute="chemical_state_index",
                reason="Choose a reference chemical state before writing PSF.",
                kind="missing_input",
            )
        )
    else:
        bonds = states._get_chemical_state_bonds()
        if len(bonds) and (
            "bond_type" not in bonds
            or not bonds["bond_type"].eq("covalent").fillna(False).all()
        ):
            issues.append(
                ConversionIssue(
                    attribute="bond_type",
                    reason="PSF export requires a covalent graph.",
                )
            )
    if selected.topology is None or not selected.topology.n_atoms:
        issues.append(
            ConversionIssue(
                attribute="atom_index",
                scope="topology",
                kind="missing_input",
                reason="Supply a nonempty atom inventory for PSF.",
            )
        )
    elif selected.topology.atoms.atom_type.isna().any():
        issues.append(
            ConversionIssue(
                attribute="atom_type",
                scope="topology",
                kind="missing_input",
                reason="The native PSF writer needs an element for every reference mass.",
            )
        )
    for field in ("partial_charge", "atom_ff_type"):
        values = getattr(selected.molecular_mechanics, field, None)
        if values is None or any(pd.isna(value) or value == "" for value in values):
            issues.append(
                ConversionIssue(
                    attribute=field,
                    scope="molecular_mechanics",
                    kind="missing_input",
                    reason=f"PSF requires {field} on every selected atom.",
                )
            )
    return selected, bonds, issues


def audit_export(item, selection, syntax):
    """Report requirements and file losses without constructing a ParmEd object."""
    from molsysmt.basic import select
    from molsysmt.form.parmed_Structure._from_native import export_limitations

    indices = (
        "all"
        if is_all(selection)
        else select(item, selection=selection, syntax=syntax, skip_digestion=True)
    )
    selected, _, issues = inventory(item, indices)
    yield from issues
    if selected.topology is None:
        return
    missing = {issue.attribute for issue in issues}
    mechanics = selected.molecular_mechanics
    for field, reason, scope in export_limitations(
        selected.topology, molecular_mechanics=mechanics
    ):
        if field not in missing:
            yield ConversionIssue(
                attribute=field, reason=reason, scope=scope, kind="adapter_limitation"
            )
    for field in ("coordinates", "box"):
        if getattr(item.structures, field, None) is not None:
            yield ConversionIssue(
                attribute=field, scope="structures", reason=f"PSF omits {field}."
            )
    if "partial_charge" not in missing and any(
        round(float(q), 6) != float(q) for q in mechanics.partial_charge
    ):
        yield ConversionIssue(
            attribute="partial_charge",
            scope="molecular_mechanics",
            reason="PSF rounds partial charges to six decimal places.",
        )
    if any(
        str(i) != str(value)
        for i, value in enumerate(selected.topology.atoms.atom_id, 1)
    ):
        yield ConversionIssue(
            attribute="atom_id",
            scope="topology",
            reason="PSF assigns new serials in selected order.",
        )
