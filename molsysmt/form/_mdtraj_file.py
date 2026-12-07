"""Shared structure counting for MDTraj trajectory files."""

from molsysmt._private.variables import is_all


def count_structures(path, structure_indices):
    import mdtraj as md

    with md.open(path) as reader:
        if not is_all(structure_indices):
            return len(structure_indices)
        try:
            return len(reader)
        except (TypeError, OSError, RuntimeError) as error:
            length_error = error

    # Start with a fresh cursor even if the failed length query advanced it.
    with md.open(path) as reader:
        count = 0
        while True:
            try:
                fields = reader.read(n_frames=1)
            except Exception as error:
                raise error from length_error
            # HDF5 returns an empty list at EOF, XTC returns empty arrays.
            if not fields or len(fields[0]) == 0:
                return count
            count += len(fields[0])
