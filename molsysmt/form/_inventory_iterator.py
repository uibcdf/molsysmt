"""Share resident inventory traversal across native and provider queries."""

from molsysmt._private.indices import indices_iterator
from molsysmt._private.smonitor import NotWithThisFormError

_INVENTORY_DIGEST = {
    "digestion_source": "molsysmt._private.argdigest.native_inventory_iterator",
    "digestion_style": "registry",
    "function_source": "molsysmt._private.argdigest.native_inventory_iterator",
    "normalization_source": "molsysmt._private.argdigest.native_inventory_iterator",
}


class _InventoryRows:
    """Slice one resident query without changing the source or reusing result dicts."""

    _elements = frozenset({"atom", "group", "molecule", "chain", "entity"})

    def _prepare_inventory(
        self,
        form,
        item,
        element,
        indices,
        start,
        stop,
        step,
        chunk,
        output_type,
        kwargs,
    ):
        """Read selected rows once and reject mixing independent axes."""
        from functools import partial

        from molsysmt.attribute import is_structural_attribute, is_topological_attribute
        from molsysmt.basic import get

        for key, enabled in kwargs.items():
            if (
                enabled
                and is_structural_attribute(key)
                and not is_topological_attribute(key)
            ):
                raise NotWithThisFormError(
                    form=form,
                    requested_attribute=key,
                    message="Read inventory rows and structures in separate iterators.",
                )
        self._prepare(
            form,
            partial(get, item),
            item,
            element,
            indices,
            start,
            stop,
            step,
            chunk,
            output_type,
            kwargs or {f"{element}_index": True},
        )

    def _prepare(
        self,
        form,
        query,
        molecular_system,
        element,
        indices,
        start,
        stop,
        step,
        chunk,
        output_type,
        kwargs,
    ):
        self.molecular_system = molecular_system
        self.element = element
        self.indices = indices
        self.start = start
        self.step = step
        self.stop = stop
        self.chunk = chunk

        self.index = 0
        self._output_type = output_type

        if element not in self._elements:
            raise NotWithThisFormError(
                form=form, requested_attribute=f"{element}_index"
            )

        # A union can have exactly as many entries as the selection by chance.
        # Only per-row relations can be sliced by inventory position.
        from molsysmt.attribute import attributes

        for name, enabled in kwargs.items():
            if enabled and (
                element not in attributes[name]["get_from"]
                or (
                    element == "atom"
                    and name in {"bonded_atom_pairs", "inner_bonded_atom_pairs"}
                )
                or (element == "bond" and name == "bonded_atoms")
            ):
                raise NotWithThisFormError(
                    form=form,
                    requested_attribute=name,
                    message="Inventory iteration requires one value per selected element.",
                )

        # Keep the provider query boundary and its canonical attribute keys.
        self._get_result = query(
            element=element,
            selection=indices,
            output_type="dictionary",
            **kwargs,
        )
        self.arguments = list(self._get_result)
        self._output_dictionary = dict.fromkeys(self.arguments)

        if self.arguments:
            selected_count = None
            for attribute, values in self._get_result.items():
                try:
                    count = len(values)
                except TypeError:
                    raise NotWithThisFormError(
                        form=form,
                        requested_attribute=attribute,
                        message="Inventory iteration requires one value per selected element.",
                    ) from None
                if selected_count is not None and count != selected_count:
                    raise NotWithThisFormError(form=form, requested_attribute=attribute)
                selected_count = count
        else:
            selected_count = len(query(element=element, selection=indices, index=True))

        if self.stop is None:
            self.stop = selected_count
        self._indices_iterator = indices_iterator(
            indices=range(selected_count),
            start=self.start,
            stop=self.stop,
            step=self.step,
            chunk=self.chunk,
        )

    def __iter__(self):

        return self

    def __next__(self):
        positions = next(self._indices_iterator)
        if isinstance(positions, int):
            output = {key: self._get_result[key][positions] for key in self.arguments}
        else:
            output = {
                key: [self._get_result[key][index] for index in positions]
                for key in self.arguments
            }
        self._output_dictionary = output
        if self._output_type == "dictionary":
            return output
        values = list(output.values())
        return values[0] if len(values) == 1 else values
