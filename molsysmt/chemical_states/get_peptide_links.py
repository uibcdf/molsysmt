"""Recognizing the observed backbone graph independently of chain labels."""

from collections import Counter

import networkx as nx
import numpy as np
import pandas as pd
from smonitor import signal

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import MemoryBudgetExceededError
from molsysmt._recorda import (
    captures_outputs,
    record_execution,
    record_selection,
    recorded_call,
)

from ._peptide_termini import context, peptide_bondgraph

_CALLER = "molsysmt.chemical_states.get_peptide_links"


def _mapped_backbones(topology, graph):
    from molsysmt._private.amino_acid_templates import family
    from molsysmt.element.group.amino_acid import group_names

    atoms = topology.atoms
    groups = atoms.groupby("group_index", sort=False).indices
    names = atoms.atom_name.fillna("").tolist()
    elements = atoms.atom_type.fillna("").tolist()
    schemes = topology.group_naming_schemes
    rows = {}
    for g, group in enumerate(topology.groups.itertuples(index=False)):
        if group.group_name not in group_names:
            continue
        row = rows[g] = dict(
            group_index=g,
            group_id=None if pd.isna(group.group_id) else str(group.group_id),
            group_name=str(group.group_name),
            reason=None,
        )
        if not family(
            group.group_name, schemes[g], caller=_CALLER, require_context=False
        ):
            row["reason"] = "unsupported_amino_acid"
            continue
        for name, element in (("N", "N"), ("CA", "C"), ("C", "C")):
            hits = [int(i) for i in groups.get(g, ()) if names[i] == name]
            if len(hits) != 1 or elements[hits[0]] != element:
                row["reason"] = "missing_or_ambiguous_backbone"
                break
            row[name] = hits[0]
        if row["reason"] is None and not (
            graph.has_edge(row["N"], row["CA"]) and graph.has_edge(row["CA"], row["C"])
        ):
            row["reason"] = "missing_backbone_edge"
    return rows


def _separations(graph, endpoints, cutoff):
    from molsysmt import configure

    components = {}
    for component in nx.connected_components(graph):
        key = min(component)
        components.update(dict.fromkeys(component, key))
    paths = []
    if cutoff is not None:
        # Accepted links have at most one predecessor and one successor.
        limit = len(endpoints) * min(len(endpoints) - 1, 2 * cutoff) // 2
        budget = int(configure.max_ram_usage)
        if limit * 192 > budget:
            raise MemoryBudgetExceededError(
                reason="Bounded peptide separations exceed the numerical budget.",
                predicted_bytes=limit * 192,
                available_bytes=budget,
                caller=_CALLER,
            )
        for g in sorted(endpoints):
            steps = nx.single_source_shortest_path_length(graph, g, cutoff=cutoff)
            paths.extend(
                (g, h, steps[h]) for h in sorted(steps) if h > g and h in endpoints
            )
    return components, np.asarray(paths, dtype=np.int64).reshape(-1, 3)


def _observed_graph(source, selection, syntax, chemical_state, frames, cutoff):
    from molsysmt.basic import select
    from molsysmt.element.group.terminal_capping import (
        is_c_terminal_capping,
        is_n_terminal_capping,
    )

    native, index = context(source, chemical_state, frames)
    topology = native.topology
    selected = select(
        source,
        selection=selection,
        syntax=syntax,
        chemical_state=chemical_state,
        structure_indices=frames,
    )
    groups = topology.atoms.group_index.to_numpy(dtype=np.int64, na_value=-1)
    chosen = set(map(int, groups[np.asarray(selected, dtype=np.int64)]))
    graph, untyped = peptide_bondgraph(native, index)
    rows = _mapped_backbones(topology, graph)
    state = native.chemical_states._states[index]
    names = topology.atoms.atom_name.fillna("").tolist()
    group_names = topology.groups.group_name.fillna("").tolist()
    candidates, excluded, caps = [], [], []
    for bond in state.bonds.itertuples(index=False):
        a, b = int(bond.atom1_index), int(bond.atom2_index)
        if (names[a], names[b]) == ("N", "C"):
            a, b = b, a
        if (names[a], names[b]) != ("C", "N") or groups[a] == groups[b]:
            continue
        g, h = int(groups[a]), int(groups[b])
        if g not in rows and h not in rows:
            continue
        kind = getattr(bond, "bond_type", None)
        order = getattr(bond, "bond_order", None)
        link = dict(
            group_pair=(g, h),
            atom_pair=(a, b),
            typed=not pd.isna(kind),
            order_known=not pd.isna(order),
        )
        if (not pd.isna(kind) and kind != "covalent") or (
            not pd.isna(order) and order != 1
        ):
            excluded.append(dict(link, reason="incompatible_bond"))
        elif (
            g >= 0
            and h >= 0
            and (
                (
                    is_n_terminal_capping(group_names[g])
                    and h in rows
                    and rows[h].get("N") == b
                )
                or (
                    is_c_terminal_capping(group_names[h])
                    and g in rows
                    and rows[g].get("C") == a
                )
            )
        ):
            caps.append(link)
        elif (
            g not in rows
            or h not in rows
            or rows[g]["reason"]
            or rows[h]["reason"]
            or rows[g]["C"] != a
            or rows[h]["N"] != b
        ):
            excluded.append(dict(link, reason="unrecognized_backbone"))
        else:
            candidates.append(link)
    incoming = Counter(link["group_pair"][1] for link in candidates + caps)
    outgoing = Counter(link["group_pair"][0] for link in candidates + caps)
    links = []
    traversal = nx.Graph()
    traversal.add_nodes_from(g for g, row in rows.items() if not row["reason"])
    for link in sorted(candidates, key=lambda r: r["group_pair"]):
        g, h = link["group_pair"]
        if outgoing[g] > 1 or incoming[h] > 1:
            excluded.append(dict(link, reason="branched_backbone"))
        else:
            traversal.add_edge(g, h)
            links.append(link)
    endpoints = chosen.intersection(traversal)
    components, paths = _separations(traversal, endpoints, cutoff)
    selected_links = [
        link for link in links if endpoints.issuperset(link["group_pair"])
    ]
    result = dict(
        method="stored_backbone_connectivity",
        chemical_state_index=int(index),
        connectivity_completeness=state.connectivity_completeness,
        selected_group_indices=np.asarray(
            sorted(chosen.intersection(rows)), dtype=np.int64
        ),
        traversal_group_indices=np.asarray(sorted(traversal), dtype=np.int64),
        untyped_bond_count=untyped,
        backbones=list(rows.values()),
        links=links,
        cap_links=caps,
        excluded_links=excluded,
        component_by_group=components,
        atom_pairs=np.asarray(
            [r["atom_pair"] for r in selected_links], dtype=np.int64
        ).reshape(-1, 2),
        group_pairs=np.asarray(
            [r["group_pair"] for r in selected_links], dtype=np.int64
        ).reshape(-1, 2),
        separations=paths,
        max_separation=cutoff,
    )
    return result, native, graph


