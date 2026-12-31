"""Optional Recorda integration for declared MolSysMT operations."""

import sys
from contextlib import contextmanager
from contextvars import ContextVar
from functools import wraps
from inspect import signature
from numbers import Integral
from pathlib import Path

import numpy as np
from depdigest import dep_digest

_DETAILS = ContextVar("molsysmt_recorda_details", default=None)
_MAX_INDICES = 256
_MAX_ROUTE_LEGS = 16
_PARAMETERS = (
    "alignment_index",
    "copy_if_all",
    "element",
    "engine",
    "prettyprint",
    "return_report",
    "strict",
    "syntax",
)


@dep_digest("recorda")
def _required_backend():
    import recorda

    return recorda


def _source_reference(recorda, value):
    if isinstance(value, Path) or (
        type(value) is str and len(value) <= 1024 and "\n" not in value and "." in value
    ):
        path = Path(value)
        try:
            if path.is_file():
                identifier = str(path.absolute())
                if len(identifier) <= 1024:
                    return recorda.Reference("molsysmt.local_file", identifier)
        except (OSError, ValueError):
            pass
    # Allow a session's exact-type adapters to describe opaque native objects.
    # Bare text can be a complete sequence or inline molecular structure.
    return recorda.Omitted() if isinstance(value, (str, bytes, Path)) else value


def _declared_inputs(recorda, arguments):
    fields = {}
    for key in (
        "molecular_system",
        "reference_molecular_system",
        "molecular_systems",
        "from_molecular_system",
        "to_molecular_system",
    ):
        if key not in arguments:
            continue
        item = arguments[key]
        if type(item) in (tuple, list) and len(item) <= 32:
            for position, source in enumerate(item):
                fields[f"{key}_{position}"] = _source_reference(recorda, source)
        else:
            fields[key] = _source_reference(recorda, item)
    return fields


def recorded_call(name, profile, *, rejection=None, when=None):
    """Capture a public call and its bounded evidence.

    An optional ``when(args, kwargs)`` predicate limits automatic capture.
    Explicit ``return_recorda=True`` requests still create their own record.
    """

    def decorate(function):
        parameters = signature(function)

        @wraps(function)
        def wrapped(*args, **kwargs):
            requested = kwargs.get("return_recorda", False)
            provider = sys.modules.get("recorda")
            if requested is not False:
                from molsysmt._private.argdigest.argument.return_recorda import (
                    digest_return_recorda,
                )

                digest_return_recorda(requested, caller=name)
                provider = _required_backend()

            boundary = getattr(provider, "call", None)
            if boundary is None:
                if requested:
                    from molsysmt._private.smonitor import LibraryNotFoundError

                    raise LibraryNotFoundError(
                        "recorda",
                        caller=name,
                        message="Per-call provenance requires a Recorda build with recorda.call.",
                    )
                return function(*args, **kwargs)

            if requested is False and when is not None and not when(args, kwargs):
                return function(*args, **kwargs)

            try:
                bound = parameters.bind_partial(*args, **kwargs)
                bound.apply_defaults()
                arguments = bound.arguments
            except TypeError:
                # The wrapped boundary owns the native argument exception.
                arguments = {}
            from molsysmt import __version__

            with boundary(
                name,
                profile=profile,
                return_recorda=requested,
                inputs=_declared_inputs(provider, arguments),
                parameters={
                    key: arguments[key] for key in _PARAMETERS if key in arguments
                },
                implementation={"package": "molsysmt", "version": __version__},
            ) as run:
                details = {} if run.captures_outputs else None
                token = _DETAILS.set(details)
                try:
                    result = function(*args, **kwargs)
                    if details:
                        for key, facts in details.items():
                            run.output(key, facts, structured=True)
                except Exception as error:
                    if rejection is not None and details is not None:
                        # Only the owner can identify safe scientific facts.
                        # Never copy the error message or replace the native error.
                        try:
                            facts = rejection(error)
                            if facts is not None:
                                run.output("rejection", facts, structured=True)
                        except Exception:
                            error.add_note(
                                "Recorda could not store the rejection details."
                            )
                    raise
                finally:
                    _DETAILS.reset(token)
            return run.result(result)

        return wrapped

    return decorate


