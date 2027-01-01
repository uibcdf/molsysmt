"""Project native assembly operations onto an explicitly retained chain axis."""

from collections.abc import Mapping
from copy import deepcopy

import numpy as np

from molsysmt import pyunitwizard as puw


def restrict_to_atoms(catalogue, topology, atom_indices):
    """Map operations to chains in order of first selected atom occurrence."""
    chains = (
        topology.atoms.iloc[atom_indices]["chain_index"].dropna().astype(int).unique()
    )
    return restrict(catalogue, {int(old): new for new, old in enumerate(chains)})


def restrict(catalogue, chain_index_map):
    """Retain complete operations and remap chains without aliasing the source."""
    retained = {}
    for assembly_id, assembly in deepcopy(catalogue).items():
        chains = assembly["chain_indices"]
        if len(chains) and isinstance(chains[0], (list, tuple, np.ndarray)):
            operations = [
                i
                for i, indices in enumerate(chains)
                if all(int(index) in chain_index_map for index in indices)
            ]
            if not operations:
                continue
            assembly["chain_indices"] = [
                [chain_index_map[int(index)] for index in chains[i]] for i in operations
            ]
            for field in ("rotations", "translations"):
                values = assembly[field]
                if isinstance(values, (list, tuple)):
                    assembly[field] = [values[i] for i in operations]
                else:
                    assembly[field] = values[operations]
        else:
            if not all(int(index) in chain_index_map for index in chains):
                continue
            assembly["chain_indices"] = [
                chain_index_map[int(index)] for index in chains
            ]
        retained[assembly_id] = assembly
    return retained or None


def _chain_indices(values):
    array = np.asarray(values)
    if array.size == 0:
        array = np.asarray([], dtype=np.int64)
    if array.ndim != 1 or array.dtype.kind not in "iu":
        raise ValueError("Bioassembly chain indices must be one-dimensional integers.")
    if array.dtype.kind == "u" and np.any(array > np.iinfo(np.int64).max):
        raise ValueError("Bioassembly chain indices exceed the supported range.")
    array = array.astype(np.int64, copy=False)
    if np.any(array < 0):
        raise ValueError("Bioassembly chain indices must be nonnegative.")
    return array


def prepare_bioassembly(value):
    """Validate assembly operations and convert translations explicitly to nm."""
    if value is None:
        return None
    if not isinstance(value, Mapping):
        raise ValueError("Bioassembly must be a mapping of assembly IDs to operations.")

    prepared = []
    seen = set()
    for key, assembly in value.items():
        assembly_id = str(key)
        if not assembly_id or assembly_id in seen:
            raise ValueError("Bioassembly IDs must be unique nonempty strings.")
        seen.add(assembly_id)
        if not isinstance(assembly, Mapping) or set(assembly) != {
            "chain_indices",
            "rotations",
            "translations",
        }:
            raise ValueError(
                "Bioassembly operations require chain_indices, rotations, and translations."
            )

        rotations = np.asarray(assembly["rotations"], dtype=np.float64)
        if rotations.size == 0:
            rotations = np.empty((0, 3, 3), dtype=np.float64)
        if rotations.ndim != 3 or rotations.shape[1:] != (3, 3):
            raise ValueError(
                "Bioassembly rotations must have shape (n_operations, 3, 3)."
            )
        if not np.isfinite(rotations).all():
            raise ValueError("Bioassembly rotations must be finite.")
        n_operations = rotations.shape[0]

        raw_translations = assembly["translations"]
        if isinstance(raw_translations, (list, tuple)):
            if not all(puw.is_quantity(entry) for entry in raw_translations):
                raise ValueError("Bioassembly translations must carry length units.")
            translations = np.asarray(
                [puw.get_value(entry, to_unit="nm") for entry in raw_translations],
                dtype=np.float64,
            )
        elif puw.is_quantity(raw_translations):
            translations = np.asarray(
                puw.get_value(raw_translations, to_unit="nm"), dtype=np.float64
            )
        else:
            raise ValueError("Bioassembly translations must carry length units.")
        if n_operations == 0 and translations.size == 0:
            translations = np.empty((0, 3), dtype=np.float64)
        if (
            translations.shape != (n_operations, 3)
            or not np.isfinite(translations).all()
        ):
            raise ValueError(
                "Bioassembly translations must have finite shape (n_operations, 3)."
            )

        raw_chains = assembly["chain_indices"]
        if not isinstance(raw_chains, (list, tuple, np.ndarray)):
            raise ValueError("Bioassembly chain indices must be a sequence.")
        if len(raw_chains) and isinstance(raw_chains[0], (list, tuple, np.ndarray)):
            scope = "per_operation"
            if len(raw_chains) != n_operations:
                raise ValueError(
                    "Bioassembly chain sets must match the operation count."
                )
            sets = [_chain_indices(indices) for indices in raw_chains]
        else:
            scope = "common"
            sets = [_chain_indices(raw_chains)]
        offsets = np.zeros(len(sets) + 1, dtype=np.int64)
        offsets[1:] = np.cumsum([len(indices) for indices in sets])
        indices = np.concatenate(sets) if sets else np.empty(0, dtype=np.int64)
        prepared.append((assembly_id, scope, indices, offsets, rotations, translations))
    return prepared
