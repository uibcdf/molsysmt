from pathlib import Path

from molsysmt._private.smonitor import ArgumentError


def digest_manifest(manifest, caller=None):
    if (
        isinstance(manifest, (str, Path))
        and str(manifest).strip()
        and "://" not in str(manifest)
    ):
        return str(manifest)
    raise ArgumentError(
        "manifest", caller=caller, message="Supply a local manifest path."
    )
