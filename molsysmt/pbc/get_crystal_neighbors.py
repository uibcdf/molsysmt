"""Enumerating bounded, mapped contacts of a crystallographic asymmetric unit."""

from itertools import product

import numpy as np
from smonitor import signal

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError
from molsysmt._private.variables import is_all

from .get_crystal_symmetry import get_crystal_symmetry


@signal(tags=["api", "pbc"])
@arg_digest()
def get_crystal_neighbors(
    molecular_system,
    cutoff_distance,
    selection="all",
    selection_2=None,
    structure_indices="all",
    *,
    lattice_shell=1,
    include_identity=False,
    syntax="MolSysMT",
):
    """Finding mapped neighboring atoms within a finite crystal lattice shell.

    Parameters
    ----------
    molecular_system : file:pdb or molsysmt.PDBFileHandler
        Asymmetric-unit source supplying coordinates, cell and explicit crystal
        operations. See :func:`molsysmt.pbc.get_crystal_symmetry`.
    cutoff_distance : quantity
        Positive finite distance with length units. Contacts include the cutoff.
    selection : str, list, tuple or numpy.ndarray, default='all'
        Source atoms to transform into the neighboring copies.
    selection_2 : str, list, tuple, numpy.ndarray or None, default=None
        Target atoms in the reference asymmetric unit. None reuses selection.
    structure_indices : int, list, tuple, numpy.ndarray or 'all', default='all'
        Positions of the structures to evaluate, in requested order.
    lattice_shell : int, default=1
        Nonnegative lattice extent. Every integer triple in
        ``[-lattice_shell, lattice_shell]`` is evaluated with each operation.
    include_identity : bool, default=False
        Include the Cartesian identity operation with all lattice shifts zero.
    syntax : str, default='MolSysMT'
        Selection syntax.

    Returns
    -------
    list of dict
        One record for each contacting copy, in structure, operation and
        lexicographic lattice-shift order. A record contains ``structure_index``,
        ``operation_id``, ``lattice_shift``, ``atom_indices`` on the original
        source axis, and the corresponding transformed ``coordinates`` in nm.
        Each atom appears once per copy if it contacts any selected target atom.
        A repeated source index across copies denotes distinct occurrences.

    Raises
    ------
    ArgumentError
        If the cutoff or a selection parameter is invalid.
    StructuralInconsistencyError
        If the source has missing cell/operation metadata or nonfinite coordinates.

    Notes
    -----
    The cutoff uses Cartesian distances on the explicitly displaced copies.
    No minimum-image wrapping is applied. Results cover the requested lattice
    shell, and the caller chooses a shell suitable for the input orientation,
    molecular span and desired cutoff. The method retains no biological assembly
    operators and does not create covalent bonds between neighboring copies.

    Examples
    --------
    >>> import molsysmt as msm
    >>> pdb = msm.systems['T4 lysozyme L99A']['181l.pdb']
    >>> neighbors = msm.pbc.get_crystal_neighbors(pdb, '12 angstrom', selection='atom_name == "CA"')
    >>> sum(len(copy['atom_indices']) for copy in neighbors)
    138

    .. versionadded:: 1.0.0
    """
    from molsysmt._private.rust_backend import neighbor_list_csr_multi
    from molsysmt.basic import get, select

    caller = "molsysmt.pbc.get_crystal_neighbors"
    cutoff = np.asarray(puw.get_value(cutoff_distance, to_unit="nm"))
    if cutoff.ndim != 0 or not np.isfinite(cutoff) or cutoff <= 0:
        raise ArgumentError("cutoff_distance", value=cutoff_distance, caller=caller)
    cutoff = float(cutoff)

    crystal = get_crystal_symmetry(molecular_system)
    if crystal["box"] is None:
        raise StructuralInconsistencyError(
            reason="Enumerating crystal neighbors requires PDB SCALE or CRYST1 cell vectors.",
            caller=caller,
        )
    box = puw.get_value(crystal["box"], to_unit="nm")
    n_structures = get(molecular_system, n_structures=True)
    structures = range(n_structures) if is_all(structure_indices) else structure_indices
    if any(index < 0 or index >= n_structures for index in structures):
        raise ArgumentError("structure_indices", value=structure_indices, caller=caller)

    result = []
    lattice = range(-lattice_shell, lattice_shell + 1)
    for structure_index in structures:
        requested = [int(structure_index)]
        # Coordinates and selection axes must come from the same structure.
        all_coordinates = get(
            molecular_system, structure_indices=requested, coordinates=True
        )
        coordinates = puw.get_value(all_coordinates, to_unit="nm")[0]
        selected = select(
            molecular_system,
            selection=selection,
            structure_indices=requested,
            syntax=syntax,
        )
        atom_indices = np.array(list(dict.fromkeys(selected)), dtype=np.int64)
        reference_indices = (
            atom_indices
            if selection_2 is None
            else select(
                molecular_system,
                selection=selection_2,
                structure_indices=requested,
                syntax=syntax,
            )
        )
        if len(atom_indices) == 0 or len(reference_indices) == 0:
            continue
        source = coordinates[atom_indices]
        target = coordinates[reference_indices]
        if not np.isfinite(source).all() or not np.isfinite(target).all():
            raise StructuralInconsistencyError(
                reason=f"Structure {structure_index} has nonfinite selected coordinates.",
                caller=caller,
            )
        target_lower = target.min(axis=0) - cutoff
        target_upper = target.max(axis=0) + cutoff
        for operation in crystal["operations"]:
            rotation = operation["rotation"]
            translation = puw.get_value(operation["translation"], to_unit="nm")
            base = source @ rotation.T + translation
            base_lower, base_upper = base.min(axis=0), base.max(axis=0)
            identity = np.array_equal(rotation, np.eye(3)) and not np.any(translation)
            for shift in product(lattice, repeat=3):
                if identity and not include_identity and shift == (0, 0, 0):
                    continue
                displacement = shift @ box
                if np.any(base_lower + displacement > target_upper) or np.any(
                    base_upper + displacement < target_lower
                ):
                    continue
                transformed = base + displacement
                offsets, _, _ = neighbor_list_csr_multi(
                    transformed[None],
                    target[None],
                    cutoff=cutoff,
                    exclude_self=False,
                    caller=caller,
                )
                hits = np.diff(offsets) > 0
                if hits.any():
                    result.append(
                        {
                            "structure_index": int(structure_index),
                            "operation_id": operation["operation_id"],
                            "lattice_shift": shift,
                            "atom_indices": atom_indices[hits],
                            "coordinates": puw.quantity(transformed[hits], "nm"),
                        }
                    )
    return result
