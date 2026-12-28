"""Accept a force and its construction report as a single live control."""

from molsysmt._private.smonitor import ArgumentError


def digest_restraint(restraint, caller=None):
    if (
        isinstance(restraint, dict)
        and "force" in restraint
        and isinstance(restraint.get("report"), dict)
    ):
        return restraint
    raise ArgumentError(
        "restraint",
        caller=caller,
        message="Supply the result of the restraint builder with return_report=True.",
    )
