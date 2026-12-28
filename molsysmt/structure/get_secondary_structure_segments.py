"""Group observed assignments only along peptide paths supported by stored bonds."""

from collections import Counter
from itertools import groupby

import numpy as np
from depdigest import dep_digest
from smonitor import signal

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import (
    ArgumentError,
    NotSupportedFormError,
    StructuralInconsistencyError,
)
from molsysmt._private.variables import is_all
from molsysmt._recorda import (
    captures_outputs,
    record_execution,
    record_selection,
    recorded_call,
)

_CALLER = "molsysmt.structure.get_secondary_structure_segments"


def _boundary(chain, labels, offset, end):
    """Describe the adjacent assignment or the recognized end of the path."""
    path = chain["group_indices"]
    if offset < 0 or offset >= len(path):
        return {
            "kind": "capped_terminus" if chain[f"{end}_capped"] else "terminus",
            "group_index": None,
            "assignment": None,
        }
    neighbor = int(path[offset])
    code = labels[neighbor]
    return {
        "kind": "missing_assignment" if code == "NA" else "class_change",
        "group_index": neighbor,
        "assignment": code,
    }


def _project_segments(chains, labels, owners, selected):
    """Resolve whole runs in peptide order and map query occurrences onto them."""
    wanted = set(selected)
    molecules = owners["molecule_index"]
    segments = []
    # Each selected group refers to at most one segment on one assessed chain.
    membership = {}
    for chain in chains:
        chain_index = int(chain["chain_index"])
        path = chain["group_indices"]
        if chain["status"] != "assessed" or chain["cyclic"]:
            reason = "cyclic_path" if chain["cyclic"] else chain["reason"]
            for group in wanted.intersection(path):
                membership[group] = (chain_index, None, "unassessed_path", reason)
            continue
        start = 0
        for code, run in groupby(path, key=labels.__getitem__):
            groups = [int(index) for index in run]
            stop = start + len(groups)
            touched = wanted.intersection(groups)
            if touched and code == "NA":
                for group in touched:
                    membership[group] = (chain_index, None, "missing_assignment", None)
            elif touched:
                index = len(segments)
                left = _boundary(chain, labels, start - 1, "n")
                right = _boundary(chain, labels, stop, "c")
                group_molecules = [molecules[group] for group in groups]
                segments.append(
                    {
                        "segment_index": index,
                        "chain_index": chain_index,
                        "molecule_index": group_molecules[0]
                        if len(set(group_molecules)) == 1
                        else None,
                        "molecule_indices": group_molecules,
                        "group_indices": groups,
                        "assignment": code,
                        "n_boundary": left,
                        "c_boundary": right,
                        "complete": all(
                            boundary["kind"] != "missing_assignment"
                            for boundary in (left, right)
                        ),
                    }
                )
                for group in touched:
                    membership[group] = (chain_index, index, "assigned", None)
            start = stop

    selection = []
    for group in selected:
        chain, index, status, reason = membership.get(
            group, (owners["chain_index"][group], None, "unsupported_group", None)
        )
        selection.append(
            {
                "group_index": group,
                "chain_index": chain,
                "molecule_index": molecules[group],
                "assignment": labels[group],
                "segment_index": index,
                "status": status,
                "reason": reason,
            }
        )
    return selection, segments


