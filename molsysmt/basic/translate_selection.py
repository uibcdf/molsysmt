from smonitor import signal

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import ArgumentError
from molsysmt._recorda import record_execution, recorded_call


@signal(tags=["api", "selection"])
@recorded_call("molsysmt.translate_selection", "selection_translation")
@arg_digest()
def translate_selection(
    selection, syntax, to_syntax, *, return_recorda=False, skip_digestion=False
):
    """
    Translating a portable atom-selection expression.

    Parameters
    ----------
    selection : str
        Expression in the source syntax. The portable profile supports exact
        atom names, exact group names, zero-based atom indices, and Boolean
        operations with parentheses.
    syntax : str
        Selection syntax used to read the expression. Accepted values are
        ``'MolSysMT'``, ``'MDTraj'``, ``'MDAnalysis'`` and ``'VMD'``.
    to_syntax : str
        Selection syntax used to render the expression. Accepts the same
        values as ``syntax``.
    return_recorda : bool, default=False
        Whether to return the Recorda operation alongside the expression.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    str or tuple
        Equivalent expression in the target syntax. With ``return_recorda=True``,
        returns ``(expression, operation_record)``.

    Raises
    ------
    ArgumentError
        Raised for unsupported syntaxes, invalid expressions, or predicates
        outside the portable profile.

    Notes
    -----
    Exact labels are uppercase ASCII names containing at least one letter.
    The receiver must use the same name values and meaning for any index literals.
    This operation needs no molecular system. For a resolved atom set on an
    existing inventory, use ``select(..., to_syntax=...)``.

    See Also
    --------
    :func:`molsysmt.basic.select`
        Evaluating a selection on a molecular system.

    Examples
    --------
    >>> import molsysmt as msm
    >>> msm.translate_selection('atom_name == "CA"', syntax='MolSysMT', to_syntax='MDAnalysis')
    'name CA'
    >>> msm.translate_selection('resname GLY ALA', syntax='VMD', to_syntax='MolSysMT')
    "group_name in ['GLY', 'ALA']"

    .. admonition:: Tutorial with more examples

       See :ref:`Tutorial_Translate_Selection`.

    .. versionadded:: 1.0.0
    """

    from .selector._portable import parse_expression, render_expression

    try:
        parsed = parse_expression(selection.strip(), syntax)
        result = render_expression(parsed, to_syntax)
    except (SyntaxError, ValueError, RecursionError) as error:
        raise ArgumentError(
            argument="selection",
            value=selection,
            caller="molsysmt.translate_selection",
            cause=error,
            message=f"Cannot translate the expression from {syntax} to {to_syntax}. {error}",
        ) from error

    record_execution(
        "selection_translation",
        mode="expression",
        profile="portable_atom_predicates",
        input_syntax=syntax,
        output_syntax=to_syntax,
    )
    return result
