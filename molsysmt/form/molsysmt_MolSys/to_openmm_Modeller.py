from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="molsysmt.MolSys")
@dep_digest("openmm")
def to_openmm_Modeller(
    item,
    atom_indices="all",
    structure_indices="all",
    skip_digestion=False,
    *,
    box_basis="preserve",
):
    """
    Converting from molsysmt.MolSys to openmm.Modeller.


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
    box_basis : {'preserve', 'reduce'}, default='preserve'
        'reduce' uses an equivalent basis for a single already aligned periodic box.
        Positions stay in the input Cartesian axes.

    Returns
    -------
    openmm.Modeller
        Resulting object in openmm.Modeller form.


    .. versionadded:: 1.0.0
    """

    from openmm.app import Modeller

    from molsysmt import pyunitwizard as puw
    from molsysmt.form.openmm_Topology._from_native import native_atom_order

    from . import get_coordinates_from_atom
    from .to_openmm_Topology import to_openmm_Topology

    atom_indices = native_atom_order(atom_indices)
    tmp_topology = to_openmm_Topology(
        item,
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        box_basis=box_basis,
        skip_digestion=True,
    )
    tmp_positions = get_coordinates_from_atom(
        item,
        indices=atom_indices,
        structure_indices=structure_indices,
        skip_digestion=True,
    )
    tmp_positions = puw.convert(tmp_positions, to_form="openmm.unit")

    tmp_item = Modeller(tmp_topology, tmp_positions[0])

    return tmp_item
