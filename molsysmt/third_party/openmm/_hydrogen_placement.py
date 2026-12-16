"""Call-local randomness for OpenMM's Python Modeller placement."""

import random
from dis import get_instructions
from threading import Lock
from types import FunctionType

from molsysmt._private.smonitor import NotImplementedMethodError

_CALLER = "molsysmt.build.add_missing_hydrogens"
_HYDROGEN_DEFINITIONS_LOCK = Lock()


def _unsupported(reason):
    return NotImplementedMethodError(
        caller=_CALLER,
        method="seeded OpenMM hydrogen placement",
        message=reason,
    )


def add_hydrogens(modeller, pH, random_seed):
    """Return selected variants and the OpenMM placement policy used."""
    if random_seed is None:
        variants = modeller.addHydrogens(pH=pH)
        return variants, {
            "method": "openmm_default",
            "random_seed": None,
            "platform_selection": "openmm_default",
        }

    from openmm import Context, OpenMMException, Platform

    method = getattr(modeller.addHydrogens, "__func__", None)
    if (
        not isinstance(method, FunctionType)
        or method.__module__ != "openmm.app.modeller"
        or method.__globals__.get("random") is not random
        or method.__globals__.get("Context") is not Context
        or not hasattr(modeller, "_hasLoadedStandardHydrogens")
    ):
        raise _unsupported(
            "This OpenMM Modeller does not expose the reviewed placement bindings."
        )
    globals_read = {
        instruction.argval
        for instruction in get_instructions(method)
        if instruction.opname == "LOAD_GLOBAL"
    }
    if not {"random", "Context"} <= globals_read:
        raise _unsupported(
            "This OpenMM Modeller does not use the reviewed random and Context names."
        )

    try:
        cpu = Platform.getPlatformByName("CPU")
    except OpenMMException as error:
        raise _unsupported(
            "Seeded hydrogen placement requires OpenMM's CPU platform."
        ) from error
    properties = {"Threads": "1"}
    available = cpu.getPropertyNames()
    if "Threads" not in available:
        raise _unsupported(
            "Seeded hydrogen placement requires a per-context CPU Threads setting."
        )
    if "DeterministicForces" in available:
        properties["DeterministicForces"] = "true"
    effective = {}

    def create_context(system, integrator, platform):
        context = Context(system, integrator, platform, properties)
        actual_platform = context.getPlatform()
        effective.update(
            (name, actual_platform.getPropertyValue(context, name))
            for name in properties
        )
        if actual_platform.getName() != cpu.getName() or effective != properties:
            raise _unsupported(
                "OpenMM did not apply the seeded placement context settings."
            )
        return context

    # Bind only this invocation. Modeller's module, Python random, and the
    # OpenMM platform defaults remain shared with other code in the process.
    seeded = FunctionType(
        method.__code__,
        dict(
            method.__globals__,
            random=random.Random(random_seed),
            Context=create_context,
        ),
        method.__name__,
        method.__defaults__,
        method.__closure__,
    )
    seeded.__kwdefaults__ = method.__kwdefaults__
    # The standard definitions are a lazy class cache. Older OpenMM builds
    # load them inline, so the first seeded call initializes them under the lock.
    variants = None
    with _HYDROGEN_DEFINITIONS_LOCK:
        if not modeller._hasLoadedStandardHydrogens:
            load = getattr(modeller, "_loadStandardHydrogenDefinitions", None)
            if load is None:
                variants = seeded(modeller, pH=pH, platform=cpu)
            else:
                load()
    if variants is None:
        variants = seeded(modeller, pH=pH, platform=cpu)
    if not effective:
        raise _unsupported("OpenMM did not create the seeded placement context.")
    return variants, {
        "method": "seeded_openmm_cpu",
        "random_seed": random_seed,
        "random_generator": "python.random.Random",
        "platform": cpu.getName(),
        "platform_properties": effective,
        "reproducibility_scope": "same_input_and_runtime_build",
    }
