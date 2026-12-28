"""Interpret an explicitly selected CCD descriptor with complete mapping consensus."""

from copy import deepcopy

from molsysmt._private.ccd_reference import CALLER
from molsysmt._private.smonitor import (
    FileContentError,
    MemoryBudgetExceededError,
    UnsupportedHeavyOperationError,
)

_ATOM_FIELDS = (
    "formal_charge",
    "atom_is_aromatic",
    "isotope",
    "n_hydrogens",
    "n_unpaired_electrons",
)
_WITNESS_LIMIT = 32


def _atom_values(atom):
    """Read perceived values on an RDKit graph after its own sanitization."""
    return (
        atom.GetFormalCharge(),
        atom.GetIsAromatic(),
        atom.GetIsotope(),
        atom.GetTotalNumHs(includeNeighbors=True),
        atom.GetNumRadicalElectrons(),
    )


def _reference_values(record, perceived):
    """Prefer the actual CCD declarations over values inferred by sanitization."""
    return (
        record["charge"],
        record["aromatic"],
        record["isotope"] or 0,
        *perceived[3:],
    )


class _ChemistryConflicts:
    """Count rejected maps once per field and bound the distinct examples retained."""

    def __init__(self):
        self.match_counts = {}
        self.examples = {}
        self.truncated = False

    def observe(self, fields, axis, index, field, **facts):
        fields.add(field)
        key = (axis, index, field, facts.get("descriptor_value"))
        if key in self.examples:
            self.examples[key]["n_matches"] += 1
        elif len(self.examples) < _WITNESS_LIMIT:
            self.examples[key] = dict(
                axis=axis, source_index=index, field=field, n_matches=1, **facts
            )
        else:
            self.truncated = True

    def reject(self, fields):
        for field in sorted(fields):
            self.match_counts[field] = self.match_counts.get(field, 0) + 1

    def report(self):
        return dict(
            reason="incompatible_assignments"
            if self.match_counts
            else "no_graph_match",
            matches_by_field=self.match_counts,
            witnesses=sorted(
                self.examples.values(),
                key=lambda w: (w["axis"], w["source_index"], w["field"]),
            ),
            witnesses_truncated=self.truncated,
        )


