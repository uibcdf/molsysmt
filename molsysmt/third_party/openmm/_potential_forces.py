"""Read OpenMM potential forces from a live State or ordered coordinate blocks."""

from hashlib import sha256

import numpy as np

from molsysmt._private.execution.reducer import Reducer
from molsysmt._private.smonitor import StructuralInconsistencyError
from molsysmt._recorda import captures_outputs, record_execution

from ._system_identity import context_facts, state_facts

CALLER = "molsysmt.molecular_mechanics.get_forces"


def live_forces(context, atoms, magnitude, form):
    capture = captures_outputs()
    state = context.getState(
        getForces=True, getPositions=capture, getParameters=capture
    )
    if capture:
        record_execution(
            "force_model",
            **state_facts(context, state),
            context_source=form,
            virtual_site_policy="as_supplied",
            n_states_evaluated=1,
            parameter_synchronization="unverified",
        )
    return _read(state, atoms, magnitude)


def _read(state, atoms, magnitude):
    from openmm import unit

    values = state.getForces(asNumpy=True).value_in_unit(
        unit.kilojoule_per_mole / unit.nanometer
    )
    values = np.asarray(values, dtype=np.float64)[atoms]
    if not np.all(np.isfinite(values)):
        raise StructuralInconsistencyError(
            reason="The engine returned nonfinite potential forces.", caller=CALLER
        )
    return np.linalg.norm(values, axis=-1) if magnitude else values


class _ForceReducer(Reducer):
    def __init__(
        self,
        context,
        atoms,
        n_atoms,
        magnitude,
        *,
        model_box=False,
        particle_request=None,
    ):
        self.context = context
        self.mapping = None
        self.context_source = "converted"
        if particle_request is not None:
            block, facts = particle_request
            self.mapping = block["atom_to_particle"]
            self.context_source = facts["source"]
        self.atoms = atoms if self.mapping is None else self.mapping[atoms]
        self.n_atoms = n_atoms
        self.magnitude = magnitude
        self.model_box = model_box
        self.periodic = context.getSystem().usesPeriodicBoundaryConditions()

    def initialize(self, metadata):
        shape = (metadata["n_structures"], len(self.atoms))
        self.output = np.empty(
            shape if self.magnitude else (*shape, 3), dtype=np.float64
        )
        self.offset = 0
        self.capture = captures_outputs()
        self.evaluated = None
        if self.capture:
            self.positions = sha256()
            system = self.context.getSystem()
            if self.mapping is not None or any(
                system.isVirtualSite(i) for i in range(self.n_atoms)
            ):
                self.evaluated = sha256()
            self.boxes = sha256()

    def consume(self, chunk):
        from openmm import unit

        from molsysmt._private.pbc_validation import validate_box_array

        from ._particle_evaluation import set_positions

        coordinates = chunk["coordinates"]
        if (
            coordinates is None
            or coordinates.ndim != 3
            or coordinates.shape[1:] != (self.n_atoms, 3)
            or not np.all(np.isfinite(coordinates))
        ):
            raise StructuralInconsistencyError(
                reason="Force coordinates must be finite and span the complete atom axis.",
                caller=CALLER,
            )
        boxes = chunk["box"]
        if self.periodic and not (boxes is None and self.model_box):
            boxes = validate_box_array(boxes, len(coordinates), caller=CALLER)
        for index, xyz in enumerate(coordinates):
            if self.periodic and boxes is not None:
                self.context.setPeriodicBoxVectors(*(boxes[index] * unit.nanometer))
            set_positions(self.context, xyz, self.mapping)
            self.context.computeVirtualSites()
            state = self.context.getState(
                getForces=True, getPositions=self.evaluated is not None
            )
            self.output[self.offset] = _read(state, self.atoms, self.magnitude)
            if self.capture:
                self.positions.update(np.ascontiguousarray(xyz, dtype="<f8"))
                if self.evaluated is not None:
                    actual = state.getPositions(asNumpy=True).value_in_unit(
                        unit.nanometer
                    )
                    self.evaluated.update(np.ascontiguousarray(actual, dtype="<f8"))
                if self.periodic:
                    box = state.getPeriodicBoxVectors(asNumpy=True).value_in_unit(
                        unit.nanometer
                    )
                    self.boxes.update(np.ascontiguousarray(box, dtype="<f8"))
            self.offset += 1

    def finalize(self):
        if self.offset != len(self.output):
            raise StructuralInconsistencyError(
                reason="Not every requested force structure was evaluated.",
                caller=CALLER,
            )
        if self.capture:
            record_execution(
                "force_model",
                **context_facts(self.context, self.context.getParameters()),
                context_source=self.context_source,
                virtual_site_policy="recompute",
                evaluated_coordinates_nm_sha256=self.evaluated.hexdigest()
                if self.evaluated is not None
                else None,
                n_states_evaluated=self.offset,
                coordinates_nm_sha256=self.positions.hexdigest(),
                boxes_nm_sha256=self.boxes.hexdigest() if self.periodic else None,
            )
        return self.output


def credit():
    import openmm

    from molsysmt._private.scientific_attribution import credit_executed_software

    credit_executed_software(
        "openmm",
        openmm.__version__,
        CALLER,
        observable="potential_forces",
        environment="complete_model",
    )
