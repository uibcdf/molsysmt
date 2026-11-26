from copy import deepcopy

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError
from molsysmt._private.variables import is_all


@arg_digest(form="molsysmt.Structures")
def merge(items, atom_indices="all", structure_indices="all", skip_digestion=False):
    """
    Merging multiple items into a single item of form molsysmt.Structures.


    Parameters
    ----------
    items : object
        Argument items.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysmt.Structures
        Resulting object in molsysmt.Structures form.


    .. versionadded:: 1.0.0
    """

    from molsysmt.native import Structures

    n_items = len(items)

    if n_items == 0:
        return Structures()

    output = Structures()

    if is_all(atom_indices):
        atom_indices = ["all" for ii in range(n_items)]

    if is_all(structure_indices):
        structure_indices = ["all" for ii in range(n_items)]

    if len(atom_indices) != n_items:
        raise ArgumentError(
            "atom_indices",
            value=atom_indices,
            caller="molsysmt.form.molsysmt_Structures.merge",
        )

    if len(structure_indices) != n_items:
        raise ArgumentError(
            "structure_indices",
            value=structure_indices,
            caller="molsysmt.form.molsysmt_Structures.merge",
        )

    # We need to set n_structures before checking it
    first_structure_indices = structure_indices[0]
    if is_all(first_structure_indices):
        n_structures = items[0].n_structures
        output.box = deepcopy(items[0].box)
        output.structure_id = deepcopy(items[0].structure_id)
        output.time = deepcopy(items[0].time)
    else:
        n_structures = len(first_structure_indices)
        output.box = (
            None
            if items[0].box is None
            else items[0].box[first_structure_indices, :, :]
        )
        output.structure_id = (
            None
            if items[0].structure_id is None
            else items[0].structure_id[first_structure_indices]
        )
        output.time = (
            None if items[0].time is None else items[0].time[first_structure_indices]
        )

    output.alternate_location = [{} for ii in range(n_structures)]

    list_coordinates = []
    list_velocities = []
    list_b_factor = []
    list_occupancy = []

    count_n_atoms = 0

    for aux_item, aux_atom_indices, aux_structure_indices in zip(
        items, atom_indices, structure_indices
    ):
        aux_n_atoms = 0
        if is_all(aux_structure_indices):
            aux_n_atoms = (
                aux_item.n_atoms if is_all(aux_atom_indices) else len(aux_atom_indices)
            )

            if aux_n_atoms > 0:
                if n_structures != aux_item.n_structures:
                    raise StructuralInconsistencyError(
                        reason=f"Inconsistent number of structures: {n_structures} vs {aux_item.n_structures}",
                        caller="molsysmt.form.molsysmt_Structures.merge",
                    )

                if is_all(aux_atom_indices):
                    list_coordinates.append(aux_item.coordinates)
                    list_velocities.append(aux_item.velocities)
                    list_b_factor.append(aux_item.b_factor)
                else:
                    list_coordinates.append(
                        aux_item.coordinates[:, aux_atom_indices, :]
                        if aux_item.coordinates is not None
                        else None
                    )
                    list_velocities.append(
                        aux_item.velocities[:, aux_atom_indices, :]
                        if aux_item.velocities is not None
                        else None
                    )
                    list_b_factor.append(
                        aux_item.b_factor[:, aux_atom_indices]
                        if aux_item.b_factor is not None
                        else None
                    )

                if aux_item.alternate_location is not None:
                    for ii, alt_loc_dict in enumerate(aux_item.alternate_location):
                        if alt_loc_dict is not None:
                            for key, value in alt_loc_dict.items():
                                output.alternate_location[ii][key + count_n_atoms] = (
                                    value
                                )
        else:
            aux_n_structure_indices = len(aux_structure_indices)

            if aux_n_structure_indices > 0:
                if n_structures != aux_n_structure_indices:
                    raise StructuralInconsistencyError(
                        reason=f"Inconsistent number of structures: {n_structures} vs {aux_n_structure_indices}",
                        caller="molsysmt.form.molsysmt_Structures.merge",
                    )

                aux_n_atoms = (
                    aux_item.n_atoms
                    if is_all(aux_atom_indices)
                    else len(aux_atom_indices)
                )

                if aux_n_atoms > 0:
                    if is_all(aux_atom_indices):
                        list_coordinates.append(
                            aux_item.coordinates[aux_structure_indices, :, :]
                            if aux_item.coordinates is not None
                            else None
                        )
                        list_velocities.append(
                            aux_item.velocities[aux_structure_indices, :, :]
                            if aux_item.velocities is not None
                            else None
                        )
                        list_b_factor.append(
                            aux_item.b_factor[aux_structure_indices, :]
                            if aux_item.b_factor is not None
                            else None
                        )
                    else:
                        tmp = (
                            aux_item.coordinates[aux_structure_indices, :, :]
                            if aux_item.coordinates is not None
                            else None
                        )
                        list_coordinates.append(
                            tmp[:, aux_atom_indices, :] if tmp is not None else None
                        )
                        tmp = (
                            aux_item.velocities[aux_structure_indices, :, :]
                            if aux_item.velocities is not None
                            else None
                        )
                        list_velocities.append(
                            tmp[:, aux_atom_indices, :] if tmp is not None else None
                        )
                        tmp = (
                            aux_item.b_factor[aux_structure_indices, :]
                            if aux_item.b_factor is not None
                            else None
                        )
                        list_b_factor.append(
                            tmp[:, aux_atom_indices] if tmp is not None else None
                        )

                    if aux_item.alternate_location is not None:
                        for ii, alt_loc_idx in enumerate(aux_structure_indices):
                            alt_loc_dict = aux_item.alternate_location[alt_loc_idx]
                            if alt_loc_dict is not None:
                                for key, value in alt_loc_dict.items():
                                    output.alternate_location[ii][
                                        key + count_n_atoms
                                    ] = value

        if aux_n_atoms > 0:
            occupancy = aux_item.occupancy
            if occupancy is not None:
                occupancy = np.asarray(occupancy)
                if not is_all(aux_structure_indices):
                    occupancy = occupancy[aux_structure_indices, :]
                if not is_all(aux_atom_indices):
                    occupancy = occupancy[:, aux_atom_indices]
            list_occupancy.append(occupancy)

        count_n_atoms += aux_n_atoms

    if not list_coordinates or any(ii is None for ii in list_coordinates):
        output.coordinates = None
    else:
        output.coordinates = puw.utils.numpy.hstack(list_coordinates)

    if not list_velocities or any(ii is None for ii in list_velocities):
        output.velocities = None
    else:
        output.velocities = puw.utils.numpy.hstack(list_velocities)

    if not list_b_factor or any(ii is None for ii in list_b_factor):
        output.b_factor = None
    else:
        output.b_factor = puw.utils.numpy.hstack(list_b_factor)

    if list_occupancy and all(values is not None for values in list_occupancy):
        output.occupancy = np.concatenate(list_occupancy, axis=1)

    return output
