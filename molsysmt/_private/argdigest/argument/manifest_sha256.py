import re

from molsysmt._private.smonitor import ArgumentError


def digest_manifest_sha256(manifest_sha256, caller=None):
    if manifest_sha256 is None or (
        isinstance(manifest_sha256, str)
        and re.fullmatch("[a-f0-9]{64}", manifest_sha256)
    ):
        return manifest_sha256
    raise ArgumentError(
        "manifest_sha256", caller=caller, message="Expected a lowercase SHA-256 digest."
    )
