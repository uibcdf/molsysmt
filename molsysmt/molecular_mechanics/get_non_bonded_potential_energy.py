"""Measure internal or crossed nonbonded energies on one structure."""

import numpy as np
from depdigest import dep_digest

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.mechanical_identity import float64_sha256, json_sha256
from molsysmt._private.smonitor import (
    ArgumentConflictError,
    ArgumentError,
)
from molsysmt._private.variables import is_iterable_of_iterables
from molsysmt._recorda import captures_outputs, record_execution, recorded_call


@recorded_call(__name__, "molecular_mechanics")
@arg_digest()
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
):
    """
    Calculating non-bonded potential energy within or between atom selections.

    With two disjoint atom sets A and B, evaluate E(A union B)-E(A)-E(B)
    using the configured engine's standard non-bonded force. A partitioned
    input requests one matrix entry per pair of sets, not per structure.

    Newly constructed models reject stored controls that the selected adapter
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
        Selects newly constructed contexts; existing Context/Simulation inputs
        retain their actual platform. Unknown names and known unavailable
        platforms have separate native diagnostics. Device failures propagate.
    engine : str, default='OpenMM'
        Computation engine. Currently only 'OpenMM' is implemented.
    syntax : str, default='MolSysMT'
        Selection syntax used to evaluate `selection` (e.g., 'MolSysMT', 'MDTraj').
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    return_recorda : bool, default=False
        Request the Recorda operation view for this calculation. Requires
        Recorda and respects the active session's capture policy.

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
        If the axes share atoms or a partitioned input has no second selection.
    ArgumentError
        If atom indices or partition nesting are invalid.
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

    Recorda identifies the unmasked System, live state, particle selections
    and energy in kJ/mol. Keep the source model, coordinates, selections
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

    .. admonition:: Tutorial with more examples

       See :ref:`Tutorial_Get_non_bonded_potential_energy` for partitioned
       selections, units and interpretation limits.

    .. versionadded:: 1.0.0
    """

    from molsysmt import get_form, select

    atom_indices = select(molecular_system, selection=selection, syntax=syntax)
    partitions_1, nested_1 = _normalize_atom_partitions(atom_indices, "selection")
    nested_2 = False
    if selection_2 is not None:
        atom_indices_2 = select(molecular_system, selection=selection_2, syntax=syntax)
        partitions_2, nested_2 = _normalize_atom_partitions(
            atom_indices_2, "selection_2"
        )
        members_1 = {i for partition in partitions_1 for i in partition}
        members_2 = {i for partition in partitions_2 for i in partition}
        if members_1 & members_2:
            raise ArgumentConflictError(
                "selection",
                "selection_2",
                reason="Nonbonded interaction decomposition requires disjoint atom sets between the two axes.",
                caller="molsysmt.molecular_mechanics.get_non_bonded_potential_energy",
            )
    else:
        if nested_1:
            raise ArgumentConflictError(
                "selection",
                "selection_2",
                reason="A partitioned selection requires an explicit second selection; internal energy accepts one flat selection.",
                caller="molsysmt.molecular_mechanics.get_non_bonded_potential_energy",
            )
        partitions_2 = None

    if engine == "OpenMM":
        from molsysmt.third_party.openmm._masked_non_bonded import masked_energy
        from molsysmt.third_party.openmm._system_inspection import live_context

        form_in = get_form(molecular_system)
        context = live_context(molecular_system, form_in)
        if context is None:
            from molsysmt._private.mechanical_model import construct_context

            context = construct_context(molecular_system, platform=platform)

        values = masked_energy(
            context, partitions_1, partitions_2, caller=__name__, form=form_in
        )
        if partitions_2 is not None and not (nested_1 or nested_2):
            values = values[0, 0]
        if captures_outputs():
            _record_energy(form_in, partitions_1, partitions_2, values)
        return puw.standardize(puw.quantity(values, "kJ/mol"))

    else:
        raise NotImplementedError


def _axis_summary(partitions):
    count = sum(map(len, partitions))
    summary = dict(
        n_partitions=len(partitions), n_indices=count, sha256=json_sha256(partitions)
    )
    if len(partitions) <= 32 and count <= 256:
        summary["particle_indices"] = [list(map(int, row)) for row in partitions]
    else:
        summary["status"] = "omitted_by_size"
    return summary


def _record_energy(form, rows, columns, values):
    """Describe exactly the axes and kJ/mol values delivered by the engine."""
    values = np.asarray(values)
    n_nonfinite = int(values.size - np.count_nonzero(np.isfinite(values)))
    record_execution(
        "non_bonded_energy",
        context_source=form
        if form in ("openmm.Context", "openmm.Simulation")
        else "converted",
        mode="internal" if columns is None else "crossed",
        rows=_axis_summary(rows),
        columns=None if columns is None else _axis_summary(columns),
        shape=list(values.shape),
        status="nonfinite" if n_nonfinite else "evaluated",
        n_nonfinite=n_nonfinite,
        scalar_kj_mol=float(values) if values.ndim == 0 and not n_nonfinite else None,
        energy_kj_mol_sha256=float64_sha256(values),
    )


def _normalize_atom_partitions(atom_indices, argument):
    """Normalize resolved atom sets without losing empty or repeated partitions."""
    if atom_indices is None:
        raise ArgumentError(
            argument,
            value=atom_indices,
            caller="molsysmt.molecular_mechanics.get_non_bonded_potential_energy",
        )
    nested = bool(len(atom_indices)) and is_iterable_of_iterables(atom_indices)
    partitions = atom_indices if nested else [atom_indices]
    output = []
    for partition in partitions:
        if not all(isinstance(i, (int, np.integer)) for i in partition):
            raise ArgumentError(
                argument,
                value=atom_indices,
                caller="molsysmt.molecular_mechanics.get_non_bonded_potential_energy",
            )
        output.append(list(dict.fromkeys(partition)))
    return output, nested