def interpret(block, atoms, bonds, program, max_matches, *, table_conflicts=False):
    from molsysmt._private.chemical_reference_template import _issue, value

    table = block.getObj("pdbx_chem_comp_descriptor")
    selected = [
        row
        for row in range(0 if table is None else table.getRowCount())
        if value(table, "type", row) == "SMILES_CANONICAL"
        and value(table, "program", row) == program
    ]
    report = dict(
        program=program,
        software={},
        issues=[],
        references=[],
        n_graph_matches=0,
        n_compatible_matches=0,
        search_complete=False,
        assignment_consensus_complete=False,
        stereo_disagreements=[],
    )
    if len(selected) != 1:
        _issue(
            report["issues"],
            "canonical_descriptor_not_found"
            if not selected
            else "canonical_descriptor_ambiguous",
        )
        return None, report
    row = selected[0]
    component_id = value(block.getObj("chem_comp"), "id")
    descriptor_id = value(table, "comp_id", row)
    if (
        descriptor_id is not None
        and descriptor_id.casefold() != component_id.casefold()
    ):
        raise FileContentError(
            "A CCD descriptor belongs to another component", caller=CALLER
        )
    report.update(
        source_row_index=row,
        program_version=value(table, "program_version", row),
        descriptor=value(table, "descriptor", row),
        type="SMILES_CANONICAL",
    )
    if table_conflicts:
        _issue(report["issues"], "conflicting_ccd_declarations", status="conflict")
        return None, report
    if any(bond["aromatic"] is True and bond["order"] in {3, 4} for bond in bonds):
        _issue(report["issues"], "unsupported_descriptor_bond_model")
        return None, report
    if any(
        atom[field] is None
        for atom in atoms
        for field in ("symbol", "charge", "aromatic")
    ) or any(
        bond["aromatic"] is None or bond["order"] is None and bond["fractional"] != 1.5
        for bond in bonds
    ):
        _issue(report["issues"], "incomplete_ccd_graph_for_descriptor_validation")
        return None, report
    from rdkit import Chem, rdBase

    from molsysmt import configure
    from molsysmt._private.stereochemistry import REFERENCE, assign_cip, native_labels

    report["software"] = dict(rdkit=rdBase.rdkitVersion)
    reference = Chem.MolFromSmiles(report["descriptor"] or "")
    if reference is None or reference.GetNumAtoms() == 0:
        _issue(report["issues"], "invalid_canonical_descriptor")
        return None, report
    if reference.GetStereoGroups():
        _issue(report["issues"], "enhanced_descriptor_stereo_not_supported")
        return None, report
    if any(
        atom.GetChiralTag()
        not in {
            Chem.ChiralType.CHI_UNSPECIFIED,
            Chem.ChiralType.CHI_TETRAHEDRAL_CW,
            Chem.ChiralType.CHI_TETRAHEDRAL_CCW,
        }
        for atom in reference.GetAtoms()
    ):
        _issue(report["issues"], "non_tetrahedral_descriptor_stereo_not_supported")
        return None, report
    assign_cip(reference)
    labels, bond_labels = native_labels(reference)
    citation = deepcopy(REFERENCE)
    citation["roles"] = ["scientific_criterion"]
    report["references"].append(citation)
    graph = Chem.RWMol()
    for index, record in enumerate(atoms):
        atom = Chem.Atom(record["symbol"])
        atom.SetFormalCharge(record["charge"])
        atom.SetIsAromatic(record["aromatic"])
        atom.SetIsotope(record["isotope"] or 0)
        atom.SetNoImplicit(True)
        atom.SetIntProp("_CCDRowIndex", index)
        graph.AddAtom(atom)
    order_types = {
        1: Chem.BondType.SINGLE,
        2: Chem.BondType.DOUBLE,
        3: Chem.BondType.TRIPLE,
        4: Chem.BondType.QUADRUPLE,
    }
    for bond in bonds:
        order = (
            Chem.BondType.AROMATIC
            if bond["aromatic"]
            else order_types.get(bond["order"])
        )
        if order is None:
            _issue(report["issues"], "unsupported_descriptor_bond_model")
            return None, report
        graph.AddBond(*bond["pair"], order)
    full = graph.GetMol()
    try:
        Chem.SanitizeMol(full)
        core = Chem.RemoveHs(full)
    except (ValueError, RuntimeError):
        _issue(
            report["issues"],
            "invalid_ccd_valence_for_descriptor_validation",
            status="conflict",
        )
        return None, report
    core_rows = [atom.GetIntProp("_CCDRowIndex") for atom in core.GetAtoms()]
    if (
        core.GetNumAtoms() != reference.GetNumAtoms()
        or core.GetNumBonds() != reference.GetNumBonds()
    ):
        _issue(report["issues"], "descriptor_graph_size_conflict", status="conflict")
        return None, report
    per_match = 256 + 64 * core.GetNumAtoms()
    budget = configure.max_ram_usage // 4
    bound = min(max_matches, budget // per_match)
    if bound < 1:
        raise MemoryBudgetExceededError(
            reason="One descriptor correspondence exceeds the candidate budget.",
            predicted_bytes=per_match,
            available_bytes=budget,
            caller=CALLER,
        )
    matches = core.GetSubstructMatches(
        reference, uniquify=False, useChirality=False, maxMatches=int(bound + 1)
    )
    if len(matches) > bound:
        if bound < max_matches:
            raise MemoryBudgetExceededError(
                reason="Descriptor correspondence search exceeds the candidate budget.",
                predicted_bytes=len(matches) * per_match,
                available_bytes=budget,
                caller=CALLER,
            )
        raise UnsupportedHeavyOperationError(
            operation=CALLER,
            form="CCD/canonical descriptor",
            reason="Search exceeds max_matches; no truncated assignment consensus is returned.",
            caller=CALLER,
        )
    report.update(n_graph_matches=len(matches), search_complete=True)
    bond_indices = {bond["pair"]: index for index, bond in enumerate(bonds)}
    consensus = None
    conflicts = _ChemistryConflicts()
    descriptor_values = [_atom_values(atom) for atom in reference.GetAtoms()]
    sanitized = [_atom_values(atom) for atom in full.GetAtoms()]
    expected = [
        _reference_values(record, sanitized[i]) for i, record in enumerate(atoms)
    ]
    # All matches cover the same core. The removed rows must be ordinary H.
    invalid_hydrogens = [
        i
        for i in sorted(set(range(len(atoms))) - set(core_rows))
        if atoms[i]["symbol"] != "H"
        or atoms[i]["isotope"] is not None
        or atoms[i]["charge"] != 0
        or atoms[i]["aromatic"]
        or sanitized[i][4] != 0
    ]
    for mapping in matches:
        source_rows = [core_rows[index] for index in mapping]
        fields = set()
        for index, target in enumerate(source_rows):
            observed = descriptor_values[index]
            if expected[target] == observed:
                continue
            for pos, field in enumerate(_ATOM_FIELDS):
                if expected[target][pos] != observed[pos]:
                    conflicts.observe(
                        fields,
                        "atom",
                        target,
                        field,
                        source_atom_id=atoms[target]["name"],
                        source_value=expected[target][pos],
                        source_origin="ccd_table" if pos < 3 else "rdkit_ccd_graph",
                        sanitized_ccd_value=sanitized[target][pos],
                        descriptor_value=observed[pos],
                        example_descriptor_index=index,
                    )
        for i in invalid_hydrogens:
            conflicts.observe(
                fields, "atom", i, "removed_hydrogen", source_atom_id=atoms[i]["name"]
            )
        if fields:
            conflicts.reject(fields)
            continue
        atom_stereo = [None] * len(atoms)
        for index, target in enumerate(source_rows):
            atom_stereo[target] = labels[index]
        bond_assignments = [(None, None, False)] * len(bonds)
        for bond in reference.GetBonds():
            first, second = (
                source_rows[bond.GetBeginAtomIdx()],
                source_rows[bond.GetEndAtomIdx()],
            )
            pair = tuple(sorted((first, second)))
            label, references = bond_labels[bond.GetIdx()]
            endpoints = None
            if label is not None:
                if len(references) != 2:
                    conflicts.observe(
                        fields,
                        "bond",
                        bond_indices[pair],
                        "stereo_references",
                        example_descriptor_index=bond.GetIdx(),
                    )
                    continue
                endpoints = tuple(source_rows[i] for i in references)
                if first > second:
                    endpoints = endpoints[::-1]
            bond_assignments[bond_indices[pair]] = (
                label,
                endpoints,
                bond.GetIsConjugated(),
            )
        if fields:
            conflicts.reject(fields)
            continue
        signature = (tuple(atom_stereo), tuple(bond_assignments))
        report["n_compatible_matches"] += 1
        if consensus is None:
            consensus = signature
        elif signature != consensus:
            _issue(
                report["issues"], "descriptor_assignment_ambiguous", status="conflict"
            )
            return None, report
    if consensus is None:
        report["chemistry_conflicts"] = conflicts.report()
        _issue(report["issues"], "descriptor_chemistry_conflict", status="conflict")
        return None, report
    atom_stereo, bond_assignments = consensus
    report["assignment_consensus_complete"] = True
    for index, label in enumerate(atom_stereo):
        if atoms[index]["stereo"] in {"R", "S"} and atoms[index]["stereo"] != label:
            report["stereo_disagreements"].append(
                dict(
                    axis="atom",
                    source_index=index,
                    source_atom_id=atoms[index]["name"],
                    ccd_flag=atoms[index]["stereo"],
                    chosen_descriptor_label=label,
                )
            )
    for index, (label, _, _) in enumerate(bond_assignments):
        if bonds[index]["stereo"] in {"E", "Z"} and bonds[index]["stereo"] != label:
            report["stereo_disagreements"].append(
                dict(
                    axis="bond",
                    source_index=index,
                    ccd_flag=bonds[index]["stereo"],
                    chosen_descriptor_label=label,
                )
            )
    potential = list(Chem.FindPotentialStereo(reference))
    report["n_potential_stereo_sites"] = len(potential)
    unresolved = sum(
        site.specified != Chem.StereoSpecified.Specified
        or not (
            (
                site.type == Chem.StereoType.Atom_Tetrahedral
                and labels[site.centeredOn] is not None
            )
            or (
                site.type == Chem.StereoType.Bond_Double
                and bond_labels[site.centeredOn][0] is not None
            )
        )
        for site in potential
    )
    report["n_unresolved_stereo_sites"] = unresolved
    if unresolved:
        _issue(report["issues"], "unassigned_descriptor_stereochemistry")
    return dict(
        atoms=dict(
            formal_charge=[atom["charge"] for atom in atoms],
            is_aromatic=[atom["aromatic"] for atom in atoms],
            n_unpaired_electrons=[
                atom.GetNumRadicalElectrons() for atom in full.GetAtoms()
            ],
            stereochemistry=list(atom_stereo),
        ),
        bonds=[
            dict(
                stereochemistry=label, stereo_atoms=references, is_conjugated=conjugated
            )
            for label, references, conjugated in bond_assignments
        ],
    ), report
