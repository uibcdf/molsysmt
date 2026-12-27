from molsysmt._private.smonitor import ArgumentError

from .variables import is_all


def indices_iterator(indices=None, start=0, stop=None, step=1, chunk=1):
    """Return a cursor and allocate each index block only when requested."""
    implicit = indices is None or is_all(indices)

    if implicit:
        if stop is None:
            raise ArgumentError(
                argument="stop",
                caller="molsysmt._private.indices.indices_iterator",
                message="stop must be provided when indices is None or all.",
            )
        output = range(start, stop, step)
    else:
        if stop is None:
            stop = len(indices)
        if stop >= len(indices):
            stop = len(indices)
        output = indices[slice(start, stop, step)]

    if chunk < 1:
        return iter(output)

    def blocks():
        for offset in range(0, len(output), chunk):
            positions = output[offset : offset + chunk]
            yield list(positions) if implicit else positions

    return blocks()
