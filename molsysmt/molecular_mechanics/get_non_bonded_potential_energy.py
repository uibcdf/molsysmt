"""Measure internal or crossed nonbonded energies on one structure."""

import numpy as np
from depdigest import dep_digest

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.mechanical_identity import float64_sha256
from molsysmt._private.mechanical_model import rejected_query
from molsysmt._private.smonitor import (
    ArgumentChoiceError,
    ArgumentConflictError,
    ArgumentError,
    NotImplementedMethodError,
)
from molsysmt._private.variables import is_iterable_of_iterables
from molsysmt._recorda import captures_outputs, record_execution, recorded_call

from ._particle_partitions import axis_summary, particle_partitions


@recorded_call(__name__, "molecular_mechanics", rejection=rejected_query)
@arg_digest(parameter_set_choice=True)
@dep_digest("openmm", when={"engine": "OpenMM"})
def get_non_bonded_potential_energy(
    molecular_system,
    selection="all",
    selection_2=None,
    platform="CPU",
    engine="OpenMM",
    syntax="MolSysMT",
    skip_digestion=False,
    *,
    return_recorda=False,
    particle_parameters=None,
    parameter_set_index=None,
    non_bonded_method=None,
):
    """
    Calculating non-bonded potential energy within or between atom selections.

    With two disjoint atom sets A and B, evaluate their non-bonded
    interaction. OpenMM computes E(A union B)-E(A)-E(B) from its standard
    non-bonded force. MolSysMT sums the crossed terms of an explicit
    nonperiodic potential. A partitioned input gives one matrix entry per
    pair of sets.

    Automatic construction rejects stored controls that the selected adapter
    cannot apply. Inspect the supported physical recipe with
    :func:`molsysmt.molecular_mechanics.get_model_recipe`. A supplied parameterized
    engine model remains authoritative; its construction history is not inferred.

    Parameters
    ----------
    molecular_system : molecular system
        Molecular system in any supported MolSysMT format.
    selection : str, list, tuple, or numpy.ndarray, default='all'
        Atom selection, or a list of atom selections defining matrix rows.
        Numeric selections and MolSysMT selection strings are supported;
        other syntaxes retain their ordinary selector input restrictions.
        Repeated indices within a set are deduplicated. Repeated partitions
        and shared members within this axis are allowed.
    selection_2 : str, list, tuple, or numpy.ndarray, default=None
        Atom selection, or a list of selections defining matrix columns.
        No atom may belong to both axes. With None, calculate the internal
        non-bonded energy of one flat selection instead.
    platform : str, default='CPU'
        Execution platform name understood by the selected engine. OpenMM
        examples include 'Reference', 'CPU', 'CUDA' and 'OpenCL'; registered
        plugins are also admitted. Names are case-sensitive in this adapter.
        MolSysMT accepts 'CPU'. OpenMM selects newly constructed contexts;
        existing Context/Simulation inputs
        retain their actual platform. Unknown names and known unavailable
        platforms have separate native diagnostics. Device failures propagate.
    engine : str, default='OpenMM'
        Computation engine. 'OpenMM' handles constructed and live models.
        Experimental 'MolSysMT' evaluates a native MolSys with explicit
        particle_parameters or parameter_set_index and 'no cutoff'.
    syntax : str, default='MolSysMT'
        Selection syntax used to evaluate `selection` (e.g., 'MolSysMT', 'MDTraj').
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    return_recorda : bool, default=False
        Request the Recorda operation view for this calculation. Requires
        Recorda and respects the active session's capture policy.
    particle_parameters : dict or None, default=None
        Complete unit-bearing particle table for the native MolSys atom
        order and reference chemical state. The caller identifies the
        table. Use this or parameter_set_index with non_bonded_method.
    parameter_set_index : int or None, default=None
        Zero-based saved set on a native MolSys. Check its binding and
        use its particle table for structures of the bound chemical state.
    non_bonded_method : str or None, default=None
        Explicit calculation method for either particle source. Only
        'no cutoff' is supported. Omit all three options for ordinary
        model construction or an existing engine model.

    Returns
    -------
    quantity or tuple
        Scalar energy for flat/flat inputs or an internal energy request.
        If either input is partitioned, shape is (n_rows, n_columns), including
        a singleton axis for a flat input. Units follow the active PyUnitWizard
        policy (kJ/mol by default). Empty sets give exact typed zero entries;
        [] is one flat empty set and [[], []] defines two empty partitions.
        With return_recorda=True, return (energy, operation_record).

    Raises
    ------
    ExecutionPlatformUnavailableError
        If a recognized execution platform is not registered by the engine.
    ArgumentChoiceError
        If a requested platform name is unknown to the selected engine.
    LibraryNotFoundError
        If the engine or explicitly requested Recorda provider is unavailable.
    ArgumentConflictError
        If the axes share atoms, a partitioned input has no second selection
        or a partition selects only some parents of an unmapped virtual site.
    ArgumentError
        If indices, partition nesting or explicit model options are invalid,
        or the explicit calculation has multiple structures.
    StructuralInconsistencyError
        If the potential is incomplete or chemical-state checks fail.
        MolSysMT also raises this error for undefined site positions or
        singular or nonfinite interactions among the selected particles.
    NotImplementedMethodError
        If the engine model does not have exactly one standard non-bonded force.

    Notes
    -----
    Source selections, coordinates, engine parameters and force groups are not
    edited. A temporary engine System uses the supported public copy route.
    OpenMM decomposes NonbondedForce, including its exceptions; custom and
    implicit-solvent force contributions are not part of this result.
    Periodic energies retain their configured engine method and box; they are
    not an isolated pair potential or a binding free energy. Numerical partition
    parity is tested on nonperiodic NoCutoff models, not every periodic/custom
    model. Extract a specific structure before calling: this function does not
    loop over a structure axis. Context/Simulation inputs use current positions,
    box and global parameters. Each subset retains the offsets on its particles
    and on exceptions with both endpoints in that subset. Synchronize edits
    to the System with the Context before calling. After direct position
    edits, call context.computeVirtualSites() to refresh dependent sites.
    For newly constructed contexts this happens before the subset evaluation,
    without applying distance constraints.

    For a native MolSys with an explicit particle source, resolve atom
    selections in its chemical state. Working assignments remain unchanged
    and unused assignments trigger a warning. Each set includes mapped particles
    and any additional site whose parents all belong to that set, including
    sites built from other sites. A site with its own mapped atom follows
    that atom's membership. Live OpenMM selections address particles directly.

    The experimental MolSysMT engine uses a bounded direct sum of Coulomb
    and Lennard-Jones terms. For internal energy, count each unordered
    particle pair once. Declare the combining rule, all pair exceptions and
    virtual sites, including empty tables where appropriate. Both routes
    evaluate the supplied pose without applying distance constraints.

    Recorda identifies the unmasked System, live state, particle selections
    and energy in kJ/mol for OpenMM. The MolSysMT route records the bound
    model, evaluated particle positions, evaluator and summation strategy. Keep the
    source model, coordinates, selections
    and matrix separately for replay. The journal stores digests for large
    selections and matrices.

    See Also
    --------
    molsysmt.basic.select
        Resolving atom selections independently of the molecular-system form.
    molsysmt.molecular_mechanics.get_potential_energy
        Calculating total energy, including the other configured forces.

    Examples
    --------
    >>> import molsysmt as msm
    >>> molsys = msm.convert(msm.systems['alanine dipeptide']['alanine_dipeptide.h5msm'], structure_indices=0)
    >>> energy = msm.molecular_mechanics.get_non_bonded_potential_energy(
    ...     molsys, selection=[[0, 1], [2, 3]], selection_2=[10, 11], platform='Reference')
    >>> energy.shape
    (2, 1)

    >>> from molsysmt.native import MolSys, Structures
    >>> q = msm.pyunitwizard.quantity
    >>> molsys = MolSys(n_atoms=2)
    >>> molsys.structures = Structures(coordinates=q([[[0., 0., 0.], [1., 0., 0.]]], "nm"))
    >>> table = {
    ...     "atom_to_particle": [0, 1], "mass": q([23., 35.], "Da"),
    ...     "charge": q([1., -1.], "elementary_charge"), "sigma": q([0., 0.], "nm"),
    ...     "epsilon": q([0., 0.], "kJ/mol"), "combining_rule": "lorentz-berthelot",
    ...     "exceptions": {}, "virtual_sites": [],
    ... }
    >>> energy = msm.molecular_mechanics.get_non_bonded_potential_energy(
    ...     molsys, [0], [1], engine="MolSysMT", particle_parameters=table,
    ...     non_bonded_method="no cutoff")
    >>> round(float(msm.pyunitwizard.get_value(energy, to_unit="kJ/mol")), 3)
    -138.935

    .. admonition:: Tutorial with more examples

       See :ref:`Tutorial_Get_non_bonded_potential_energy` for partitioned
       selections, units and interpretation limits.

    .. versionadded:: 1.0.0
    """

    if engine not in ("OpenMM", "MolSysMT"):
        raise NotImplementedMethodError(method=engine, caller=__name__)

    from molsysmt._private.particle_evaluation import resolve_request

    request = resolve_request(
        molecular_system,
        particle_parameters,
        parameter_set_index,
        non_bonded_method,
        __name__,
    )
    if engine == "MolSysMT":
        if request is None:
            raise ArgumentError(
                "particle_parameters",
                caller=__name__,
                message="Choose an explicit particle table or saved set for engine='MolSysMT'.",
            )
        if platform != "CPU":
            raise ArgumentChoiceError(
                "platform", value=platform, choices=["CPU"], caller=__name__
            )
    state = (
        "reference" if request is None else request.selection_state(molecular_system)
    )
    rows, nested_rows = _select_axis(
        molecular_system, selection, syntax, state, "selection"
    )
    columns = None
    nested_columns = False
    if selection_2 is not None:
        columns, nested_columns = _select_axis(
            molecular_system, selection_2, syntax, state, "selection_2"
        )
        members = {i for row in rows for i in row}
        if any(not members.isdisjoint(column) for column in columns):
            raise ArgumentConflictError(
                "selection",
                "selection_2",
                caller=__name__,
                reason="Nonbonded interaction decomposition requires disjoint atom sets between the two axes.",
            )
    elif nested_rows:
        raise ArgumentConflictError(
            "selection",
            "selection_2",
            caller=__name__,
            reason="A partitioned selection requires an explicit second selection; internal energy accepts one flat selection.",
        )

    if engine == "MolSysMT":
        from ._native_non_bonded_energy import evaluate

        values, rows, columns = evaluate(
            molecular_system, request, rows, columns, __name__
        )
        source = request.facts["source"]
    else:
        values, rows, columns, source = _evaluate_openmm(
            molecular_system, request, rows, columns, platform
        )
    if columns is not None and not (nested_rows or nested_columns):
        values = values[0, 0]
    if captures_outputs():
        _record_energy(source, rows, columns, values, engine)
    return puw.standardize(puw.quantity(values, "kJ/mol"))


