"""Read full-model engine forces through bounded coordinate blocks."""

from hashlib import sha256

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest.argument._correspondence_axes import flat_axis
from molsysmt._private.mechanical_identity import float64_sha256
from molsysmt._private.smonitor import (
    ArgumentConflictError,
    ArgumentError,
    MemoryBudgetExceededError,
    NotImplementedMethodError,
    NotWithThisFormError,
    StructuralInconsistencyError,
    UnsupportedHeavyOperationError,
)
from molsysmt._private.variables import is_all
from molsysmt._recorda import captures_outputs, record_execution, record_selection

CALLER = "molsysmt.molecular_mechanics.get_forces"
FORCE_UNIT = "kJ/(mol*nm)"


def _indices(value, size, argument, *, default_first=False):
    if value is None and default_first:
        value = np.array([0], dtype=np.int64)
    if is_all(value):
        return np.arange(size, dtype=np.int64)
    if not (
        isinstance(value, np.ndarray) and value.ndim == 1 and value.dtype == np.int64
    ):
        value = flat_axis(value, argument, CALLER)
    if value is None or np.any(value < 0) or np.any(value >= size):
        raise ArgumentError(argument, value=value, caller=CALLER)
    return value


def _atoms(source, selection, n_atoms, syntax, *, chemical_state="reference"):
    from molsysmt.basic import select

    if isinstance(selection, str):
        values = select(
            source,
            selection=selection,
            syntax=syntax,
            chemical_state=chemical_state,
            skip_digestion=True,
        )
        return _indices(values, n_atoms, "selection")
    if isinstance(selection, np.ndarray) and selection.dtype.kind == "b":
        if selection.ndim != 1 or len(selection) != n_atoms:
            raise ArgumentError("selection", value=selection, caller=CALLER)
        return np.flatnonzero(selection)
    return _indices(selection, n_atoms, "selection")


def _budget(shape, n_atoms, n_selected):
    from molsysmt import configure

    output_bytes = int(np.prod(shape)) * 16
    per_structure = 256 * n_atoms + 64 * n_selected + 4096
    available = int(configure.max_ram_usage) - output_bytes
    if available < per_structure:
        raise MemoryBudgetExceededError(
            reason="Resident forces and one coordinate/engine-transfer block exceed the numerical budget.",
            predicted_bytes=output_bytes + per_structure,
            available_bytes=int(configure.max_ram_usage),
            caller=CALLER,
        )
    return available, per_structure


def _check_reference_state(source, frames):
    from molsysmt.basic import get, has_attribute

    if not has_attribute(source, "n_chemical_states"):
        return
    reference = get(source, reference_chemical_state_index=True)
    states = get(source, structure_indices=frames, structure_chemical_state_index=True)
    if any(
        not isinstance(state, (int, np.integer)) or state != reference
        for state in states
    ):
        raise ArgumentConflictError(
            "structure_indices",
            "chemical_states",
            reason="Force construction requires structures associated with the reference chemical state; select or declare a compatible model explicitly.",
            caller=CALLER,
        )


def _quantity(values, legacy, atoms, frames, magnitude):
    if legacy:
        values = values[0]
    if captures_outputs():
        record_selection("force_axes", atom_indices=atoms, structure_indices=frames)
        record_execution(
            "potential_forces",
            status="evaluated" if values.size else "empty_selection",
            magnitude=magnitude,
            shape=list(values.shape),
            atom_indices_sha256=sha256(
                np.ascontiguousarray(atoms, dtype="<i8")
            ).hexdigest(),
            structure_indices_sha256=sha256(
                np.ascontiguousarray(frames, dtype="<i8")
            ).hexdigest(),
            forces_kj_mol_nm_sha256=float64_sha256(values),
        )
    return puw.standardize(puw.quantity(values, FORCE_UNIT))


