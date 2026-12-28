"""Traverse the Simulation topology or one snapshot of its current Context."""

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import ArgumentError, NotWithThisFormError
from molsysmt.form._inventory_iterator import _INVENTORY_DIGEST
from molsysmt.form.openmm_Context.iterators import _SnapshotRows
from molsysmt.form.openmm_Topology.iterators import TopologyIterator as _TopologyRows


class StructuresIterator(_SnapshotRows):
    """Iterating selected structures from one Simulation snapshot without stepping."""

    @arg_digest(form="openmm.Simulation")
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
        if interval != 1 and step != 1 and interval != step:
            raise ArgumentError(
                "step",
                caller="StructuresIterator",
                message="Use a stride consistent with interval.",
            )
        self._capture(
            molecular_system,
            atom_indices,
            structure_indices,
            start,
            stop,
            interval if step == 1 else step,
            chunk,
            output_type,
            kwargs,
        )


class TopologyIterator(_TopologyRows):
    """Iterating labels and membership on the Simulation's declared topology."""

    @arg_digest(form="openmm.Simulation", **_INVENTORY_DIGEST)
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
        from molsysmt.form.openmm_Topology import attributes

        for name, requested in kwargs.items():
            if requested and not attributes.get(name, False):
                raise NotWithThisFormError(
                    form="openmm.Simulation",
                    requested_attribute=name,
                    message="Request topology rows and live structure blocks in separate iterators.",
                )
        super().__init__(
            molecular_system.topology,
            element=element,
            indices=indices,
            start=start,
            stop=stop,
            step=step,
            chunk=chunk,
            output_type=output_type,
            skip_digestion=True,
            **kwargs,
        )
