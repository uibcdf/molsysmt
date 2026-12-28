"""Reduce the native atom neighbor search on the original group axes."""

import numpy as np
from smonitor import signal

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import ArgumentError
from molsysmt._private.variables import is_all
from molsysmt._recorda import (
    captures_outputs,
    record_execution,
    record_selection,
    recorded_call,
)

from ._compatibility_output import _contact_group_labels, require_output_budget

_CALLER = "molsysmt.structure.get_group_contacts"


def _population(source, selection, rows, syntax, argument):
    """Resolve a set of source atoms and account for every missing owner."""
    from molsysmt.basic import select
    from molsysmt.basic._index_validation import validate_element_indices

    if selection is None:
        raise ArgumentError(argument, caller=_CALLER)
    if isinstance(selection, str):
        selection = select(
            source, selection=selection, structure_indices=rows, syntax=syntax
        )
    indices = validate_element_indices(source, selection, "atom", argument, _CALLER)
    atoms = np.unique(np.asarray(indices, dtype=np.int64))
    groups = _contact_group_labels(source, atoms, _CALLER) if atoms.size else None
    if groups is None:
        return atoms[:0], atoms[:0], atoms
    owned = groups >= 0
    return atoms[owned], groups[owned], atoms[~owned]


def _reduce_structure(
    source, index, first, second, directed, threshold, pbc, include_atom_pairs, budget
):
    """Keep a single structure's CSR and sorting workspace live at a time."""
    from .get_neighbors import _threshold_neighbors_via_cell_list

    a, ga, _ = first
    b, gb, _ = second
    if len(a) and len(b):
        # Cell grids require positive widths. For exact coincidence keep only
        # zero distances from a positive-radius superset, including periodic images.
        zero = puw.get_value(threshold, to_unit="nm") == 0
        offsets, cols, values = _threshold_neighbors_via_cell_list(
            source,
            a,
            b,
            [index],
            pbc,
            puw.quantity(1e-6, "nm") if zero else threshold,
            not directed,
            "csr",
            memory_budget=budget,
            sort_by_distance=False,
        )
        # Reserve CSR, expanded rows, masks, sort keys, permutation, packed
        # outputs and sort workspace even if each contact forms its own group pair.
        require_output_budget(2 * offsets.nbytes + 256 * len(cols), budget, _CALLER)
        rows = np.repeat(np.arange(len(a), dtype=np.int64), np.diff(offsets))
        distances = puw.get_value(values, to_unit="nm")
        left, right = ga[rows], gb[cols]
        keep = left != right if directed else left < right
        if zero:
            keep &= distances == 0
        left, right = left[keep], right[keep]
        atom_a, atom_b = a[rows[keep]], b[cols[keep]]
        distances = distances[keep]
    else:
        left = right = atom_a = atom_b = np.empty(0, dtype=np.int64)
        distances = np.empty(0, dtype=np.float64)

    order = np.lexsort((atom_b, atom_a, distances, right, left))
    prev, curr = order[:-1], order[1:]
    changes = (left[prev] != left[curr]) | (right[prev] != right[curr])
    boundaries = (
        np.concatenate(([0], np.flatnonzero(changes) + 1, [len(order)]))
        if order.size
        else np.array([0])
    )
    minimum = order[boundaries[:-1]]
    result = {
        "structure_index": index,
        "group_pairs": np.column_stack((left[minimum], right[minimum])),
        "counts": np.diff(boundaries),
        "minimum_distances": puw.quantity(distances[minimum], "nm"),
        "minimum_atom_pairs": np.column_stack((atom_a[minimum], atom_b[minimum])),
    }
    if include_atom_pairs:
        result["atom_pair_offsets"] = boundaries
        result["atom_pairs"] = np.column_stack((atom_a[order], atom_b[order]))
    return result