def _project_modular(source, selection, structure_indices, syntax, *, parameterized):
    """Read declared chemistry and one model structure, without saved analyses."""
    from molsysmt._private.h5msm import modular_h5msm_dimensions
    from molsysmt.basic import has_attribute

    parts = list(source) if isinstance(source, (list, tuple)) else [source]
    candidates = [
        (index, part, dimensions)
        for index, part in enumerate(parts)
        if (dimensions := modular_h5msm_dimensions(part)) is not None
    ]
    if not candidates:
        return None
    if len(candidates) != 1 or any(
        has_attribute(part, "coordinates")
        for index, part in enumerate(parts)
        if index != candidates[0][0]
    ):
        raise NotImplementedMethodError(
            method="get_forces",
            arguments="competing modular coordinate sources",
            caller=CALLER,
            message="Compose competing structural sources into an explicitly aligned native MolSys before force evaluation.",
        )
    index, filename, (n_atoms, n_structures) = candidates[0]
    frames = _indices(
        structure_indices, n_structures, "structure_indices", default_first=True
    )
    if len(frames):
        _budget((0,), n_atoms, 0)
    if parameterized:
        from molsysmt._private.h5msm_storage.modular import read_modular_file
        from molsysmt.form._h5msm05_modular import (
            _identity_link,
            _link_key,
        )
        from molsysmt.native import MolSys

        payload = read_modular_file(filename, layers={"topology", "associations"})
        topology = payload["topology"]
        import h5py

        from molsysmt._private.h5msm_storage.versions import (
            MECHANICS_VERSIONS,
            root_version,
        )

        with h5py.File(filename, "r") as file:
            version = root_version(file)
        if version in MECHANICS_VERSIONS:
            from molsysmt._private.h5msm_storage.modular import (
                _require_shared_axes,
                read_axis_sizes,
            )

            _require_shared_axes(
                payload["associations"] or [], read_axis_sizes(filename), axes=("atom",)
            )
        elif topology is not None:
            link = _identity_link("atom", "structures", "topology")
            observed = next(
                (
                    entry
                    for entry in payload["associations"] or []
                    if _link_key(entry) == _link_key(link)
                ),
                None,
            )
            if observed is None or not isinstance(observed["indices"], str):
                raise StructuralInconsistencyError(
                    reason="Force atom queries require a declared identity link between the structural and topology atom axes.",
                    caller=CALLER,
                )
        reference = None
    else:
        from molsysmt.form._h5msm05_modular import _read_calculation_chemistry

        model, state = _read_calculation_chemistry(
            filename,
            chemical_state="structure" if len(frames) else "reference",
            structure_indices=frames,
            include_mechanics=True,
        )
        reference = model.chemical_states.reference_chemical_state_index
        if len(frames) and state != reference:
            raise ArgumentConflictError(
                "structure_indices",
                "chemical_states",
                reason="Selected structures must use the declared reference chemical state for force construction.",
                caller=CALLER,
            )
    import h5py

    from molsysmt.form._h5msm05_structures import read_independent_structures

    with h5py.File(filename, "r") as file:
        selected_structures = read_independent_structures(
            file,
            structure_indices=[int(frames[0])]
            if len(frames)
            else ([0] if n_structures else []),
        )
        if parameterized:
            model = MolSys._from_partial_domains(
                topology=topology, structures=selected_structures
            )
        else:
            model.structures = selected_structures
        # Match the ordinary selector's first stored structural context.
        # This second bounded read is needed only for a nontrivial query.
        if (
            len(frames)
            and frames[0] != 0
            and isinstance(selection, str)
            and not is_all(selection)
        ):
            model.structures = read_independent_structures(file, structure_indices=[0])
        parts[index] = model
        model_source = parts if isinstance(source, (list, tuple)) else model
        atoms = _atoms(model_source, selection, n_atoms, syntax)
        model.structures = selected_structures
    if reference is not None:
        model._set_structure_chemical_state_indices([reference] if n_structures else [])
    return model_source, filename, n_atoms, frames, atoms


