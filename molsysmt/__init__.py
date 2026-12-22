"""Working with molecular systems through a shared, form-agnostic API.

MolSysMT provides native molecular domains and tools for querying, conversion,
preparation and analysis. Each operation requires the attributes and supported
delivery routes described by its public contract.
"""

# Preserve the root package bootstrap order.
# isort: off
import importlib

from ._runtime_version import resolve_version as _resolve_runtime_version

__version__ = _resolve_runtime_version(__file__)

from smonitor.integrations import ensure_configured as _ensure_smonitor_configured
from molsysmt._private.smonitor import PACKAGE_ROOT as _SMONITOR_PACKAGE_ROOT

_ensure_smonitor_configured(_SMONITOR_PACKAGE_ROOT)
# isort: on


# Central lazy-loading registry mapping public attribute/submodule names
# to their respective internal import submodules.
_LAZY_ATTRIBUTES = {
    "permute_atoms": (".basic", "permute_atoms"),
    # Submodules
    "configure": ".configure",
    "core": ".core",
    "basic": ".basic",
    "form": ".form",
    "element": ".element",
    "attribute": ".attribute",
    "topology": ".topology",
    "chemical_states": ".chemical_states",
    "structure": ".structure",
    "build": ".build",
    "supported": ".supported",
    "pbc": ".pbc",
    "physchem": ".physchem",
    "molecular_mechanics": ".molecular_mechanics",
    "molecular_dynamics": ".molecular_dynamics",
    "h5msm": ".h5msm",
    "interactions": ".interactions",
    "hbonds": ".hbonds",
    "third_party": ".third_party",
    "thirds": ".third_party",
    "systems": (".systems", "systems"),
    # pyunitwizard alias
    "pyunitwizard": ("._pyunitwizard", "puw"),
    # Native classes
    "MolSysBuilder": (".native", "MolSysBuilder"),
    "Interactions": (".interactions.result", "Interactions"),
    "ChemicalStates": (".native", "ChemicalStates"),
    "MolecularMechanicsDict": (".native", "MolecularMechanicsDict"),
    "ChemicalStatesDict": (".native", "ChemicalStatesDict"),
    "InteractionsDict": (".native", "InteractionsDict"),
    "MolSysDict": (".native", "MolSysDict"),
    "TopologyDict": (".native", "TopologyDict"),
    # Basic functions
    "is_a_molecular_system": (".basic", "is_a_molecular_system"),
    "are_multiple_molecular_systems": (".basic", "are_multiple_molecular_systems"),
    "has_attribute": (".basic", "has_attribute"),
    "where_is_attribute": (".basic", "where_is_attribute"),
    "get_attributes": (".basic", "get_attributes"),
    "get_label": (".basic", "get_label"),
    "get_form": (".basic", "get_form"),
    "select": (".basic", "select"),
    "translate_selection": (".basic", "translate_selection"),
    "convert": (".basic", "convert"),
    "get_conversion_report": (".basic", "get_conversion_report"),
    "ConversionIssue": (".basic", "ConversionIssue"),
    "ConversionReport": (".basic", "ConversionReport"),
    "copy": (".basic", "copy"),
    "extract": (".basic", "extract"),
    "get": (".basic", "get"),
    "set": (".basic", "set"),
    "info": (".basic", "info"),
    "remove": (".basic", "remove"),
    "merge": (".basic", "merge"),
    "add": (".basic", "add"),
    "concatenate_structures": (".basic", "concatenate_structures"),
    "append_structures": (".basic", "append_structures"),
    "is_composed_of": (".basic", "is_composed_of"),
    "contains": (".basic", "contains"),
    "compare": (".basic", "compare"),
    "view": (".basic", "view"),
    "Iterator": (".basic", "Iterator"),
    # SMonitor exceptions / helpers
    "ArgumentError": ("._private.smonitor", "ArgumentError"),
    "ArgumentChoiceError": ("._private.smonitor", "ArgumentChoiceError"),
    "ArgumentLengthError": ("._private.smonitor", "ArgumentLengthError"),
    "ArgumentConflictError": ("._private.smonitor", "ArgumentConflictError"),
    "StructuralInconsistencyError": (
        "._private.smonitor",
        "StructuralInconsistencyError",
    ),
    "InternalAlgorithmError": ("._private.smonitor", "InternalAlgorithmError"),
    "IteratorError": ("._private.smonitor", "IteratorError"),
    "LibraryNotFoundError": ("._private.smonitor", "LibraryNotFoundError"),
    "MolecularSystemNeededError": ("._private.smonitor", "MolecularSystemNeededError"),
    "MolecularSystemsNeededError": (
        "._private.smonitor",
        "MolecularSystemsNeededError",
    ),
    "MultipleMolecularSystemsError": (
        "._private.smonitor",
        "MultipleMolecularSystemsError",
    ),
    "MolecularSystemVerificationError": (
        "._private.smonitor",
        "MolecularSystemVerificationError",
    ),
    "NotCompatibleConversionError": (
        "._private.smonitor",
        "NotCompatibleConversionError",
    ),
    "NotImplementedConversionError": (
        "._private.smonitor",
        "NotImplementedConversionError",
    ),
    "NotImplementedIteratorError": (
        "._private.smonitor",
        "NotImplementedIteratorError",
    ),
    "NotImplementedMethodError": ("._private.smonitor", "NotImplementedMethodError"),
    "MemoryBudgetExceededError": ("._private.smonitor", "MemoryBudgetExceededError"),
    "UnsupportedMechanicalControlError": (
        "._private.smonitor",
        "UnsupportedMechanicalControlError",
    ),
    "NotSupportedFormError": ("._private.smonitor", "NotSupportedFormError"),
    "NotSupportedSyntaxError": ("._private.smonitor", "NotSupportedSyntaxError"),
    "NotWithThisFormError": ("._private.smonitor", "NotWithThisFormError"),
    "FileAlreadyHandledError": ("._private.smonitor", "FileAlreadyHandledError"),
    "FileContentError": ("._private.smonitor", "FileContentError"),
    "ChemicalReferenceLookupError": (
        "._private.smonitor",
        "ChemicalReferenceLookupError",
    ),
    "warn": ("._private.smonitor", "warn"),
    "warn_once": ("._private.smonitor", "warn_once"),
}


def __getattr__(name: str):
    if name in _LAZY_ATTRIBUTES:
        target = _LAZY_ATTRIBUTES[name]
        if isinstance(target, str):
            # Target is a submodule to import lazily
            mod = importlib.import_module(target, __name__)
            globals()[name] = mod
            return mod
        elif isinstance(target, tuple):
            # Target is an attribute (function, class, exception) inside a submodule
            submod_path, attr_name = target
            mod = importlib.import_module(submod_path, __name__)
            val = getattr(mod, attr_name)
            globals()[name] = val
            return val

    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__():
    return sorted(list(globals().keys()) + list(_LAZY_ATTRIBUTES.keys()))


__all__ = []


# The unit policy is declared when this package is imported, not on first use.
# Reaching it lazily meant `puw.configure.report()` described an empty session
# until something happened to touch it, and a user calling PyUnitWizard
# directly after importing this package got NoStandardsError. The cost is paid
# once per process -- a second suite library costs about 2 ms -- and it is a
# cost the session pays anyway at its first unit operation.
from . import _pyunitwizard  # noqa: E402,F401
