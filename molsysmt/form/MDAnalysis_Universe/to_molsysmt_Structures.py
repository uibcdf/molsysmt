import numpy as np

from molsysmt._private.argdigest import arg_digest
from molsysmt._recorda import captures_outputs, record_conversion_result

from .get_structural_attributes import (
    _OPTIONAL_FIELDS,
    _get_frame_indices,
    _read_fields,
)


@arg_digest(form="MDAnalysis.Universe")
def to_molsysmt_Structures(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from MDAnalysis.Universe to molsysmt.Structures.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysmt.Structures
        Selected structures in request order. Each visit captures coordinates,
        velocities, time and cell together. A missing optional value omits
        its whole series. The reader returns to its original frame.


    .. versionadded:: 1.0.0
    """

    from molsysmt.native.structures import Structures

    if not hasattr(item, "trajectory") or item.trajectory is None:
        return Structures()

    frames = _get_frame_indices(item, structure_indices)
    coverage = dict.fromkeys(_OPTIONAL_FIELDS, 0) if captures_outputs() else None
    fields = _read_fields(
        item,
        atom_indices,
        frames,
        ("coordinates", "velocities", "time", "box"),
        coverage=coverage,
    )
    tmp_item = Structures(
        structure_id=np.asarray(frames, dtype=np.int64), **fields, skip_digestion=True
    )
    if coverage is not None:
        from molsysmt._recorda import _recorded_indices

        record_conversion_result(
            "mdanalysis_structures",
            engine="MDAnalysis.Universe.trajectory",
            n_structures=len(frames),
            visits="one_per_requested_row",
            restored_frame=int(item.trajectory.frame),
            fields=[name for name, value in fields.items() if value is not None],
            unavailable=[name for name, value in fields.items() if value is None],
            source_atom_indices=_recorded_indices(atom_indices),
            source_structure_indices=_recorded_indices(frames),
            observed_structure_counts=coverage,
        )
    return tmp_item
