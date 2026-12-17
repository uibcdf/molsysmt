"""Validate OpenMM reporter arguments separately from molecular quantities."""

from numbers import Integral
from pathlib import Path

from molsysmt._private.smonitor import ArgumentConflictError, ArgumentError

from .argument.output_filename import digest_output_filename
from .argument.selection import digest_selection
from .argument.syntax import digest_syntax

DIGEST_OPTIONS = dict(
    digestion_source=__name__, digestion_style="registry", strictness="error"
)


def _file(file, caller=None):
    path = digest_output_filename(file, caller)
    if not path:
        raise ArgumentError("file", caller=caller)
    return Path(path).absolute()


def _topology(topology, caller=None):
    from openmm.app import Topology

    if not isinstance(topology, (bool, Topology)):
        raise ArgumentError("topology", caller=caller)
    return topology


def _flag(name):
    def digest(value, caller=None):
        if not isinstance(value, bool):
            raise ArgumentError(name, caller=caller)
        return value

    return digest


def _interval(reportInterval, caller=None):
    if (
        isinstance(reportInterval, bool)
        or not isinstance(reportInterval, Integral)
        or reportInterval <= 0
    ):
        raise ArgumentError("reportInterval", caller=caller)
    return int(reportInterval)


def _steps(steps, caller=None):
    if steps is None:
        return None
    if isinstance(steps, bool) or not isinstance(steps, Integral) or steps < 0:
        raise ArgumentError("steps", caller=caller)
    return int(steps)


def _precision(name):
    def digest(value, caller=None):
        if value is not None:
            raise ArgumentConflictError(
                name,
                "format_version",
                reason="H5MSM 1.0 uses field-specific dtypes. Omit global precision options.",
                caller=caller,
            )

    return digest


def _compression(compression, caller=None):
    if compression not in (None, "gzip", "lzf"):
        raise ArgumentError("compression", caller=caller)
    return compression


def _level(compression_opts, compression, caller=None):
    if compression_opts is None:
        return None
    if (
        compression != "gzip"
        or isinstance(compression_opts, bool)
        or not isinstance(compression_opts, Integral)
        or not 0 <= compression_opts <= 9
    ):
        raise ArgumentError(
            "compression_opts",
            caller=caller,
            message="Only gzip accepts a compression level from 0 to 9.",
        )
    return int(compression_opts)


ARGUMENT_DIGESTERS = {
    "file": _file,
    "reportInterval": _interval,
    "steps": _steps,
    "selection": digest_selection,
    "syntax": digest_syntax,
    "topology": _topology,
    "compression": _compression,
    "compression_opts": _level,
    "int_precision": _precision("int_precision"),
    "float_precision": _precision("float_precision"),
}
for _name in (
    "time",
    "box",
    "coordinates",
    "velocities",
    "potentialEnergy",
    "kineticEnergy",
    "temperature",
    "includeInitialContext",
    "constantReportInterval",
    "constantStepSize",
    "constantBox",
    "auto_close",
):
    ARGUMENT_DIGESTERS[_name] = _flag(_name)
