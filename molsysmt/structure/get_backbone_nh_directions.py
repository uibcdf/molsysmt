"""Reading observed amide directions and constructing virtual unit bisectors."""

import numpy as np
import pandas as pd
from smonitor import signal

from molsysmt._private.argdigest import arg_digest
from molsysmt._recorda import (
    captures_outputs,
    record_execution,
    record_selection,
    recorded_call,
)

from ._ensemble_moments import PairReducer, admit, run_blocks
from ._geometry_endpoints import Endpoint

_CALLER = "molsysmt.structure.get_backbone_nh_directions"


def _site_map(observed, native, graph):
    incoming = {}
    for link in observed["links"] + observed["cap_links"]:
        incoming.setdefault(link["group_pair"][1], []).append(link)
    selected = set(observed["selected_group_indices"])
    atoms = native.topology.atoms
    elements = atoms.atom_type.fillna("").tolist()
    state = native.chemical_states._states[observed["chemical_state_index"]]
    attrs = state.atom_attributes
    sites = []
    pairs = []
    for row in observed["backbones"]:
        g = row["group_index"]
        if g not in selected:
            continue
        site = dict(
            row, mode="unavailable", previous_group_index=None, previous_C=None, H=None
        )
        sites.append(site)
        if row["reason"]:
            continue
        if row["group_name"] in {"PRO", "HYP"}:
            site["reason"] = "substituted_nitrogen"
            continue
        parents = incoming.get(g, [])
        if len(parents) != 1:
            site["reason"] = "no_unique_incoming_link"
            continue
        parent = parents[0]
        n, ca = row["N"], row["CA"]
        c = parent["atom_pair"][0]
        site.update(previous_group_index=parent["group_pair"][0], previous_C=c)
        neighbors = set(map(int, graph.neighbors(n)))
        hydrogens = {i for i in neighbors if elements[i] == "H"}
        if neighbors - hydrogens != {c, ca} or len(hydrogens) > 1:
            site["reason"] = "ambiguous_nitrogen_neighbors"
            continue
        values = attrs.iloc[n] if len(attrs.columns) else {}
        charge = values.get("formal_charge")
        counts = [
            values.get(k) for k in ("n_implicit_hydrogens", "n_explicit_hydrogens")
        ]
        if (not pd.isna(charge) and charge != 0) or any(
            not pd.isna(v) and v > 1 for v in counts
        ):
            site["reason"] = "incompatible_protonation"
            continue
        if hydrogens:
            h = next(iter(hydrogens))
            if graph.degree(h) != 1 or any(not pd.isna(v) and v > 0 for v in counts):
                site["reason"] = "ambiguous_hydrogen"
                continue
            site.update(mode="observed", H=h)
            pairs.append((n, h))
        else:
            if all(not pd.isna(v) for v in counts) and sum(counts) != 1:
                site["reason"] = "incompatible_protonation"
                continue
            site.update(mode="virtual")
            pairs.extend(((n, c), (n, ca)))
    return sites, np.asarray(pairs, dtype=np.int64).reshape(-1, 2)


class _NH(PairReducer):
    def initialize(self, metadata):
        super().initialize(metadata)
        shape = (self.n_rows, len(self.sites))
        self.directions = np.full((*shape, 3), np.nan)
        self.status = np.full(shape, "unavailable", dtype="U11")
        self.reasons = np.empty(shape, dtype="U32")
        self.reasons[:] = [s["reason"] or "" for s in self.sites]
        self.plan = []
        pos = 0
        for k, site in enumerate(self.sites):
            mode = site["mode"]
            if mode != "unavailable":
                self.plan.append((k, pos, mode))
                pos += 1 if mode == "observed" else 2

    def accumulate(self, rows, lengths, directions, valid):
        valid &= lengths > 0
        for column, pos, mode in self.plan:
            ok = valid[:, pos].copy()
            vectors = directions[:, pos]
            if mode == "virtual":
                ok &= valid[:, pos + 1]
                vectors = -(vectors + directions[:, pos + 1])
                norms = np.linalg.norm(vectors, axis=1)
                ok &= norms > 1e-12
                vectors[ok] /= norms[ok, None]
            self.directions[rows, column][ok] = vectors[ok]
            self.status[rows, column][ok] = mode
            self.reasons[rows, column][~ok] = "degenerate_or_missing_vectors"

    def result(self):
        return dict(
            directions=self.directions, status=self.status, reasons=self.reasons
        )


