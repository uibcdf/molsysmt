from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.variables import is_all


@arg_digest(form="mdtraj.HDF5TrajectoryFile")
@dep_digest("mdtraj")
def extract(
    item,
    atom_indices="all",
    structure_indices="all",
    output_filename=None,
    copy_if_all=True,
    progress_bar=False,
    skip_digestion=False,
):
    """
    Extracting a subset of elements or structures from form mdtraj.HDF5TrajectoryFile.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include. File output retains each selected
        atom once in stored topology order.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include in output order, with repeats.
    output_filename : str or pathlib.Path, default=None
        Output file path for serialization.
    copy_if_all : object, default=True
        Accepted for compatibility. A whole selection reuses the source
        reader when no destination is provided.
    progress_bar : object, default=False
        Argument progress_bar.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    mdtraj.HDF5TrajectoryFile or mdtraj.Trajectory
        A reader for a whole selection or newly written file. A subset
        without a destination returns an in-memory trajectory.

    Raises
    ------
    ArgumentError
        If a file write would contain no atoms or no structures, or a
        selected index is outside the source.
    FileExistsError
        If the destination already exists.


    .. versionadded:: 1.0.0
    """

    import numpy as np
    from mdtraj.formats import HDF5TrajectoryFile
    from tqdm import tqdm

    from molsysmt._private.files_and_directories import atomic_new_file
    from molsysmt._private.smonitor import ArgumentError

    caller = "molsysmt.form.mdtraj_HDF5TrajectoryFile.extract"
    all_atoms = is_all(atom_indices)
    all_structures = is_all(structure_indices)
    opened_here = isinstance(item, str)
    if opened_here:
        item = HDF5TrajectoryFile(item, mode="r")

    if output_filename is None and all_atoms and all_structures:
        return item

    try:
        if output_filename is None:
            from .to_mdtraj_Trajectory import to_mdtraj_Trajectory

            return to_mdtraj_Trajectory(
                item,
                atom_indices=atom_indices,
                structure_indices=structure_indices,
                skip_digestion=True,
            )

        n_structures = len(item)
        n_atoms = item.root.coordinates.shape[1]
        topology = item.topology
        if topology is not None and topology.n_atoms != n_atoms:
            raise ArgumentError(
                "item",
                caller=caller,
                message="The embedded topology and coordinates have different atom counts.",
            )
        read_atoms = None
        if not all_atoms:
            requested = np.asarray(atom_indices)
            if (
                requested.ndim != 1
                or not requested.size
                or requested.dtype.kind not in "iu"
                or np.any((requested < 0) | (requested >= n_atoms))
            ):
                raise ArgumentError("atom_indices", value=atom_indices, caller=caller)
            read_atoms = np.unique(requested)
            if topology is not None:
                topology = topology.subset(read_atoms)

        if all_structures:
            selected_structures = range(n_structures)
        else:
            requested = np.asarray(structure_indices)
            if (
                requested.ndim != 1
                or not requested.size
                or requested.dtype.kind not in "iu"
                or np.any((requested < -n_structures) | (requested >= n_structures))
            ):
                raise ArgumentError(
                    "structure_indices", value=structure_indices, caller=caller
                )
            selected_structures = np.where(
                requested < 0, requested + n_structures, requested
            )
        if not n_structures or not n_atoms:
            raise ArgumentError(
                "output_filename",
                value=output_filename,
                caller=caller,
                message="HDF5 output requires at least one atom and one structure.",
            )

        position = item.tell()
        try:
            with atomic_new_file(output_filename, suffix=".h5") as staging:
                with HDF5TrajectoryFile(
                    str(staging), "w", compression="zlib"
                ) as writer:
                    iterator = (
                        tqdm(selected_structures)
                        if progress_bar
                        else selected_structures
                    )
                    for index in iterator:
                        item.seek(int(index))
                        record = item.read(1, atom_indices=read_atoms)
                        writer.write(**record._asdict())
                    writer.topology = topology
        finally:
            item.seek(position)

        return HDF5TrajectoryFile(str(output_filename), mode="r")
    finally:
        if opened_here:
            item.close()
