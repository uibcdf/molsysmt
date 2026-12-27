"""Preserve source labels and allocate new ones during solvent and ion addition."""

import numpy as np
import pandas as pd
from depdigest import dep_digest

from molsysmt._private.smonitor import StructuralInconsistencyError


def _validate_traversal(topology):
    """Check the provider axis before relying on positional correspondence."""
    for elements, kind in (
        (topology.atoms(), "atom"),
        (topology.residues(), "group"),
        (topology.chains(), "chain"),
    ):
        if any(element.index != index for index, element in enumerate(elements)):
            raise StructuralInconsistencyError(
                reason=f"OpenMM solvation requires {kind} traversal to agree with its positional indices; explicitly reorder the source before solvation.",
                caller="molsysmt.build.solvate",
            )


@dep_digest("openmm")
def validate_source(source):
    """Check original provider topologies before queries or copying normalize them."""
    from openmm.app import Topology

    items = source if isinstance(source, (list, tuple)) else (source,)
    for item in items:
        topology = (
            item if isinstance(item, Topology) else getattr(item, "topology", None)
        )
        if isinstance(topology, Topology):
            _validate_traversal(topology)


def capture(source, modeller):
    """Retain original nullable labels without interpreting them as integers."""
    from molsysmt.basic import get

    _validate_traversal(modeller.topology)
    atom_ids, group_indices = get(
        source, element="atom", atom_id=True, group_index=True
    )
    group_ids = get(source, element="group", group_id=True)
    return dict(
        atom_ids=list(atom_ids),
        group_ids=list(group_ids),
        group_indices=np.asarray(group_indices, dtype=np.int64),
    )


def fresh_ids(original, count):
    """Allocate decimal strings on one axis without parsing existing labels."""
    reserved = set(original.dropna())
    labels = []
    next_id = 1
    while len(labels) < count:
        label = str(next_id)
        if label not in reserved:
            labels.append(label)
        next_id += 1
    return pd.array(labels, dtype="string")


def _labels(original, source_to_output, n_output):
    output = pd.array([pd.NA] * n_output, dtype="string")
    retained = source_to_output >= 0
    output[source_to_output[retained]] = pd.array(original, dtype="string")[retained]
    new = np.ones(n_output, dtype=bool)
    new[source_to_output[retained]] = False
    output[new] = fresh_ids(output, np.count_nonzero(new))
    return output


def restore(output, labels, atom_map=None):
    """Label retained source sites and allocate only generated-site labels."""
    from molsysmt.basic import set

    n_source = len(labels["atom_ids"])
    forward = (
        np.arange(n_source, dtype=np.int64)
        if atom_map is None
        else np.asarray(atom_map[:n_source], dtype=np.int64)
    )
    group_map = np.full(len(labels["group_ids"]), -1, dtype=np.int64)
    if atom_map is None:
        group_map[:] = np.arange(len(group_map))
    else:
        retained = forward >= 0
        groups = output.topology.atoms["group_index"].to_numpy(dtype=np.int64)
        group_map[labels["group_indices"][retained]] = groups[forward[retained]]
    set(
        output,
        element="atom",
        atom_id=_labels(labels["atom_ids"], forward, output.topology.n_atoms).to_numpy(
            dtype=object
        ),
    )
    set(
        output,
        element="group",
        group_id=_labels(
            labels["group_ids"], group_map, output.topology.n_groups
        ).to_numpy(dtype=object),
    )
