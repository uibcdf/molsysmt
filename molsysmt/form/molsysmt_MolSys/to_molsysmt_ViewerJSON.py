from molsysmt._private.argdigest import arg_digest
from molsysmt.form.molsysmt_Structures.to_molsysmt_ViewerJSON import (
    to_molsysmt_ViewerJSON as structures_to_viewer,
)
from molsysmt.form.molsysmt_ViewerJSON._from_native import (
    export_native as topology_to_viewer,
)
from molsysmt.native import ViewerJSON


def _json_list(values):
    """Normalize nullable numerical fields with the topology export's JSON rules."""
    from molsysmt.form.molsysmt_ViewerJSON._from_native import _series_to_list

    return [] if values is None else _series_to_list(values)


@arg_digest(form="molsysmt.MolSys")
def to_molsysmt_ViewerJSON(
    item, skip_digestion=False, *, atom_indices="all", structure_indices="all"
):
    """
    Converting from molsysmt.MolSys to molsysmt.ViewerJSON.


    Parameters
    ----------
    item : molsysmt.MolSys
        Source of the graphics projection.
    atom_indices : int, list, tuple or numpy.ndarray, default='all'
        Zero-based atoms to include.
    structure_indices : int, list, tuple or numpy.ndarray, default='all'
        Structure positions in requested order, including repetitions.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysmt.ViewerJSON
        Resulting object in molsysmt.ViewerJSON form.


    .. versionadded:: 1.0.0
    """

    from molsysmt._recorda import record_conversion_result
    from molsysmt.form._graphics import require_axes

    require_axes(atom_indices, structure_indices)
    item = item.extract(
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        copy_if_all=False,
        skip_digestion=True,
    )
    viewer = ViewerJSON()
    if item.structures is not None:
        viewer = structures_to_viewer(item.structures, skip_digestion=True)
    if item.topology is not None:
        topology = topology_to_viewer(
            item.topology, chemical_states=item.chemical_states, skip_digestion=True
        )
        viewer.data["atoms"] = topology.data["atoms"]
        viewer.data["bonds"] = topology.data["bonds"]

    partial_charge = (
        []
        if item.molecular_mechanics is None
        else _json_list(item.molecular_mechanics.partial_charge)
    )
    if partial_charge:
        viewer.data["atoms"]["partial_charge"] = partial_charge

    record_conversion_result(
        "graphics_projection",
        n_atoms=len(viewer.data["atoms"]["atom_id"]),
        n_structures=len(viewer.data["structures"]),
        n_bonds=len(viewer.data["bonds"]["atom_pairs"]),
    )
    return viewer
