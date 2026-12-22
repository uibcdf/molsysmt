"""Writing PDB connectivity and retaining the reader's chemical-state history."""

from collections import defaultdict

import numpy as np


def write_conect(write, atom_pairs, serial_fields):
    """Emit reciprocal PDB 3.3 lists using the writer's five-column atom fields."""
    from molsysmt._recorda import captures_outputs, record_conversion_result

    neighbors = defaultdict(set)
    for atom1, atom2 in atom_pairs:
        a = serial_fields[atom1]
        b = serial_fields[atom2]
        neighbors[a].add(b)
        neighbors[b].add(a)

    n_records = 0
    for source in sorted(neighbors):
        targets = sorted(neighbors[source])
        for offset in range(0, len(targets), 4):
            fields = "".join(targets[offset : offset + 4])
            write(f"CONECT{source}{fields}\n")
            n_records += 1

    if captures_outputs():
        record_conversion_result(
            "pdb_connectivity",
            method="reciprocal_serial_neighbors",
            n_bonds=sum(map(len, neighbors.values())) // 2,
            n_records=n_records,
            n_continuations=n_records - len(neighbors),
            bond_order_encoded=False,
        )


def validate_policy(get_missing_bonds, engine):
    from molsysmt._private.smonitor import ArgumentConflictError, ArgumentError

    if engine not in (None, "MolSysMT", "OpenMM"):
        raise ArgumentError("bond_inference_engine", value=engine)
    if not get_missing_bonds and engine is not None:
        raise ArgumentConflictError(
            "get_missing_bonds",
            "bond_inference_engine",
            reason="Disabled bond inference cannot request an inference engine.",
        )


def record(
    chemical_states,
    status,
    engine,
    *,
    error=None,
    declaration_issues=None,
    from_naming_scheme=None,
):
    """Archive an outcome with original bond indices and producer identity."""
    from molsysmt import __version__
    from molsysmt._private.preparation_history import append_report

    state = chemical_states._resolve_chemical_state()
    history_index = len(state._preparation_history)
    inferred = (
        state.bonds["evidence"].eq("inferred")
        if "evidence" in state.bonds
        else np.zeros(len(state.bonds), dtype=bool)
    )
    bond_indices = np.flatnonzero(inferred).astype(np.int64)
    if len(bond_indices):
        chemical_states._set_chemical_state_bond_attribute(
            "provenance_index",
            history_index,
            bond_indices=bond_indices,
        )
    report = dict(
        schema="molsysmt.pdb_connectivity@1",
        status=status,
        requested_engine=engine,
        source_naming_scheme=from_naming_scheme,
        attempted_engine=None if status == "disabled" else "OpenMM",
        actual_engine="OpenMM" if status == "inferred" else None,
        method="openmm_pdb_standard_bonds"
        if status == "inferred"
        else "explicit_pdb_records",
        software={"molsysmt": __version__},
        structure_index=0 if status == "inferred" else None,
        inferred_bond_indices=bond_indices,
        declaration_issues=declaration_issues or {},
        error=None
        if error is None
        else {"type": type(error).__name__, "message": str(error)},
        unassessed_checks=[
            "bond_orders",
            "valence",
            "protonation",
            "connectivity_completeness",
        ],
    )
    if status == "inferred":
        from importlib.metadata import PackageNotFoundError, version

        try:
            report["software"]["openmm"] = version("OpenMM")
        except PackageNotFoundError:
            report["software"]["openmm"] = None
    append_report(state, report, 0)


def record_read(chemical_states):
    """Summarize the fresh reader's preparation records on its conversion leg."""
    from molsysmt._recorda import captures_outputs, record_conversion_result

    if not captures_outputs():
        return
    state = chemical_states._resolve_chemical_state()
    declaration, *inference = state._preparation_history
    source = declaration["report"]
    native = inference[0]["report"] if inference else None
    inferred_bonds = (
        len(source["inferred_bond_indices"])
        if native is None
        else native["n_added_bonds"]
    )
    record_conversion_result(
        "pdb_connectivity_read",
        atom_axis="canonical_source_sites_before_output_selection",
        n_atoms=len(state.atom_attributes),
        declared_bond_count=len(state.bonds) - inferred_bonds,
        inferred_bond_count=inferred_bonds,
        requested_engine=source["requested_engine"] if native is None else "MolSysMT",
        actual_engine=source["actual_engine"] if native is None else native["engine"],
        status=source["status"] if native is None else native["status"],
        method=source["method"] if native is None else native["method"],
        software=source["software"] if native is None else native["software"],
        error_type=None if source["error"] is None else source["error"]["type"],
    )
