"""Iterating over a borrowed MDAnalysis reader and its native topology."""

from molsysmt._private.argdigest import arg_digest
from molsysmt.form.molsysmt_Structures.iterators import (
    StructuresIterator as NativeStructuresIterator,
)
from molsysmt.form.molsysmt_Topology.iterators import (
    TopologyIterator as NativeTopologyIterator,
)


class StructuresIterator(NativeStructuresIterator):
    """Reading requested fields one chunk at a time and restoring the active frame."""

    @arg_digest(form="MDAnalysis.Universe")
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
        from molsysmt._private.smonitor import ArgumentError
        from molsysmt._private.variables import is_all
        from molsysmt.basic._index_validation import validate_structure_indices

        if chunk < 1 or isinstance(chunk, bool):
            raise ArgumentError("chunk", value=chunk, caller=type(self).__init__)
        if step == 0 or isinstance(step, bool):
            raise ArgumentError("step", value=step, caller=type(self).__init__)
        self.molecular_system = molecular_system
        self.atom_indices = atom_indices
        self.chunk = chunk
        self.arguments = [key for key, enabled in kwargs.items() if enabled]
        self._output_type = output_type
        self._fields = set(self.arguments) & {
            "coordinates",
            "velocities",
            "time",
            "box",
        }
        unsupported = (
            set(self.arguments)
            - self._fields
            - {"structure_id", "structure_index", "n_structures"}
        )
        if unsupported:
            raise ArgumentError(
                "attributes",
                value=sorted(unsupported),
                caller=type(self).__init__,
                message=f"Unsupported Universe iterator fields: {sorted(unsupported)}.",
            )

        trajectory = getattr(molecular_system, "trajectory", None)
        count = 0 if trajectory is None else len(trajectory)
        if structure_indices is None or is_all(structure_indices):
            self.structure_indices = range(count)
        else:
            self.structure_indices = validate_structure_indices(
                molecular_system,
                structure_indices,
                type(self).__init__,
                count_getter=lambda _: count,
            )
        # Slice positions in the selected sequence. Repeated reader visits are
        # significant for readers with transformations and must not be coalesced.
        self._positions = range(len(self.structure_indices))[start:stop:step]
        self._offsets = iter(range(0, len(self._positions), chunk))

    def __next__(self):
        import numpy as np

        from .get_structural_attributes import _read_fields

        offset = next(self._offsets)
        indices = self._positions[offset : offset + self.chunk]
        frames = [self.structure_indices[i] for i in indices]
        values = (
            _read_fields(self.molecular_system, self.atom_indices, frames, self._fields)
            if self._fields
            else {}
        )
        values["structure_index"] = list(indices)
        values["structure_id"] = np.asarray(frames, dtype=np.int64)
        values["n_structures"] = len(frames)
        if self._output_type == "dictionary":
            return {name: values[name] for name in self.arguments}
        result = [values[name] for name in self.arguments]
        return result[0] if len(result) == 1 else result


class TopologyIterator(NativeTopologyIterator):
    """Iterating over Universe topology through the canonical native seam."""

    @arg_digest(form="MDAnalysis.Universe")
    def __init__(
        self,
        molecular_system,
        element="atom",
        indices="all",
        start=0,
        step=1,
        stop=None,
        chunk=1,
        output_type="values",
        skip_digestion=False,
        **kwargs,
    ):
        from .to_molsysmt_Topology import to_molsysmt_Topology

        topology = to_molsysmt_Topology(
            molecular_system,
            skip_digestion=True,
        )
        super().__init__(
            topology,
            element=element,
            indices=indices,
            start=start,
            step=step,
            stop=stop,
            chunk=chunk,
            output_type=output_type,
            skip_digestion=True,
            **kwargs,
        )