def _recorded_indices(value):
    if value is None or type(value) is str:
        return value
    if isinstance(value, (bool, np.bool_)):
        return bool(value)
    if isinstance(value, Integral):
        return int(value)
    if isinstance(value, np.ndarray):
        if value.ndim != 1 or value.dtype.kind not in "biu":
            return {"status": "unsupported_axis"}
    elif type(value) not in (list, tuple, range):
        return {"status": "unsupported_axis"}
    if len(value) > _MAX_INDICES:
        return {"count": len(value), "status": "omitted_by_size"}
    positions = []
    for index in value:
        if index is None:
            positions.append(None)
        elif isinstance(index, (bool, np.bool_)):
            positions.append(bool(index))
        elif isinstance(index, Integral):
            positions.append(int(index))
        else:
            return {"status": "unsupported_axis"}
    return positions


def record_selection(name, **indices):
    """Record the actual axis delivered to an adapter or produced by the method."""
    details = _DETAILS.get()
    if details is not None:
        details[name] = {
            key: _recorded_indices(value) for key, value in indices.items()
        }


def record_execution(name, **facts):
    """Record bounded native decisions without capturing result objects."""
    details = _DETAILS.get()
    if details is not None:
        details[name] = facts


def captures_outputs():
    return _DETAILS.get() is not None


def record_structure_join(items, forms, *, attribute_policy, **facts):
    """Summarize the resulting series without loading a file or copying any rows."""
    targets = []
    keys = ("temperature", "potential_energy", "kinetic_energy")
    for item, form in zip(items[:32], forms):
        target = {"form": form}
        if form in ("molsysmt.MolSys", "molsysmt.Structures"):
            data = item.structures if form == "molsysmt.MolSys" else item
            target["n_structures"] = 0 if data is None else int(data.n_structures)
            target["observables"] = [
                k for k in keys if getattr(data, k, None) is not None
            ]
        elif form == "molsysmt.StructuresDict":
            from molsysmt.form.molsysmt_StructuresDict._axes import dimensions

            target["n_structures"] = int(dimensions(item, "molsysmt.get")[0])
            target["observables"] = [k for k in keys if item.get(k) is not None]
        targets.append(target)
    record_execution(
        "structure_join",
        attribute_policy=attribute_policy,
        n_targets=len(items),
        targets=targets,
        targets_truncated=len(items) > len(targets),
        **facts,
    )


def record_conversion(source, target, adapter, arguments, options=None):
    """Append one actually selected conversion leg to the current operation."""
    details = _DETAILS.get()
    if details is None:
        return
    path = details.setdefault("conversion_path", [])
    if len(path) == _MAX_ROUTE_LEGS:
        details["conversion_path_status"] = "omitted_additional_legs"
        return
    axes = {key: value for key, value in arguments.items() if key.endswith("_indices")}
    if options is not None:
        axes.update(
            {key: value for key, value in options.items() if key.endswith("_indices")}
        )
    provider = getattr(adapter, "__module__", type(adapter).__module__)
    name = getattr(adapter, "__name__", type(adapter).__name__)
    path.append(
        {
            "source_form": source,
            "target_form": target,
            "adapter": f"{provider}.{name}",
            "adapter_indices": {
                key: _recorded_indices(value) for key, value in axes.items()
            },
        }
    )


@contextmanager
def projected_conversion_facts():
    """Keep evidence for one member of a collection off its siblings' axes."""
    facts = {}
    if not captures_outputs():
        yield facts
        return
    token = _DETAILS.set({"conversion_path": [facts]})
    try:
        yield facts
    finally:
        _DETAILS.reset(token)


def record_conversion_result(name, *, overwrite=True, **facts):
    """Record a native decision on the conversion leg that produced it."""
    details = _DETAILS.get()
    if details and "conversion_path_status" not in details:
        path = details.get("conversion_path")
        if path and (overwrite or name not in path[-1]):
            path[-1][name] = facts