@signal(tags=["api", "structure"])
@recorded_call(_CALLER, "structure")
@arg_digest()
def get_backbone_nh_directions(
    molecular_system,
    selection="all",
    structure_indices="all",
    *,
    chemical_state="reference",
    pbc=True,
    chunk=64,
    syntax="MolSysMT",
    return_recorda=False,
    skip_digestion=False,
):
    """Measuring observed and virtual peptide N–H unit directions.

    Parameters
    ----------
    molecular_system : molecular system
        Coordinate inventory and stored peptide connectivity.
    selection : str, list, tuple or numpy.ndarray, default='all'
        Atoms identifying the requested amide groups. Anchors can be outside.
    structure_indices : str, int, list, tuple or numpy.ndarray, default='all'
        Source structures in output order, including repeats.
    chemical_state : str, int or None, default='reference'
        State defining the graph. 'structure' requires one common state.
    pbc : bool, default=True
        Use minimum images when boxes are present.
    chunk : int, default=64
        Maximum number of structures in each geometry block.
    syntax : str, default='MolSysMT'
        Selection language for amide groups.
    return_recorda : bool, default=False
        Return the report and its Recorda operation view.
    skip_digestion : bool, default=False
        Skip argument digestion for already validated inputs.

    Returns
    -------
    dict
        Unit directions with shape (n_structures, n_sites, 3), status and reasons
        per observation, sites with source atom and group indices, and the
        selected chemical_state_index. Unavailable directions are NaN.

    Notes
    -----
    A unique indexed H on an eligible amide supplies an observed vector.
    Otherwise a virtual direction uses the normalized negative sum of the
    two unit directions from N to the preceding C and current CA, assuming
    an ordinary neutral secondary amide. Contradictory protonation, proline,
    missing links and degenerate geometry stay unavailable. A virtual
    direction assigns neither hydrogen occupancy nor chemical state.

    See Also
    --------
    molsysmt.chemical_states.get_peptide_links
        Mapping the source peptide graph.

    Examples
    --------
    >>> import molsysmt as msm
    >>> m = msm.build.build_peptide("AlaValPro", engine="MolSysMT")
    >>> msm.structure.get_backbone_nh_directions(m)["status"].tolist()
    [['unavailable', 'observed', 'unavailable']]

    .. admonition:: Tutorial with more examples

       See :ref:`Tutorial_Ensemble_Geometry` for the virtual direction rule.

    .. versionadded:: 1.0.0
    """
    from molsysmt.chemical_states.get_peptide_links import _observed_graph
    from molsysmt.pbc import has_pbc

    observed, native, graph = _observed_graph(
        molecular_system, selection, syntax, chemical_state, structure_indices, None
    )
    sites, pairs = _site_map(observed, native, graph)
    universe = np.unique(pairs)
    endpoint = Endpoint(
        molecular_system,
        universe,
        structure_indices,
        False,
        None,
        syntax,
        caller=_CALLER,
    )
    ns = len(endpoint.frames)
    limit = admit(
        _CALLER, len(pairs), len(universe), ns, chunk, extra=256 * ns * len(sites)
    )
    periodic = bool(ns and len(pairs) and pbc and has_pbc(molecular_system))
    reducer = _NH(_CALLER, np.searchsorted(universe, pairs), periodic, ns)
    reducer.sites = sites
    report = run_blocks(endpoint, universe, reducer, limit)
    report.update(
        sites=sites,
        structure_indices=endpoint.frames.copy(),
        chemical_state_index=observed["chemical_state_index"],
        group_indices=np.asarray([s["group_index"] for s in sites], dtype=np.int64),
        pbc=periodic,
        pbc_requested=bool(pbc),
        method="indexed_h_or_negative_unit_bisector",
    )
    if captures_outputs():
        record_selection(
            "axes",
            structure_indices=endpoint.frames,
            group_indices=report["group_indices"],
        )
        record_execution(
            "backbone_nh",
            method=report["method"],
            chemical_state_index=report["chemical_state_index"],
            pbc=periodic,
            pbc_requested=bool(pbc),
            outcomes={
                k: int((report["status"] == k).sum())
                for k in ("observed", "virtual", "unavailable")
            },
        )
    return report
