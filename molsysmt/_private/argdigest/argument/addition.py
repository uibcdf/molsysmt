from molsysmt._private.smonitor import ArgumentError


def digest_addition(addition, caller=None):
    """Require a reported result rather than a bare hydrogenated system."""
    if (
        isinstance(addition, dict)
        and isinstance(addition.get("report"), dict)
        and "molecular_system" in addition
    ):
        return addition
    raise ArgumentError(
        "addition",
        caller=caller,
        message="Pass the complete result of add_missing_hydrogens(..., return_report=True).",
    )
