"""Traverse ordered coordinate blocks using the owning form's accessors."""

from molsysmt import pyunitwizard as puw
from molsysmt._private.attribute_derivation import (
    DERIVED_ATTRIBUTE_DEPENDENCIES,
    can_derive_attribute,
    derive_box_attribute,
)
from molsysmt._private.indices import indices_iterator
from molsysmt._private.query_readers import reader_scope, trajectory_readers
from molsysmt._private.smonitor import ArgumentError, NotWithThisFormError
from molsysmt._private.variables import is_all


class CoordinateIterator:
    def __init__(
        self,
        molecular_system,
        atom_indices="all",
        start=0,
        interval=1,
        stop=None,
        chunk=1,
        structure_indices=None,
        skip_digestion=False,
        *,
        step=1,
        output_type="values",
        **kwargs,
    ):
        """Initialize a coordinate cursor for a single registered provider."""
        self._prepare(
            self._form,
            molecular_system,
            atom_indices,
            start,
            stop,
            interval,
            step,
            chunk,
            structure_indices,
            output_type,
            kwargs,
        )

    def _prepare(
        self,
        form,
        item,
        atoms,
        start,
        stop,
        interval,
        step,
        chunk,
        rows,
        output_type,
        requested,
    ):
        from molsysmt.form import _dict_modules

        if step < 1 or (interval != 1 and step != 1 and interval != step):
            raise ArgumentError(
                "step",
                value=step,
                caller="StructuresIterator",
                message="Use a positive stride consistent with interval.",
            )
        if chunk < 1:
            raise ArgumentError(
                "chunk",
                value=chunk,
                caller="StructuresIterator",
                message="Use a positive number of structures per block.",
            )
        self._source = item
        self._atoms = atoms
        self._output_type = output_type
        self._readers = trajectory_readers()
        module = _dict_modules[form]
        self._getters = {}
        self._fields = {}
        for name, enabled in (requested or {"coordinates": True}).items():
            if not enabled:
                continue
            atom_field = name in {"coordinates", "b_factor", "velocities"}
            getter = getattr(
                module, f"get_{name}_from_{'atom' if atom_field else 'system'}", None
            )
            source = name
            if getter is None and can_derive_attribute(module, name, "system"):
                if name == "structure_index":
                    self._fields[name] = None
                    continue
                if name in DERIVED_ATTRIBUTE_DEPENDENCIES:
                    source = DERIVED_ATTRIBUTE_DEPENDENCIES[name]
                    getter = getattr(module, f"get_{source}_from_system")
            if getter is None or not module.has_attribute(
                item, name, skip_digestion=True
            ):
                raise NotWithThisFormError(
                    form=form, requested_attribute=name, caller="StructuresIterator"
                )
            self._fields[name] = source
            self._getters[source] = (getter, {"indices": atoms} if atom_field else {})
        if rows is None or is_all(rows):
            count = module.get_n_structures_from_system(item, skip_digestion=True)
            stop = count if stop is None else min(stop, count)
        self._blocks = indices_iterator(
            indices=rows,
            start=start,
            stop=stop,
            step=interval if step == 1 else step,
            chunk=chunk,
        )

    def __iter__(self):
        return self

    def _read_block(self, rows):
        return {
            name: getter(
                self._source, structure_indices=rows, skip_digestion=True, **options
            )
            for name, (getter, options) in self._getters.items()
        }

    def __next__(self):
        rows = next(self._blocks)
        with reader_scope(self._readers):
            data = self._read_block(rows)
        result = {}
        for name, source in self._fields.items():
            if source is None:
                result[name] = [int(i) for i in rows]
            elif name == "coordinates":
                result[name] = puw.standardize(data[source])
            elif source == name:
                result[name] = data[source]
            else:
                result[name] = derive_box_attribute(name, data[source])
        if self._output_type == "dictionary":
            return result
        values = list(result.values())
        return values[0] if len(values) == 1 else values
