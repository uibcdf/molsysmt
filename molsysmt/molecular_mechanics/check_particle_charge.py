"""Compare a complete particle inventory against a stated charge convention."""

from math import fsum, isfinite

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.argdigest.particle_charge import DIGEST_OPTIONS
from molsysmt._private.smonitor import ArgumentError
from molsysmt._recorda import captures_outputs, record_execution, recorded_call

_CALLER = "molsysmt.molecular_mechanics.check_particle_charge"


def _finish(report, status, reason=None):
    report.update(status=status, reason=reason)
    if captures_outputs():
        record_execution("particle_charge", **report)
    return report


def _compare(report):
    expected = report["declared_charge_e"]
    formal = report["formal_charge_e"]
    tolerance = report["tolerance_e"]
    if report["charge_convention"] == "formal":
        if (
            expected is not None
            and formal is not None
            and abs(expected - formal) > tolerance
        ):
            return _finish(report, "unevaluated", "conflicting_references")
        if expected is None:
            expected = formal
            if expected is None:
                return _finish(report, "unevaluated", "missing_reference")
    elif expected is None:
        return _finish(report, "unevaluated", "missing_effective_reference")
    report["expected_source"] = (
        "caller_declaration"
        if report["declared_charge_e"] is not None
        else "formal_charge_inventory"
    )
    report["expected_charge_e"] = expected
    residual = report["total_charge_e"] - expected
    if not isfinite(residual):
        return _finish(report, "invalid", "residual_overflow")
    report["residual_e"] = residual
    if abs(residual) <= tolerance:
        return _finish(report, "consistent")
    return _finish(report, "mismatch", "outside_tolerance")


@recorded_call(_CALLER, "molecular_mechanics")
@arg_digest(**DIGEST_OPTIONS)
def check_particle_charge(
    model,
    *,
    charge_convention,
    expected_total_charge=None,
    chemical_state=None,
    parameter_set_index=None,
    charge_tolerance=1e-6,
    return_recorda=False,
    skip_digestion=False,
):
    """Checking the total charge of a complete mechanical particle inventory.

    Parameters
    ----------
    model : MolSys, MolecularMechanics or MolecularMechanicsDict
        Native parent, standalone working domain or typed mechanics dictionary.
        Use the parent to check a saved set or consult chemical evidence.
    charge_convention : {'formal', 'effective'}
        Use 'formal' when the net model charge should equal the net formal
        charge. Use 'effective' for a separate model-specific reference.
    expected_total_charge : int, quantity or None, default=None
        Independent total as an integer in elementary charge or a scalar
        charge quantity. Required for an effective-charge comparison.
    chemical_state : int, 'reference' or None, default=None
        State for a working parent. None uses its reference when available.
        A saved set uses its bound state. Omit this option for standalone data.
    parameter_set_index : int or None, default=None
        Zero-based saved set on a MolSys. None checks only working particles.
    charge_tolerance : float or quantity, default=1e-6
        Nonnegative absolute tolerance in elementary charge. Choose it
        according to the precision of the supplied model and reference.
    return_recorda : bool, default=False
        Return the operation record alongside the report.
    skip_digestion : bool, default=False
        Skip validation only for previously normalized arguments.

    Returns
    -------
    dict or tuple
        Report with status consistent, mismatch, unevaluated or invalid.
        Fields ending in _e use elementary charge. The residual is the
        particle sum minus the expected total. With return_recorda=True,
        return the report and the operation record.

    Raises
    ------
    ArgumentError
        If the input, convention, units or state and saved-set choices conflict,
        or a charge reference or tolerance has a masked or boolean magnitude.

    Notes
    -----
    Sum every particle once, including extra particles. Atom partial charges
    and legacy mechanical formal charges never enter the sum. The operation
    leaves all assignments intact. Agreement tests the total only.

    See Also
    --------
    molsysmt.molecular_mechanics.get_non_bonded_pair_parameters
        Inspect effective pair parameters and exceptions.

    Examples
    --------
    >>> from molsysmt.molecular_mechanics import check_particle_charge
    >>> from molsysmt.native import MolecularMechanics
    >>> check_particle_charge(MolecularMechanics(), charge_convention="formal")["reason"]
    'missing_particle_parameters'

    .. admonition:: Tutorial with more examples

       See :ref:`Tutorial_Check_particle_charge`.

    .. versionadded:: Unreleased
    """
    from molsysmt._private.partial_charges import formal_charge_inventory
    from molsysmt.native import MolSys
    from molsysmt.native._mechanical_parameter_sets import resolve
    from molsysmt.native._particle_parameters import evidence, working_table

    parent = model if isinstance(model, MolSys) else None
    if parameter_set_index is not None and parent is None:
        raise ArgumentError(
            "parameter_set_index",
            caller=_CALLER,
            message="Choose a saved set on its parent MolSys.",
        )
    if chemical_state is not None and (
        parent is None or parameter_set_index is not None
    ):
        raise ArgumentError(
            "chemical_state",
            caller=_CALLER,
            message="Choose a state only for a working MolSys.",
        )

    report = dict(
        schema="molsysmt.particle_charge@1",
        charge_convention=charge_convention,
        parameter_set_index=parameter_set_index,
        chemical_state_index=None,
        binding_status="working",
        n_atoms=None,
        n_particles=None,
        n_extra_particles=None,
        n_formal_charges=0,
        formal_charge_e=None,
        declared_charge_e=expected_total_charge,
        expected_charge_e=None,
        expected_source=None,
        total_charge_e=None,
        residual_e=None,
        tolerance_e=charge_tolerance,
    )
    if parameter_set_index is not None:
        model, binding = resolve(parent, parameter_set_index, caller=_CALLER)
        chemical_state = binding["chemical_state_index"]
        report.update(
            binding_status=binding["status"],
            chemical_state_index=chemical_state,
            binding_sha256=binding["binding_sha256"],
        )
        if model is None:
            status = "invalid" if binding["status"] == "invalid" else "unevaluated"
            return _finish(report, status, binding["reason"])

    try:
        count, table = working_table(model)
        report["n_atoms"] = count
        if table is None:
            return _finish(report, "unevaluated", "missing_particle_parameters")
        if count is None:
            return _finish(report, "unevaluated", "missing_atom_inventory")
        facts = evidence(table, count)
    except (ValueError, TypeError, KeyError, IndexError, OverflowError):
        return _finish(report, "invalid", "invalid_particle_parameters")
    for name in ("n_particles", "n_extra_particles", "particle_parameters_sha256"):
        report[name] = facts[name]
    try:
        report["total_charge_e"] = fsum(table["charge"])
    except OverflowError:
        return _finish(report, "invalid", "total_overflow")

    states = parent.chemical_states if parent is not None else None
    if states is not None and states.n_chemical_states:
        if states.n_atoms != count:
            return _finish(report, "invalid", "incompatible_chemical_inventory")
        index = (
            states.reference_chemical_state_index
            if chemical_state in (None, "reference")
            else chemical_state
        )
        if index is not None:
            index = states._resolve_index(index)
            report["chemical_state_index"] = index
            report["formal_charge_e"], report["n_formal_charges"] = (
                formal_charge_inventory(states._states[index], count)
            )
    elif chemical_state is not None:
        return _finish(report, "unevaluated", "missing_chemical_state")
    return _compare(report)
