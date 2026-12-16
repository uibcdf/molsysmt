"""Inspect native particle tables and mapped OpenMM nonbonded forces."""

from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.argdigest.non_bonded_pairs import DIGEST_OPTIONS
from molsysmt._private.mechanical_identity import report_sha256
from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError
from molsysmt._recorda import (
    captures_outputs,
    record_execution,
    record_selection,
    recorded_call,
)

from ._pair_parameters import classify_exceptions, mix, validate_terms

_CALLER = "molsysmt.molecular_mechanics.get_non_bonded_pair_parameters"


def _finish(report, reason=None):
    report["reason"] = reason
    report["status"] = "evaluated" if reason is None else "unevaluated"
    if captures_outputs():
        record_execution(
            "non_bonded_pairs",
            **{
                k: v
                for k, v in report.items()
                if k
                not in (
                    "pairs",
                    "excluded_pairs",
                    "exception_pairs",
                    "excluded_particle_pairs",
                    "exception_particle_pairs",
                )
            },
            n_excluded=len(report["excluded_pairs"]) if reason is None else None,
            n_modified=len(report["exception_pairs"]) if reason is None else None,
            report_sha256=report_sha256(report),
        )
    return report


def _ordinary(first, second, rule):
    if min(*first[1:], *second[1:]) < 0:
        raise StructuralInconsistencyError(
            reason="Negative particle sigma or epsilon.", caller=_CALLER
        )
    values = mix(first, second, rule)
    validate_terms(*values, caller=_CALLER)
    return values


def _classify(
    forward, inverse, pairs, by_particle, exceptions, particle, rule, *, native
):
    """Project complete inventories and evaluate just the requested pairs."""

    def particles(i, j):
        return (int(i), int(j)) if by_particle else (int(forward[i]), int(forward[j]))

    requested = {tuple(sorted(particles(*pair))) for pair in pairs}
    replacements = {}
    excluded, modified = [], []
    excluded_particles, modified_particles = [], []
    unmapped = 0
    for index, (a, b, silent, values) in enumerate(
        classify_exceptions(exceptions, _CALLER)
    ):
        key = tuple(sorted((a, b)))
        if native:
            (excluded_particles if silent else modified_particles).append(list(key))
        i, j = int(inverse[a]), int(inverse[b])
        if min(i, j) < 0:
            unmapped += 1
        else:
            (excluded if silent else modified).append(sorted((i, j)))
        if key in requested:
            replacements[key] = (index, "excluded" if silent else "modified", values)
    rows = []
    for pair in pairs:
        a, b = particles(*pair)
        entry = replacements.get(tuple(sorted((a, b))))
        if entry is None:
            entry = (None, "normal", _ordinary(particle(a), particle(b), rule))
        index, classification, (product, sigma, epsilon) = entry
        rows.append(
            dict(
                atom_indices=[int(inverse[a]), int(inverse[b])],
                particle_indices=[a, b],
                exception_index=index,
                classification=classification,
                charge_product_e2=float(product),
                sigma_nm=float(sigma),
                epsilon_kj_mol=float(epsilon),
            )
        )
    result = dict(
        pairs=rows, excluded_pairs=sorted(excluded), exception_pairs=sorted(modified)
    )
    if native:
        result.update(
            excluded_particle_pairs=sorted(excluded_particles),
            exception_particle_pairs=sorted(modified_particles),
            n_unmapped_exceptions=unmapped,
        )
    return result


def _native_exceptions(table):
    for (a, b), q, s, e in zip(
        table["particle_pairs"],
        table["charge_product"],
        table["sigma"],
        table["epsilon"],
        strict=True,
    ):
        yield int(a), int(b), q, s, e


def _check_bounds(pairs, by_particle, size):
    if size is not None and any(max(pair) >= size for pair in pairs):
        raise ArgumentError(
            "particle_pairs" if by_particle else "atom_pairs",
            caller=_CALLER,
            message="Use indices within the requested model axis.",
        )


def _native_report(model, pairs, by_particle):
    from molsysmt.native._particle_parameters import _inverse, evidence, working_table

    count, block = working_table(model)

    report = dict(
        schema="molsysmt.native_non_bonded_pair_parameters@1",
        axis="atom_index",
        requested_axis="particle_index" if by_particle else "atom_index",
        n_source_atoms=count,
        n_requested=len(pairs),
        pairs=None,
        excluded_pairs=None,
        exception_pairs=None,
        excluded_particle_pairs=None,
        exception_particle_pairs=None,
        n_unmapped_exceptions=None,
    )
    if not by_particle:
        _check_bounds(pairs, False, count)
    if block is None:
        return _finish(report, "missing_particle_parameters")
    report.update(evidence(block, count))
    if by_particle:
        _check_bounds(pairs, True, report["n_particles"])
    if "combining_rule" not in block:
        return _finish(report, "missing_pair_parameters")

    def particle(index):
        return tuple(
            float(block[field][index]) for field in ("charge", "sigma", "epsilon")
        )

    report.update(
        _classify(
            block["atom_to_particle"],
            _inverse(block),
            pairs,
            by_particle,
            _native_exceptions(block["exceptions"]),
            particle,
            block["combining_rule"],
            native=True,
        )
    )
    return _finish(report)