def _evaluate_openmm(molecular_system, request, rows, columns, platform):
    from molsysmt import get_form
    from molsysmt.third_party.openmm._masked_non_bonded import masked_energy
    from molsysmt.third_party.openmm._particle_evaluation import energy_context
    from molsysmt.third_party.openmm._system_inspection import live_context

    form_in = get_form(molecular_system)
    if request is not None:
        rows, columns = particle_partitions(
            request.block, request.facts, rows, columns, caller=__name__
        )
        context = energy_context(molecular_system, request, platform, __name__)
        source = request.facts["source"]
    else:
        context = live_context(molecular_system, form_in)
        if context is None:
            from molsysmt._private.mechanical_model import construct_context

            context = construct_context(molecular_system, platform=platform)
        source = (
            form_in
            if form_in in ("openmm.Context", "openmm.Simulation")
            else "converted"
        )

    values = masked_energy(context, rows, columns, caller=__name__, form=form_in)
    return values, rows, columns, source


def _record_energy(source, rows, columns, values, engine):
    """Describe the effective axes and kJ/mol values."""
    values = np.asarray(values)
    n_nonfinite = int(values.size - np.count_nonzero(np.isfinite(values)))
    source_fields = (
        dict(context_source=source)
        if engine == "OpenMM"
        else dict(model_source=source, evaluator="MolSysMT", platform="CPU")
    )
    record_execution(
        "non_bonded_energy",
        **source_fields,
        mode="internal" if columns is None else "crossed",
        rows=axis_summary(rows),
        columns=axis_summary(columns),
        shape=list(values.shape),
        status="nonfinite" if n_nonfinite else "evaluated",
        n_nonfinite=n_nonfinite,
        scalar_kj_mol=float(values) if values.ndim == 0 and not n_nonfinite else None,
        energy_kj_mol_sha256=float64_sha256(values),
    )


def _select_axis(source, selection, syntax, state, argument):
    """Resolve atom sets without losing empty or repeated partitions."""
    from molsysmt import select

    atom_indices = select(
        source, selection=selection, syntax=syntax, chemical_state=state
    )
    if atom_indices is None:
        raise ArgumentError(
            argument,
            value=atom_indices,
            caller=__name__,
        )
    nested = bool(len(atom_indices)) and is_iterable_of_iterables(atom_indices)
    partitions = atom_indices if nested else [atom_indices]
    output = []
    for partition in partitions:
        if not all(isinstance(i, (int, np.integer)) for i in partition):
            raise ArgumentError(
                argument,
                value=atom_indices,
                caller=__name__,
            )
        output.append(list(dict.fromkeys(partition)))
    return output, nested
