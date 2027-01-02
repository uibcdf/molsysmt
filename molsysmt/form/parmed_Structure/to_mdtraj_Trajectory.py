from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="parmed.Structure")
@dep_digest("mdtraj")
@dep_digest("openmm")
def to_mdtraj_Trajectory(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from parmed.Structure to mdtraj.Trajectory.


    Parameters
    ----------
    item : molecular system
        ParmEd structure supplying topology, coordinates and optional unit cells.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include. Selected atoms retain source order;
        repeated indices are included once.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include. Coordinates and cells both follow
        the supplied order.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    mdtraj.Trajectory
        Selected topology and coordinates in nanometers, with corresponding unit
        cells when available. Atom serials and formal charges follow the
        selected atoms. The conversion report identifies omitted relationships
        and mechanical partial charges.

    Examples
    --------
    >>> import numpy as np
    >>> import molsysmt as msm
    >>> source = msm.convert(msm.systems['caffeine']['caffeine.mol2'],
    ...                      to_form='parmed.Structure')
    >>> converted = to_mdtraj_Trajectory(source)
    >>> np.allclose(converted.xyz[0], source.coordinates / 10)
    True

    .. versionadded:: 1.0.0
    """

    from mdtraj import Trajectory

    from molsysmt import pyunitwizard as puw
    from molsysmt._private.resident_inventory import retained_atoms

    from . import get_coordinates_from_atom
    from .get_structural_attributes import _selected_boxes
    from .to_mdtraj_Topology import _selected_mdtraj

    atom_indices = retained_atoms(
        item, atom_indices, to_mdtraj_Trajectory, provider="parmed"
    )
    topology = _selected_mdtraj(item, atom_indices)
    coordinates = get_coordinates_from_atom(
        item,
        indices=atom_indices,
        structure_indices=structure_indices,
        skip_digestion=True,
    )
    box = _selected_boxes(item, structure_indices)
    cells = {}
    if box is not None:
        cells["unitcell_lengths"] = puw.get_value(
            puw.quantity(box[:, :3], "angstrom"), to_unit="nm"
        )
        cells["unitcell_angles"] = box[:, 3:]
    return Trajectory(puw.get_value(coordinates, to_unit="nm"), topology, **cells)
