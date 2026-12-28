"""Traverse one live OpenMM snapshot without advancing the engine."""

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.indices import indices_iterator
from molsysmt._private.smonitor import ArgumentError, NotImplementedIteratorError
from molsysmt._private.variables import is_all


class _SnapshotRows:
    """Read only the requested buffers once, then project each output block."""

    def _capture(
        self, item, atoms, rows, start, stop, step, chunk, output_type, fields
    ):
        from molsysmt.basic import get
        from molsysmt.basic._index_validation import validate_structure_indices

        rows = validate_structure_indices(
            item, rows, "StructuresIterator", count_getter=lambda _: 1
        )
        if step < 1 or chunk < 1:
            raise ArgumentError(
                "step" if step < 1 else "chunk", caller="StructuresIterator"
            )
        self._blocks = indices_iterator(
            indices=[0] if rows is None or is_all(rows) else rows,
            start=start,
            stop=stop,
            step=step,
            chunk=chunk,
        )
        self._output_type = output_type
        self._snapshot = get(
            item,
            element="atom",
            selection=atoms,
            structure_indices=[0],
            output_type="dictionary",
            **(fields or {"coordinates": True}),
        )

    def __iter__(self):
        return self

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def __next__(self):
        indices = next(self._blocks)
        result = {}
        for name, value in self._snapshot.items():
            if name == "atom_index":
                result[name] = list(value)
            elif name == "structure_index":
                result[name] = list(indices)
            elif name == "box_shape" or value is None:
                result[name] = value
            else:
                result[name] = value[indices]
        if self._output_type == "dictionary":
            return result
        values = list(result.values())
        return values[0] if len(values) == 1 else values


class StructuresIterator(_SnapshotRows):
    """Iterating requested fields from the current Context at construction."""

    @arg_digest(form="openmm.Context")
    def __init__(
        self,
        molecular_system,
        atom_indices="all",
        start=0,
        step=1,
        stop=None,
        chunk=1,
        structure_indices=None,
        output_type="values",
        skip_digestion=False,
        **kwargs,
    ):
        self._capture(
            molecular_system,
            atom_indices,
            structure_indices,
            start,
            stop,
            step,
            chunk,
            output_type,
            kwargs,
        )


class TopologyIterator:
    def __init__(self, molecular_system, **kwargs):
        pass

    def __iter__(self):
        return self

    def __next__(self):
        raise NotImplementedIteratorError(form="openmm.Context")
