"""Iterate over a detached native snapshot of a structures dictionary."""

from molsysmt._private.argdigest import arg_digest
from molsysmt.form.molsysmt_Structures.iterators import StructuresIterator as _Native


class StructuresIterator(_Native):
    @arg_digest(form="molsysmt.StructuresDict")
    def __init__(
        self,
        molecular_system,
        atom_indices="all",
        start=0,
        interval=1,
        stop=None,
        chunk=1,
        structure_indices=None,
        *,
        step=1,
        output_type="values",
        skip_digestion=False,
        **kwargs,
    ):
        from .to_molsysmt_Structures import to_molsysmt_Structures

        if step < 1 or (interval != 1 and step != 1 and interval != step):
            from molsysmt._private.smonitor import ArgumentError

            raise ArgumentError(
                "step",
                value=step,
                caller="StructuresIterator",
                message="Use a positive stride consistent with interval.",
            )
        super().__init__(
            to_molsysmt_Structures(molecular_system, skip_digestion=True),
            atom_indices=atom_indices,
            start=start,
            step=interval if step == 1 else step,
            stop=stop,
            chunk=chunk,
            structure_indices=structure_indices,
            output_type=output_type,
            skip_digestion=True,
            **kwargs,
        )
