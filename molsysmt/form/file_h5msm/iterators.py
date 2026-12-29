from molsysmt._private.argdigest import arg_digest
from molsysmt.form._inventory_iterator import _INVENTORY_DIGEST, _InventoryRows


class StructuresIterator:
    """
    StructuresIterator for file:h5msm.

    Opens the file as an H5MSMFileHandler and delegates to its iterator.
    The file is owned by this iterator and closed in __exit__.
    """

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
        skip_digestion=True,
        **kwargs,
    ):

        from molsysmt._private.h5msm import modular_h5msm_dimensions

        self._handler = None
        if modular_h5msm_dimensions(molecular_system) is not None:
            from molsysmt.form._h5msm05_iterator import _StructuresIterator05

            self._inner = _StructuresIterator05(
                molecular_system,
                atom_indices=atom_indices,
                structure_indices=structure_indices,
                start=start,
                stop=stop,
                step=step,
                chunk=chunk,
                output_type=output_type,
                **kwargs,
            )
            return

        from molsysmt.form.molsysmt_H5MSMFileHandler.iterators import (
            StructuresIterator as _Inner,
        )

        from .to_molsysmt_H5MSMFileHandler import to_molsysmt_H5MSMFileHandler

        self._handler = to_molsysmt_H5MSMFileHandler(
            molecular_system, skip_digestion=True
        )
        self._inner = _Inner(
            self._handler,
            atom_indices=atom_indices,
            start=start,
            step=step,
            stop=stop,
            chunk=chunk,
            structure_indices=structure_indices,
            output_type=output_type,
            skip_digestion=True,
            **kwargs,
        )

    def __iter__(self):
        return self

    def __next__(self):
        return self._inner.__next__()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        if self._handler is None:
            return self._inner.__exit__(*args)
        if self._handler is not None:
            self._handler.close()
            self._handler = None


class TopologyIterator(_InventoryRows):
    """Iterating a snapshot of selected H5MSM inventory fields."""

    @arg_digest(form="file:h5msm", **_INVENTORY_DIGEST)
    def __init__(
        self,
        molecular_system,
        element="atom",
        indices="all",
        start=0,
        stop=None,
        step=1,
        chunk=1,
        output_type="values",
        skip_digestion=False,
        **kwargs,
    ):
        self._prepare_inventory(
            "file:h5msm",
            molecular_system,
            element,
            indices,
            start,
            stop,
            step,
            chunk,
            output_type,
            kwargs,
        )