@signal(tags=["api", "structure"])
@recorded_call(_CALLER, "structure")
@arg_digest()
@dep_digest("mdtraj")
def get_secondary_structure_segments(
    molecular_system,
    selection="all",
    structure_indices="all",
    syntax="MolSysMT",
    *,
    chemical_state="reference",
    return_recorda=False,
    skip_digestion=False,
):
    """Reporting simplified secondary structure segments on supported peptide paths.

    Determine the full extent of each selected run from stored backbone
    connectivity and MDTraj DSSP on the complete structure. Group positions
    and group IDs never supply missing peptide links.

    Parameters
    ----------
    molecular_system : molsysmt.MolSys
        Native system with coordinates, stable group and chain membership
        and a chemical state containing the stored bond inventory.
    selection : str, int, list, tuple or numpy.ndarray, default='all'
        Groups to report. Numeric positions retain their order and repetitions.
    structure_indices : int, list, tuple or numpy.ndarray, default='all'
        Exactly one source structure. The default requires a single structure.
    syntax : str, default='MolSysMT'
        Selection syntax used to evaluate selection.
    chemical_state : str, int or None, default='reference'
        Stored state for the peptide path. Use 'structure' to follow the
        selected structure's association, or supply a zero-based state index.
    return_recorda : bool, default=False
        Return the report together with its Recorda operation view.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    dict or tuple
        Report with the source structure and state indices, one selection
        row per occurrence, and one segment per touched run in path order.
        Each row has a nullable segment_index into segments. Each segment
        includes ordered source group_indices, chain_index, molecule_indices,
        assignment, n_boundary, c_boundary and complete. With return_recorda
        enabled the second tuple item is the operation view.

    Raises
    ------
    NotSupportedFormError
        If the source is not a native MolSys.
    ArgumentError
        If the requested axes are invalid or do not select one structure.
    StructuralInconsistencyError
        If coordinates are absent or nonfinite, or stable chain membership
        or chemical context cannot be established.

    Notes
    -----
    H, E and C denote helix, strand and coil. NA breaks a run and leaves
    its adjacent extent incomplete. A class change or a recognized free
    or capped terminus establishes a boundary. Cycles and ambiguous paths
    are unassessed. A group outside the recognized peptide population has
    no segment. Its chain membership retains the native getter's scalar,
    list or unknown value. The report status is 'empty' for no requested
    groups, 'unassessed' for no supported run, 'partial' if some extents
    or occurrences are unresolved, and 'evaluated' otherwise. Assignment
    uses the source geometry as supplied, without periodic reconstruction.

    See Also
    --------
    molsysmt.structure.get_secondary_structure
        Computing per-group assignments for one or more structures.
    molsysmt.chemical_states.get_peptide_termini
        Recognizing ordered paths from stored peptide connectivity.

    Examples
    --------
    >>> import molsysmt as msm
    >>> molsys = msm.convert(msm.systems["T4 lysozyme L99A"]["181l.h5msm"], structure_indices=[0])
    >>> report = msm.structure.get_secondary_structure_segments(
    ...     molsys, selection=[9, 4, 9], chemical_state="structure")
    >>> [row["segment_index"] for row in report["selection"]]
    [0, 0, 0]
    >>> report["segments"][0]["group_indices"]
    [2, 3, 4, 5, 6, 7, 8, 9, 10]

    .. admonition:: Tutorial

       See :ref:`Tutorial_Get_secondary_structure` for assignments and segment boundaries.

    .. versionadded:: 1.0.0
    """
    from molsysmt import pyunitwizard as puw
    from molsysmt.basic import get, get_form, select
    from molsysmt.basic._index_validation import validate_structure_indices
    from molsysmt.chemical_states import get_peptide_termini
    from molsysmt.native import MolSys

    from .get_secondary_structure import get_secondary_structure

    if not isinstance(molecular_system, MolSys):
        raise NotSupportedFormError(form=get_form(molecular_system), caller=_CALLER)
    if selection is None:
        raise ArgumentError("selection", caller=_CALLER)
    if molecular_system.structures is None or molecular_system.topology is None:
        raise StructuralInconsistencyError(
            reason="DSSP requires topology and coordinates.", caller=_CALLER
        )
    rows = validate_structure_indices(molecular_system, structure_indices, _CALLER)
    if is_all(rows):
        rows = range(molecular_system.structures.n_structures or 0)
    if rows is None or len(rows) != 1:
        raise ArgumentError(
            "structure_indices",
            caller=_CALLER,
            message="Select exactly one structure for segment reporting.",
        )
    row = int(rows[0])
    xyz = molecular_system.structures.get_coordinates(structure_indices=[row])
    if xyz is None or not np.isfinite(puw.get_value(xyz)).all():
        raise StructuralInconsistencyError(
            reason=f"DSSP requires finite coordinates at structure index {row}.",
            caller=_CALLER,
        )
    del xyz
    selected = [
        int(g)
        for g in select(
            molecular_system,
            element="group",
            selection=selection,
            syntax=syntax,
            structure_indices=[row],
            chemical_state=chemical_state,
        )
    ]
    topology = molecular_system.topology
    atoms = np.flatnonzero(topology.atoms["group_index"].isin(selected))
    paths = get_peptide_termini(
        molecular_system,
        selection=atoms,
        structure_indices=[row],
        chemical_state=chemical_state,
        on_ambiguous="report",
    )
    state = int(paths["chemical_state_index"])
    with molecular_system.chemical_states._using_chemical_state(state):
        labels = get_secondary_structure(
            molecular_system, structure_indices=[row], simplified=True
        )[0].tolist()
    owners = get(
        molecular_system,
        element="group",
        chain_index=True,
        molecule_index=True,
        output_type="dictionary",
    )
    occurrences, segments = _project_segments(paths["chains"], labels, owners, selected)
    counts = Counter(item["status"] for item in occurrences)
    if not selected:
        status = "empty"
    elif not segments:
        status = "unassessed"
    elif counts["assigned"] < len(selected) or not all(s["complete"] for s in segments):
        status = "partial"
    else:
        status = "evaluated"

    import mdtraj as md

    report = {
        "status": status,
        "structure_index": row,
        "chemical_state_index": state,
        "selection": occurrences,
        "segments": segments,
        "method": {
            "assignment": "MDTraj.compute_dssp",
            "simplified": True,
            "path": paths["method"],
        },
        "evidence": paths["evidence"],
        "software": {**paths["software"], "mdtraj": str(md.__version__)},
    }
    if captures_outputs():
        record_selection(
            "segment_axis", group_indices=selected, structure_indices=[row]
        )
        record_execution(
            "secondary_structure_segments",
            status=status,
            chemical_state_index=state,
            method=report["method"],
            software=report["software"],
            n_segments=len(segments),
            n_incomplete=sum(not s["complete"] for s in segments),
            selection_counts=dict(counts),
        )
    return report
