"""Keep a PRMTOP's contiguous molecule blocks on the source particle axis."""

import numpy as np
import pandas as pd

from molsysmt._private.smonitor import FileContentError
from molsysmt._recorda import record_conversion_result
from molsysmt.form.openmm_Topology._read_native import read_native


def _invalid(detail):
    return FileContentError(
        reason="invalid_amber_molecule_partition",
        message=f"Invalid AMBER ATOMS_PER_MOLECULE. {detail}",
    )


def _declared_counts(reader):
    # OpenMM's public Topology drops this section. Use the same parser snapshot
    # as the bonds, including when the caller supplies an in-memory reader.
    data = getattr(getattr(reader, "_prmtop", None), "_raw_data", {})
    if "ATOMS_PER_MOLECULE" not in data:
        return None
    try:
        counts = [int(value) for value in data["ATOMS_PER_MOLECULE"]]
        if "SOLVENT_POINTERS" in data and int(data["SOLVENT_POINTERS"][1]) != len(
            counts
        ):
            raise _invalid("The molecule count disagrees with SOLVENT_POINTERS.")
    except (IndexError, TypeError, ValueError) as exc:
        raise _invalid(
            "Expected integer counts and a valid SOLVENT_POINTERS section."
        ) from exc
    if not counts or min(counts) < 1 or sum(counts) != reader.topology.getNumAtoms():
        raise _invalid("Positive counts must cover every source particle exactly once.")
    return counts


def _assign(top, counts):
    # OpenMM groups are contiguous. A boundary inside a group would give one
    # native group two different owners. Refuse it before any subselection.
    groups = top.atoms["group_index"].to_numpy(dtype=np.int64)
    boundaries = np.cumsum(counts[:-1], dtype=np.int64)
    if np.any(groups[boundaries] == groups[boundaries - 1]):
        raise _invalid("A molecule boundary splits a group.")
    starts = np.zeros(top.n_groups, dtype=np.int64)
    starts[groups[boundaries]] = 1
    top.reset_molecules(len(counts))
    top.groups["molecule_index"] = pd.array(starts.cumsum(), dtype="Int64")
    top.rebuild_molecules(redefine_indices=False)
    top.rebuild_entities()


def read_inventory(reader, atom_indices):
    """Assign full native membership before projecting the requested particles."""
    counts = _declared_counts(reader)
    native = read_native(
        reader.topology,
        atom_indices=atom_indices,
        skip_digestion=True,
        assign_hierarchy=None if counts is None else lambda top: _assign(top, counts),
    )
    record_conversion_result(
        "amber_molecule_partition",
        membership="ATOMS_PER_MOLECULE"
        if counts is not None
        else "native_group_inference",
        n_declared_molecules=None if counts is None else len(counts),
        n_source_atoms=reader.topology.getNumAtoms(),
        n_selected_atoms=native.topology.n_atoms,
        n_selected_molecules=native.topology.n_molecules,
    )
    return native
