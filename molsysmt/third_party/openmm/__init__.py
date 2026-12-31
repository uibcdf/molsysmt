# Preserve package initialization order.
# isort: off
from . import platforms
from . import forces
from . import reporters
from .build_parameterized_system import build_parameterized_system
from .get_particle_parameters import get_particle_parameters
from .get_water_constraints import get_water_constraints
from .build_system_from_particle_parameters import build_system_from_particle_parameters
from .build_system_with_fixed_particles import build_system_with_fixed_particles
from .verify_parameterized_system import verify_parameterized_system
from .build_softcore_system import build_softcore_system
from .set_softcore_coupling import set_softcore_coupling
# isort: on


def __getattr__(name):
    """Keep AMBER implementation imports out of the XML and platform paths."""
    if name == "amber":
        from importlib import import_module

        return import_module(f"{__name__}.amber")
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__():
    return sorted(set(globals()) | {"amber"})