def calculate(
    source,
    *,
    selection,
    structure_indices,
    magnitude,
    platform,
    syntax,
    particle_request=None,
):
    from molsysmt import configure
    from molsysmt._private.execution import ChunkedExecutor
    from molsysmt.basic import get, get_form, has_attribute, where_is_attribute
    from molsysmt.form import _dict_modules
    from molsysmt.third_party.openmm._potential_forces import (
        _ForceReducer,
        credit,
        live_forces,
    )
    from molsysmt.third_party.openmm._system_inspection import live_context

    form = get_form(source)
    forms = [form] if isinstance(form, str) else form
    legacy = structure_indices is None
    engine_forms = {"openmm.Context", "openmm.Simulation"}
    context = live_context(source, form)
    if context is not None:
        n_atoms = context.getSystem().getNumParticles()
        atoms = _atoms(source, selection, n_atoms, syntax)
        frames = _indices(structure_indices, 1, "structure_indices", default_first=True)
        shape = (len(frames), len(atoms)) + (() if magnitude else (3,))
        if not len(frames) or not len(atoms):
            return _quantity(np.empty(shape), legacy, atoms, frames, magnitude)
        _budget(shape, n_atoms, len(atoms))
        values = np.repeat(
            live_forces(context, atoms, magnitude, form)[None], len(frames), axis=0
        )
        credit()
        return _quantity(values, legacy, atoms, frames, magnitude)
    if any(item in engine_forms for item in forms):
        raise NotImplementedMethodError(
            method="get_forces",
            arguments="composite engine context",
            caller=CALLER,
            message="Supply an existing Context or Simulation directly, without a competing composite model.",
        )
    projection = _project_modular(
        source,
        selection,
        structure_indices,
        syntax,
        parameterized="openmm.System" in forms,
    )
    if projection is None:
        if not has_attribute(source, "coordinates"):
            raise NotWithThisFormError(
                form=form, requested_attribute="coordinates", caller=CALLER
            )
        n_atoms, n_structures = get(source, n_atoms=True, n_structures=True)
        atoms = _atoms(
            source,
            selection,
            n_atoms,
            syntax,
            chemical_state="reference"
            if particle_request is None
            else particle_request.selection_state(source),
        )
        frames = _indices(
            structure_indices, n_structures, "structure_indices", default_first=True
        )
        model_source = source
        coordinate_source, coordinate_form = where_is_attribute(source, "coordinates")
    else:
        model_source, coordinate_source, n_atoms, frames, atoms = projection
        coordinate_form = "file:h5msm"
    shape = (len(frames), len(atoms)) + (() if magnitude else (3,))
    if not len(frames) or not len(atoms):
        return _quantity(np.empty(shape), legacy, atoms, frames, magnitude)
    size = n_atoms if particle_request is None else len(particle_request.block["mass"])
    available, per_structure = _budget(shape, size, len(atoms))
    if particle_request is not None:
        from molsysmt.third_party.openmm._particle_evaluation import create_context

        context = create_context(source, particle_request, frames, platform, CALLER)
    else:
        from molsysmt._private.mechanical_model import (
            construct_context,
            reject_unsupported,
        )

        if "openmm.System" not in forms:
            if projection is None:
                _check_reference_state(source, frames)
            reject_unsupported(model_source, caller=CALLER)
        first = int(frames[0]) if projection is None else 0
        context = construct_context(
            model_source, platform=platform, structure_indices=[first]
        )
    if context.getSystem().getNumParticles() != size:
        raise StructuralInconsistencyError(
            reason="The constructed particle axis differs from the expected axis.",
            caller=CALLER,
        )
    reducer = _ForceReducer(
        context,
        atoms,
        n_atoms,
        magnitude,
        model_box="openmm.System" in forms,
        particle_request=particle_request,
    )
    try:
        periodic = reducer.periodic
        box_source, _ = (
            where_is_attribute(source, "box")
            if periodic and projection is None
            else (coordinate_source, coordinate_form)
        )
        attributes = (
            ["coordinates", "box"]
            if periodic and has_attribute(model_source, "box")
            else ["coordinates"]
        )
        support = getattr(_dict_modules[coordinate_form], "_heavy_support", {})
        streamed = all(support.get(name, False) for name in attributes) and (
            not periodic or box_source is coordinate_source
        )
        if streamed:
            values = ChunkedExecutor(
                coordinate_source,
                coordinate_form,
                "get_forces",
                reducer=reducer,
                atom_indices="all",
                structure_indices=frames,
                attributes=attributes,
                heavy_mode="force" if len(frames) > 1 else "off",
                max_chunk_size=max(
                    1, min(configure.chunk_size, available // per_structure)
                ),
            ).execute()
        else:
            if projection is not None:
                raise UnsupportedHeavyOperationError(
                    operation="get_forces",
                    form=str(form),
                    reason="The modular coordinate source has no declared streaming route.",
                )
            if len(frames) * per_structure > available:
                raise UnsupportedHeavyOperationError(
                    operation="get_forces",
                    form=str(form),
                    reason="This coordinate/box composition has no declared bounded streaming route.",
                )
            coordinates = get(
                source, element="atom", structure_indices=frames, coordinates=True
            )
            box = (
                get(source, structure_indices=frames, box=True)
                if periodic and has_attribute(source, "box")
                else None
            )
            reducer.initialize({"n_structures": len(frames)})
            reducer.consume(
                ChunkedExecutor._build_chunk(
                    {
                        "coordinates": coordinates,
                        "box": box,
                        "structure_indices": frames,
                    }
                )
            )
            values = reducer.finalize()
    finally:
        reducer.context = None
        del context
    credit()
    return _quantity(values, legacy, atoms, frames, magnitude)
