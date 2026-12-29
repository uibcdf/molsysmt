"""Iterating in AtomGroup order on the parent Universe reader."""

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.variables import is_all

from ..MDAnalysis_Topology.iterators import TopologyIterator as TopologyIterator
from ..MDAnalysis_Universe.iterators import (
    StructuresIterator as UniverseStructuresIterator,
)


class StructuresIterator(UniverseStructuresIterator):
    """Read the selected AtomGroup occurrences in each requested structure."""

    @arg_digest(form="MDAnalysis.AtomGroup")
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
        parent = molecular_system.indices
        super().__init__(
            molecular_system.universe,
            atom_indices=parent if is_all(atom_indices) else parent[atom_indices],
            start=start,
            step=step,
            stop=stop,
            chunk=chunk,
            structure_indices=structure_indices,
            output_type=output_type,
            skip_digestion=True,
            **kwargs,
        )