@signal(tags=["api", "structure"])
@recorded_call(_CALLER, "structure")
@arg_digest()
def get_group_contacts(
    molecular_system,
    selection="all",
    structure_indices="all",
    selection_2=None,
    threshold="4.5 angstroms",
    pbc=True,
    syntax="MolSysMT",
    *,
    include_atom_pairs=False,
    return_recorda=False,
    skip_digestion=False,
):
    """
    Counting distinct atom contacts and measuring the closest pair between groups.

    Parameters
    ----------
    molecular_system : molecular system
        Molecular system in any supported MolSysMT format.
    selection : str, list, tuple, or numpy.ndarray, default='all'
        Source atoms on the first side. Repeated atom indices count once.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include in the order supplied, including repeats.
    selection_2 : str, list, tuple, or numpy.ndarray, default=None
        Atoms on the second side. Omit to count unordered contacts in one population.
    threshold : str or quantity, default='4.5 angstroms'
        Inclusive, finite nonnegative distance cutoff with length units.
    pbc : bool, default=True
        Use minimum-image distances when a periodic box is available.
    syntax : str, default='MolSysMT'
        Selection syntax for both populations.
    include_atom_pairs : bool, default=False
        Include all contributing atom pairs and their offsets for each group pair.
    return_recorda : bool, default=False
        Return the report together with its Recorda operation view.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    dict or tuple
        Report with threshold_nm, requested and effective PBC, directed,
        unassigned_atom_indices by side and a list named structures.
        Each structure_index has lexicographic group_pairs, integer counts,
        minimum_distances in nm and minimum_atom_pairs. Pair arrays have two
        columns of source indices, including on empty rows. With include_atom_pairs,
        slice atom_pairs between consecutive entries of atom_pair_offsets.
        With return_recorda return the report and its operation view.

    Raises
    ------
    ArgumentError
        If the cutoff or a requested axis is invalid.
    MemoryBudgetExceededError
        If the sparse search, reduction or retained output exceeds the configured budget.

    Notes
    -----
    Only pairs of distinct groups contribute. Atoms without a group are
    reported separately. For one population the smaller group index comes
    first. With two populations each ordered contact counts once, so overlap
    can supply both directions. Within each group pair, sort by distance,
    then by the two source atom indices. The first pair witnesses the minimum.
    A structure with no contacts has empty vectors and optional offsets [0].

    See Also
    --------
    get_neighbors : Return group pairs with distances only.
    get_contacts : Project binary presence, including same-group contacts.

    Examples
    --------
    >>> import molsysmt as msm
    >>> m = msm.build.build_peptide("AlaValPro", engine="MolSysMT")
    >>> report = msm.structure.get_group_contacts(m, selection=[0],
    ...     selection_2=[10, 11, 12], threshold="10 nm", pbc=False)
    >>> row = report["structures"][0]
    >>> row["group_pairs"].tolist(), row["counts"].tolist()
    ([[0, 1]], [3])

    .. admonition:: User guide

       See :ref:`user-tools-distance-family`.

    .. versionadded:: 1.0.0
    """
    from molsysmt import configure
    from molsysmt.basic import get
    from molsysmt.basic._index_validation import validate_structure_indices
    from molsysmt.pbc import has_pbc

    cutoff = puw.get_value(threshold, to_unit="nm")
    if np.ndim(cutoff) != 0 or not np.isfinite(cutoff) or cutoff < 0:
        raise ArgumentError(
            "threshold",
            caller=_CALLER,
            message="Cutoffs must be finite nonnegative scalar lengths.",
        )
    rows = validate_structure_indices(molecular_system, structure_indices, _CALLER)
    if rows is None:
        raise ArgumentError("structure_indices", caller=_CALLER)
    if is_all(rows):
        rows = range(get(molecular_system, n_structures=True))
    budget = int(configure.max_ram_usage)
    # Account for per-structure dicts, array headers and quantity objects even on empty rows.
    retained = 4096 + 2048 * len(rows)
    require_output_budget(retained, budget, _CALLER)
    directed = selection_2 is not None
    first = _population(molecular_system, selection, rows, syntax, "selection")
    second = (
        _population(molecular_system, selection_2, rows, syntax, "selection_2")
        if directed
        else first
    )
    retained += sum(axis.nbytes for axes in (first, second) for axis in axes)
    require_output_budget(retained, budget, _CALLER)
    periodic = bool(pbc and len(rows) and has_pbc(molecular_system))
    structures = []
    for index in rows:
        row = _reduce_structure(
            molecular_system,
            int(index),
            first,
            second,
            directed,
            threshold,
            periodic,
            include_atom_pairs,
            budget - retained,
        )
        retained += sum(
            value.nbytes for value in row.values() if isinstance(value, np.ndarray)
        )
        retained += puw.get_value(row["minimum_distances"]).nbytes
        require_output_budget(retained, budget, _CALLER)
        structures.append(row)

    report = {
        "schema": "molsysmt.group_contacts@1",
        "threshold_nm": float(cutoff),
        "pbc_requested": bool(pbc),
        "pbc": periodic,
        "directed": directed,
        "unassigned_atom_indices": {"A": first[2], "B": second[2]},
        "structures": structures,
    }
    if captures_outputs():
        record_selection(
            "contact_axes",
            structure_indices=rows,
            atom_indices=first[0],
            atom_indices_2=second[0],
            unassigned_a=first[2],
            unassigned_b=second[2],
        )
        record_execution(
            "group_contacts",
            method="atom_neighbor_csr",
            threshold_nm=float(cutoff),
            inclusive=True,
            directed=directed,
            inter_group_only=True,
            pbc=periodic,
            pbc_requested=bool(pbc),
            include_atom_pairs=include_atom_pairs,
            tie_break="source_atom_indices",
            n_group_pairs=sum(len(row["counts"]) for row in structures),
            n_atom_pairs=sum(int(row["counts"].sum()) for row in structures),
            n_empty_structures=sum(row["counts"].size == 0 for row in structures),
        )
    return report
