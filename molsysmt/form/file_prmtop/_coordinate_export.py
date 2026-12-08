"""Align separately supplied positions with an extracted AMBER topology."""

import numpy as np

from molsysmt._private.smonitor import ArgumentError
from molsysmt._private.variables import is_all


def prepare_export(item, atom_indices, coordinates, caller):
    from molsysmt.form.openmm_AmberPrmtopFile.to_openmm_Topology import (
        to_openmm_Topology,
    )

    from .to_openmm_AmberPrmtopFile import to_openmm_AmberPrmtopFile

    if coordinates is None or coordinates.shape[0] == 0:
        raise ArgumentError(
            "coordinates",
            value=coordinates,
            caller=caller,
            message="An AMBER topology needs supplied coordinates for this export.",
        )
    reader = to_openmm_AmberPrmtopFile(item, skip_digestion=True)
    total = reader.topology.getNumAtoms()
    if not is_all(atom_indices):
        # OpenMM topology extraction follows the source order and coalesces duplicates.
        atom_indices = np.unique(np.asarray(atom_indices, dtype=np.int64))
        if atom_indices.size and (atom_indices[0] < 0 or atom_indices[-1] >= total):
            raise ArgumentError("atom_indices", value=atom_indices, caller=caller)
        if coordinates.shape[1] == total:
            coordinates = coordinates[:, atom_indices, :]
    retained = total if is_all(atom_indices) else len(atom_indices)
    if coordinates.shape[1] != retained:
        raise ArgumentError(
            "coordinates",
            value=coordinates.shape,
            caller=caller,
            message=f"Supply coordinates for the {retained} selected atoms in source order or all {total} atoms.",
        )
    topology = to_openmm_Topology(
        reader, atom_indices=atom_indices, skip_digestion=True
    )
    return topology, coordinates
