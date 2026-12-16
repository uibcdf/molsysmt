from numbers import Integral

from molsysmt._private.smonitor import ArgumentError


def digest_n_particles(n_particles, caller=None):
    if caller in {"molsysmt.basic.get.get", "molsysmt.basic.compare.compare"}:
        from ._attribute_query import digest_query_flag

        return digest_query_flag("n_particles", n_particles, caller)
    if (
        isinstance(n_particles, Integral)
        and not isinstance(n_particles, bool)
        and n_particles > 0
    ):
        return int(n_particles)
    raise ArgumentError("n_particles", value=n_particles, caller=caller)
