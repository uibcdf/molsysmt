"""Initialize a PDBFixer repair context with a selected in-memory OpenMM pose."""

from io import StringIO

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import ArgumentError
from molsysmt._private.variables import is_all


def apply_pose_box(fixer, box, source_form, structure_indices):
    """Pair the first selected PDBFixer pose with its selected periodic cell."""
    from molsysmt._recorda import record_conversion_result

    from ..openmm_Topology.set import set_box_to_system

    if box is None:
        return
    set_box_to_system(fixer.topology, value=box[:1])
    record_conversion_result(
        "companion_box",
        source_form=source_form,
        structure_index=0 if is_all(structure_indices) else int(structure_indices[0]),
    )


def from_selected_openmm(topology, retained, coordinates, caller):
    from ..openmm_Topology.extract import extract

    selected = extract(topology, atom_indices=retained, skip_digestion=True)
    return from_owned_openmm(selected, coordinates, caller)


def from_owned_openmm(selected, coordinates, caller):
    """Initialize repair templates for an already detached, selected topology."""
    from openmm import unit
    from pdbfixer import PDBFixer

    positions = np.array(
        puw.get_value(coordinates, to_unit="nm"), dtype=float, copy=True
    )
    if not np.isfinite(positions).all():
        raise ArgumentError(
            "coordinates", caller=caller, message="Positions must be finite."
        )

    # PDBFixer's public constructor loads its repair templates only from a
    # nonempty file. This initializer carries no sequence or modification records.
    with StringIO(
        "ATOM      1  CA  GLY A   1       0.000   0.000   0.000  1.00  0.00           C\nEND\n"
    ) as seed:
        fixer = PDBFixer(pdbfile=seed)
    fixer.topology = selected
    fixer.positions = unit.Quantity(positions, unit.nanometer)
    return fixer