@recorded_call(_CALLER, "molecular_mechanics")
@arg_digest(**DIGEST_OPTIONS)
def get_non_bonded_pair_parameters(
    model,
    atom_pairs=None,
    *,
    particle_pairs=None,
    skip_digestion=False,
    return_recorda=False,
):
    """Inspecting effective nonbonded parameters for atom or particle pairs.

    Parameters
    ----------
    model : MolSys, MolecularMechanics, MolecularMechanicsDict or dict
        Native working particle table or complete result of
        :func:`molsysmt.third_party.openmm.build_parameterized_system`.
        To inspect a saved set, pass the result of
        ``source.get_mechanical_parameters(index)``.
    atom_pairs : list, tuple, numpy.ndarray or None, default=None
        Ordered rows of two distinct atom indices. For OpenMM these refer to
        the prepared atoms. Repetition and orientation are preserved.
    particle_pairs : list, tuple, numpy.ndarray or None, default=None
        Ordered rows on the particle axis, including extra particles. Supply
        at most one pair argument. Omit both to obtain inventories alone.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    return_recorda : bool, default=False
        Return the result together with its Recorda operation view.

    Returns
    -------
    dict or tuple
        JSON-compatible report or the report and a Recorda view. On evaluation,
        pairs give the effective charge product in squared elementary charges,
        sigma in nm and epsilon in kJ/mol. Pass the sorted atom inventories
        ``excluded_pairs`` and ``exception_pairs`` to
        :func:`molsysmt.structure.get_steric_overlaps` after checking status.
        Native reports also give ``excluded_particle_pairs`` and
        ``exception_particle_pairs``. A particle without an atom has atom
        index -1 in a requested row and never enters the atom inventories.

    Raises
    ------
    ArgumentError
        If the input form or the requested pairs are invalid.
    ValueError
        If the native particle table violates its storage contract.
    StructuralInconsistencyError
        If exception indices or inspected force parameters are invalid.

    Notes
    -----
    Native tables require an explicit combining rule and a complete exception
    table. Missing data leave the result unevaluated. Ordinary pairs multiply
    charges and use geometric mean epsilon. Lorentz-Berthelot uses arithmetic
    mean sigma and the geometric rule uses geometric mean sigma.
    OpenMM inspection requires one standard NonbondedForce with Lorentz-Berthelot
    mixing. An explicit exception replaces all three terms. A zero charge product
    and zero epsilon together identify an excluded exception. A normal pair
    can have both terms zero. Modified exceptions remain visible to the
    geometric screen. Offsets, additional unsupported forces or an incomplete
    map leave the result unevaluated. The model supplies parameters only.
    The method and cutoff distance describe the force. This operation does
    not apply a distance cutoff, a switch or reciprocal-space corrections.

    See Also
    --------
    molsysmt.structure.get_steric_overlaps : Screen geometric overlaps.
    molsysmt.molecular_mechanics.get_non_bonded_potential_energy : Evaluate selected sets.

    Examples
    --------
    >>> import molsysmt as msm
    >>> peptide = msm.build.build_peptide("AceAlaNme")
    >>> model = msm.third_party.openmm.build_parameterized_system(peptide, {1: "ALA"})
    >>> report = msm.molecular_mechanics.get_non_bonded_pair_parameters(model, [[0, 1]])
    >>> report["status"], report["pairs"][0]["atom_indices"]
    ('evaluated', [0, 1])
    >>> from molsysmt.native import MolecularMechanics
    >>> q = msm.pyunitwizard.quantity
    >>> table = dict(atom_to_particle=[1], mass=q([1., 2.], "Da"),
    ...              charge=q([-0.5, 0.5], "elementary_charge"),
    ...              sigma=q([0.2, 0.4], "nm"), epsilon=q([1., 4.], "kJ/mol"),
    ...              combining_rule="geometric", exceptions={})
    >>> native = MolecularMechanics(particle_parameters=table)
    >>> row = msm.molecular_mechanics.get_non_bonded_pair_parameters(
    ...     native, particle_pairs=[[1, 0]])["pairs"][0]
    >>> row["atom_indices"], row["epsilon_kj_mol"]
    ([0, -1], 2.0)

    .. admonition:: User guide

       See :ref:`Tutorial_Get_non_bonded_pair_parameters`.

    .. versionadded:: Unreleased
    """
    if atom_pairs is not None and particle_pairs is not None:
        raise ArgumentError(
            "particle_pairs",
            caller=_CALLER,
            message="Choose either atom_pairs or particle_pairs.",
        )
    by_particle = particle_pairs is not None
    pairs = particle_pairs if by_particle else atom_pairs
    if pairs is None:
        pairs = []
    if captures_outputs():
        axis = "particle" if by_particle else "atom"
        record_selection(
            "requested_pairs",
            **{
                f"first_{axis}_indices": [i for i, j in pairs],
                f"second_{axis}_indices": [j for i, j in pairs],
            },
        )
    if isinstance(model, dict):
        return _openmm_report(model, pairs, by_particle)
    return _native_report(model, pairs, by_particle)


@dep_digest("openmm")
def _openmm_report(model, pairs, by_particle):
    from molsysmt.third_party.openmm._non_bonded import (
        exception_parameters,
        inspect_force,
        particle_parameters,
    )

    facts, mapping, force = inspect_force(model, _CALLER)
    _check_bounds(pairs, by_particle, facts["n_particles"])
    report = dict(
        schema="molsysmt.non_bonded_pair_parameters@1",
        axis="prepared_atom_index",
        n_requested=len(pairs),
        pairs=None,
        excluded_pairs=None,
        exception_pairs=None,
        **facts,
    )
    if by_particle:
        report["requested_axis"] = "particle_index"
    if force is None:
        return _finish(report, facts["reason"])
    report.update(
        _classify(
            mapping["source_to_output_atom_indices"],
            mapping["output_to_source_atom_indices"],
            pairs,
            by_particle,
            exception_parameters(force, _CALLER),
            lambda index: particle_parameters(force, index),
            "lorentz-berthelot",
            native=False,
        )
    )
    return _finish(report)
