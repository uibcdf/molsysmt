"""Traverse ordered coordinate blocks using the owning form's accessors."""

from molsysmt._private.indices import indices_iterator
from molsysmt._private.query_readers import reader_scope, trajectory_readers
from molsysmt._private.smonitor import ArgumentError, NotWithThisFormError
from molsysmt._private.variables import is_all


class CoordinateIterator:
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
        self._source = item
        self._output_type = output_type
        self._readers = trajectory_readers()
        module = _dict_modules[form]
        self._getters = {}
        for name, enabled in (requested or {"coordinates": True}).items():
            if not enabled:
                continue
            atom_field = name == "coordinates"
            getter = getattr(
                module, f"get_{name}_from_{'atom' if atom_field else 'system'}", None
            )
            if getter is None or not module.has_attribute(
                item, name, skip_digestion=True
            ):
                raise NotWithThisFormError(
                    form=form, requested_attribute=name, caller="StructuresIterator"
                )
            self._getters[name] = (getter, {"indices": atoms} if atom_field else {})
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

    def __next__(self):
        rows = next(self._blocks)
        with reader_scope(self._readers):
            result = {
                name: getter(
                    self._source, structure_indices=rows, skip_digestion=True, **options
                )
                for name, (getter, options) in self._getters.items()
            }
        if self._output_type == "dictionary":
            return result
        values = list(result.values())
        return values[0] if len(values) == 1 else values
