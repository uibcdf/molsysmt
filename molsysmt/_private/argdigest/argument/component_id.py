import numpy as np

from molsysmt._private.smonitor import ArgumentError

from ...variables import is_all
from ._attribute_query import is_component_assignment

functions_with_boolean = (
    "molsysmt.basic.get.get",
    "molsysmt.basic.compare.compare",
)


def digest_component_id(component_id, caller=None):
    """Checks if `component_id` has the expected type and value.

    Parameters
    ----------
    component_id : Any
        The `component_id` argument for digestion.
    caller: str, optional
        Name of the function or method that is being digested.

    .. _PEP 484:
        https://www.python.org/dev/peps/pep-0484/#the-any-type

    Returns
    -------
    bool
        Either True or False when caller is `get`.

    Raises
    -------
    ArgumentError
        If the given `component_id` has not of the correct type or value.
    """

    if is_component_assignment(caller, "component_id"):
        from molsysmt.native._chemical_component_values import normalize_assignment

        return normalize_assignment("component_id", component_id, caller)

    if caller is not None:
        if caller.endswith(functions_with_boolean):
            if isinstance(component_id, bool):
                return component_id
        elif caller.startswith("molsysmt.form.") and caller.count(".to_") == 2:
            return component_id

    if is_all(component_id):
        return "all"

    if isinstance(component_id, (int, np.int64)):
        return [component_id]

    elif isinstance(component_id, list):
        return component_id

    elif isinstance(component_id, tuple):
        return list(component_id)

    elif isinstance(component_id, np.ndarray):
        return component_id.tolist()

    raise ArgumentError("component_id", value=component_id, caller=caller, message=None)
