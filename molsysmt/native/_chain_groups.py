"""Compact declared chain/group membership, independent of atomic realization."""

import numpy as np
import pandas as pd

from molsysmt._private.argdigest.argument._correspondence_axes import flat_axis
from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError
from molsysmt._private.variables import is_all


def pack(topology, memberships):
    if memberships is None:
        return None
    if len(memberships) != topology.n_chains:
        raise ArgumentError(
            "chain_groups", message="Provide one ordered group list per native chain."
        )
    offsets = [0]
    pieces = []
    for members in memberships:
        values = flat_axis(members, "chain_groups", "Topology.set_chain_groups")
        if (
            values is None
            or isinstance(values, str)
            or np.any(values >= topology.n_groups)
        ):
            raise ArgumentError(
                "chain_groups",
                message="Chain groups require valid source group indices.",
            )
        if len(np.unique(values)) != len(values):
            raise ArgumentError(
                "chain_groups", message="A group may occur only once within a chain."
            )
        pieces.append(values)
        offsets.append(offsets[-1] + len(values))
    offsets = np.asarray(offsets, dtype=np.int64)
    groups = np.concatenate(pieces) if pieces else np.empty(0, dtype=np.int64)
    # Existing atom membership is evidence, never silently replaced by a declaration.
    check_declared_atom_membership(
        topology.atoms["group_index"], topology.atoms["chain_index"], pieces
    )
    offsets.flags.writeable = groups.flags.writeable = False
    return offsets, groups


def check_declared_atom_membership(atom_groups, atom_chains, memberships):
    declared = [set(groups) for groups in memberships]
    for group, chain in zip(atom_groups, atom_chains, strict=True):
        if pd.isna(chain):
            continue
        if not 0 <= chain < len(declared):
            raise StructuralInconsistencyError(
                reason="Atom references an undeclared chain row."
            )
        if not pd.isna(group) and group not in declared[chain]:
            raise StructuralInconsistencyError(
                reason="Declared chain groups conflict with stored atom membership."
            )


def _check_chain_rows(chains, n_chains):
    if np.any(chains < -1) or np.any(chains >= n_chains):
        raise StructuralInconsistencyError(
            reason="Atom references an undeclared chain row."
        )


def _native_chain_rows(topology):
    chains = topology.atoms["chain_index"]
    if (chains < 0).any():
        raise StructuralInconsistencyError(
            reason="Atom references an undeclared chain row."
        )
    return chains.to_numpy(dtype=np.int64, na_value=-1)


def by_chain(topology):
    declared = getattr(topology, "_chain_group_membership", None)
    if declared is not None:
        offsets, indices = declared
        if len(offsets) != topology.n_chains + 1 or np.any(
            indices >= topology.n_groups
        ):
            raise StructuralInconsistencyError(
                reason="Chain/group inventory changed; explicitly remap or reset its membership."
            )
        memberships = [
            indices[offsets[i] : offsets[i + 1]] for i in range(topology.n_chains)
        ]
        check_declared_atom_membership(
            topology.atoms["group_index"], topology.atoms["chain_index"], memberships
        )
        return memberships
    result = [set() for _ in range(topology.n_chains)]
    _check_chain_rows(_native_chain_rows(topology), topology.n_chains)
    for group, chain in topology.atoms[["group_index", "chain_index"]].itertuples(
        index=False, name=None
    ):
        if not pd.isna(group) and not pd.isna(chain):
            result[int(chain)].add(int(group))
    return [np.asarray(sorted(groups), dtype=np.int64) for groups in result]


def by_group(topology):
    if getattr(topology, "_chain_group_membership", None) is None:
        return infer_by_group(
            topology.atoms["group_index"].to_numpy(dtype=np.int64, na_value=-1),
            _native_chain_rows(topology),
            topology.n_groups,
            topology.n_chains,
        )
    result = [[] for _ in range(topology.n_groups)]
    for chain, groups in enumerate(by_chain(topology)):
        for group in groups:
            result[int(group)].append(chain)
    return result


def infer_by_group(group_indices, chain_indices, n_groups, n_chains):
    """Collect known chain positions at each group position from atom columns."""
    _check_chain_rows(chain_indices, n_chains)
    memberships = [set() for _ in range(n_groups)]
    for group, chain in zip(group_indices, chain_indices, strict=True):
        if 0 <= group < n_groups and 0 <= chain < n_chains:
            memberships[group].add(int(chain))
    return [sorted(chains) for chains in memberships]


def project_by_group(memberships, indices, values=None):
    """Return one chain value, several ordered values, or None per group."""
    if not is_all(indices):
        memberships = [memberships[index] for index in indices]
    if values is not None:
        memberships = [values[chains].tolist() for chains in memberships]
    return [chains[0] if len(chains) == 1 else chains or None for chains in memberships]


def uses_declared_hierarchy(topology):
    return (
        topology.n_atoms == 0
        or getattr(topology, "_chain_group_membership", None) is not None
    )
