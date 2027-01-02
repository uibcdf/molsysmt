import numpy as np
from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="mdtraj.Trajectory")
@dep_digest("parmed")
@dep_digest("openmm")
def to_parmed_Structure(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from mdtraj.Trajectory to parmed.Structure.


    Parameters
    ----------
    item : molecular system
        MDTraj trajectory supplying topology, coordinates and optional unit cells.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include. Selected atoms retain source order;
        repeated indices are included once.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include, preserving the supplied order.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    parmed.Structure
        Topology with all selected coordinates and available cells. ParmEd stores
        lengths in angstroms and cell angles in degrees. The report identifies
        omitted times. Force-field parameters are not inferred from MDTraj topology.

    Examples
    --------
    >>> import molsysmt as msm
    >>> source = msm.convert(msm.systems['Trp-Cage']['1l2y.pdb'],
    ...                      to_form='mdtraj.Trajectory', structure_indices=[0],
    ...                      selection=[0])
    >>> converted = to_parmed_Structure(source)
    >>> np.allclose(converted.get_coordinates('all'), source.xyz * 10)
    True

    .. versionadded:: 1.0.0
    """

    from molsysmt import pyunitwizard as puw
    from molsysmt._private.variables import is_all
    from molsysmt._recorda import captures_outputs, record_conversion_result
    from molsysmt.form.mdtraj_Topology._selection import retained_atoms
    from molsysmt.form.mdtraj_Topology.to_parmed_Structure import (
        to_parmed_Structure as topology_to_parmed_Structure,
    )
    from molsysmt.form.parmed_Structure._from_native import reject_limitations

    from . import get_coordinates_from_atom

    atom_indices = retained_atoms(item, atom_indices, to_parmed_Structure)
    if (
        not is_all(atom_indices)
        and not len(atom_indices)
        and (item.n_frames if is_all(structure_indices) else len(structure_indices))
    ):
        reject_limitations(
            [
                (
                    "coordinates",
                    "ParmEd cannot store a coordinate series with zero atoms.",
                    "structures",
                )
            ],
            "mdtraj.Trajectory",
        )

    tmp_item = topology_to_parmed_Structure(
        item.topology, atom_indices=atom_indices, skip_digestion=True
    )
    coordinates = get_coordinates_from_atom(
        item,
        indices=atom_indices,
        structure_indices=structure_indices,
        skip_digestion=True,
    )
    # Promote MDTraj's float32 values before scaling into ParmEd's float64 storage.
    positions = np.asarray(puw.get_value(coordinates, to_unit="nm"), dtype=np.float64)
    tmp_item.coordinates = puw.get_value(
        puw.quantity(positions, "nm"), to_unit="angstrom"
    )
    # Both providers store the same six cell parameters. A vector round trip
    # through the rounded PBC getters can change even a right angle.
    lengths, angles = item.unitcell_lengths, item.unitcell_angles
    if lengths is not None and angles is not None:
        if not is_all(structure_indices):
            lengths, angles = lengths[structure_indices], angles[structure_indices]
        tmp_item.box = np.column_stack(
            (
                puw.get_value(
                    puw.quantity(lengths.astype(np.float64), "nm"), to_unit="angstrom"
                ),
                angles,
            )
        )
    if captures_outputs():
        record_conversion_result(
            "mdtraj_parmed_geometry",
            n_structures=len(coordinates),
            box_transferred=tmp_item.box is not None,
            time_omitted=item.time is not None and bool(len(coordinates)),
        )

    return tmp_item