@signal(tags=["api", "chemical_states"])
@recorded_call(_CALLER, "chemical_states")
@arg_digest()
def get_peptide_links(
    molecular_system,
    selection="all",
    syntax="MolSysMT",
    *,
    chemical_state="reference",
    structure_indices="all",
    max_separation=None,
    return_recorda=False,
    skip_digestion=False,
):
    """Mapping observed peptide links and bounded group separations.

    Parameters
    ----------
    molecular_system : molecular system
        Inventory and stored chemical graph. A topology alone carries no bonds.
    selection : str, list, tuple or numpy.ndarray, default='all'
        Atoms identifying the requested endpoint groups. Traversal uses all groups.
    syntax : str, default='MolSysMT'
        Selection language for endpoint atoms.
    chemical_state : str, int or None, default='reference'
        Stored state. Use 'structure' for one common state across selected structures.
    structure_indices : str, int, list, tuple or numpy.ndarray, default='all'
        Structures for state resolution and selection.
    max_separation : int or None, default=None
        Positive upper bound in peptide links. None skips separation calculation.
    return_recorda : bool, default=False
        Return the report and its Recorda operation view.
    skip_digestion : bool, default=False
        Skip argument digestion for already validated inputs.

    Returns
    -------
    dict
        Directed C-to-N atom_pairs and group_pairs on selected endpoints,
        all traversal links, cap_links, backbones, excluded_links and chemical_state_index.
        Each separations row contains two ascending original group indices and
        their undirected shortest distance. component_by_group identifies
        disconnected groups by the minimum group index in each component.

    Notes
    -----
    Require unique named N, CA and C atoms of the expected elements and
    stored backbone edges. Untyped edges remain structural observations with
    typed=False. Reject incompatible link types, orders and competing branches.
    Neither chain labels nor gaps establish a link or a free terminus.

    See Also
    --------
    molsysmt.chemical_states.get_peptide_termini
        Recognizing complete terminal environments.

    Examples
    --------
    >>> import molsysmt as msm
    >>> m = msm.build.build_peptide("AlaValPro", engine="MolSysMT")
    >>> msm.chemical_states.get_peptide_links(m)["group_pairs"].tolist()
    [[0, 1], [1, 2]]

    .. admonition:: Tutorial with more examples

       See :ref:`Tutorial_Ensemble_Geometry` for the bounded graph.

    .. versionadded:: 1.0.0
    """
    result, _, _ = _observed_graph(
        molecular_system,
        selection,
        syntax,
        chemical_state,
        structure_indices,
        max_separation,
    )
    if captures_outputs():
        record_selection("endpoints", group_indices=result["selected_group_indices"])
        record_execution(
            "peptide_links",
            method=result["method"],
            chemical_state_index=result["chemical_state_index"],
            max_separation=max_separation,
            n_links=len(result["links"]),
            n_excluded=len(result["excluded_links"]),
            n_caps=len(result["cap_links"]),
            n_untyped=result["untyped_bond_count"],
            n_separations=len(result["separations"]),
        )
    return result
