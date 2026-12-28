<!--
SYNCHRONIZED MOLSYSSUITE GUIDE — DO NOT EDIT COMPONENT COPIES.
Canonical source: https://github.com/uibcdf/depdigest/blob/main/standards/DEPDIGEST_GUIDE.md
-->

# DepDigest Guide (Canonical)

Source of truth for integrating and using **DepDigest** in this library.

Metadata
- Source repository: `depdigest`
- Source document: `standards/DEPDIGEST_GUIDE.md`
- Source version: `depdigest@0.16.0` (internal Forgejo source only)
- Public package baseline: `depdigest@0.15.2`
- Runtime implementation: `b27966a1eca6476d8b84d750f5dc0dac1eccf625`
- Publication tracking: `uibcdf/depdigest#49` (0.15.2 public Conda qualification); base registry: `uibcdf/depdigest#34`
- Adapter-inspection publication tracking: `uibcdf/depdigest#37`; implementation
  `uibcdf/depdigest#36`. Public 0.14.0 does not provide this option.
- Last source update: 2026-12-27
- Consumer synchronization: audit delivery in `uibcdf/molsyssuite#95`;
  declaration-based registry admission/handoff in `uibcdf/molsyssuite#115`.

## What is DepDigest

DepDigest manages **optional dependencies** and **lazy loading**. Hosts can
defer backend imports by guarding the operation that requests each capability.

## Migration from 0.15.2 to the 0.16.0 source

The following changes apply to the internal 0.16.0 source. Keep public
dependencies on a qualified package version. For a source evaluation,
check the tag and the imported version, review any upper bound such as
`<0.16`, and validate the host operation in an isolated environment.

- Check the audit exit code before parsing JSON. An incomplete scan returns
  2 and writes to stderr, even with `--allow-violations`. Completed audits
  retain statuses 0 and 1. Dotted selectors include submodules and matching
  from-imports. Directory exemptions apply to that tree only.
- Set `pypi` explicitly to keep a pip command in `get_info`. The inventory
  no longer infers a PyPI name from a Python import. A declared library
  without a type defaults to `soft` for filtering and strict loading.
- Positional-only conditions use the positional argument or its default,
  independently of same-named entries in `**kwargs`. A nonmatching condition
  skips package configuration and dependency lookup. Guards on ordinary
  Python functions leave deferred annotations unevaluated on Python 3.14.
- Iteration, length and truth tests on `LazyRegistry` start its full scan.
  Concurrent initial reads wait for the scan on that registry. A plugin
  initializer must avoid waiting on another reader of the same registry.
  Use `DeclaredRegistry` to enumerate names without loading plugins.
- For dotted Python names, `get_info` and restricted visibility checks
  use package search paths without importing optional parents. Custom
  finders or paths created by an initializer can give different results
  on execution. Use an explicit guard on each operation. Clear both
  cached probe results with `is_installed.cache_clear()` after installation.
- Cached declared failures retain a shared cause and an origin note with
  live traceback frames detached. Load events through `get()`, `items()`
  and `values()` identify the application call site.
- Applications own logging and warning capture. Enable the desired bridges
  explicitly in SMonitor. Plugin failures use the catalog, with no duplicate
  debug log. See the capture permissions below.

## Why this matters in this library

- **Startup Performance**: Prevents accidental top-level imports of optional libraries.
- **Robustness**: Enforces availability at runtime with professional error messages.
- **Dynamic Discovery**: Supports lazy plugin/form registries that respond to user-defined visibility settings.
- **Auditability**: Provides tools to scan the codebase for "leaky" imports.

## 1. Required Configuration (`_depdigest.py`)

Create a file named `_depdigest.py` in your package root. DepDigest uses the module name of the decorated function to find this file automatically.

```python
# MyLibrary/_depdigest.py

# Define all external dependencies
LIBRARIES = {
    "numpy": {"type": "hard", "pypi": "numpy"},
    "mdtraj": {"type": "soft", "pypi": "mdtraj"},
    "openmm.unit": {"type": "soft", "pypi": "openmm", "conda": "openmm"},
}

# Map sub-directories to their required library (for LazyRegistry)
MAPPING = {
    "mdtraj_Trajectory": "mdtraj",
    "openmm_Topology": "openmm.unit",
}

# Global visibility toggle
SHOW_ALL_CAPABILITIES = True

# Custom exception class (Recommended for professional APIs)
from .exceptions import MyLibraryNotFoundError

EXCEPTION_CLASS = MyLibraryNotFoundError
```

## 2. Core API for Developers

### 2.1 The `@dep_digest` Decorator
Resolved at runtime. It checks `is_installed(library_key)` before executing the function.
The optional `pypi` field is used for installation hints/messages.

```python
from depdigest import dep_digest


@dep_digest("mdtraj")
def to_mdtraj(item):
    import mdtraj  # Lazy import is MANDATORY

    ...
```

**Conditional Check**: Enforce the dependency only if a specific argument is passed.
```python
@dep_digest("openmm.unit", when={"to_form": "openmm.unit"})
def convert(item, to_form): ...
```

### 2.2 The `LazyRegistry`
Acts as a dictionary. It only imports a sub-module if its dependency (defined in `MAPPING`) is installed or if `SHOW_ALL_CAPABILITIES` is `True`.

```python
# MyLibrary/plugins/__init__.py
from depdigest import LazyRegistry

registry = LazyRegistry(
    package_prefix="MyLibrary.plugins",
    directory="/path/to/plugins",
    attr_name="plugin_name",  # Each plugin file must have a 'plugin_name' variable
)
```

Optional entry-point mode:

```python
registry = LazyRegistry(
    package_prefix="MyLibrary.plugins",
    directory="/unused",
    attr_name="plugin_name",
    discovery_mode="entry_points",
    entrypoint_group="MyLibrary.plugins",
)
```

## 3. Advanced Integration

### Declaration-based selective loading (from 0.14.0)

`DeclaredRegistry` is the opt-in provider capability requested in
`uibcdf/depdigest#34`, with adoption and scientific parity in `uibcdf/molsysmt#382`.
Public consumers require published DepDigest >=0.14.0; 0.13.0 does not provide
this API. Source experiments must identify an exact provider commit. Publication
is tracked separately in `uibcdf/depdigest#35`; consumers retain responsibility
for their own integration and dependency-floor change.

```python
from depdigest import DeclaredRegistry

formats = DeclaredRegistry(
    "my_pkg.formats",
    "/path/to/my_pkg/formats",
    declarations={"native": "native_form"},
    attr_name="format_name",
)
names = list(formats.keys())  # metadata; no implementation imports
native = formats["native"]  # only the requested plugin loads
```

The host owns canonical declarations, aliases, catalogue parsing and argument/
converter validation. DepDigest owns dependency filtering, imports, caches and
diagnostics. Keys/membership/iteration/length enumerate visible declarations,
including failed ones; `declared_keys()` includes hidden names and `loaded_keys()`
reports visible successful caches/overrides. Value-view iteration loads plugins.
Declarations preserve input order and reject duplicate identities/plugin keys.
Filesystem keys name immediate package directories and attributes must match;
entry points retain name fallback and reject duplicate requested names before load.

Undeclared plugins require explicit `discover()`, which visits sorted plugin keys,
preserves existing declarations/overrides and diagnoses/skips failures/collisions.
Assignment supplies a visible implementation directly. Deletion/clear do not load
or unload modules. Successful and failed requests are cached. `retry(key)` clears
one failure; `refresh()` clears failures/entry-point metadata but retains declarations
and cached implementations. Failed lookup raises `KeyError` chained from its cause.

Current configuration overrides apply to existing registries. Restricted soft
capabilities can hide cached entries; unrestricted missing soft capabilities emit
availability diagnostics on request before failure. Manual overrides win. Python
availability retains `is_installed`'s cache; clear it after installation and refresh
before retrying. Executables follow current PATH. Consumer imports and dependency
probes may have their own import effects. The bounded concurrent reader scope
is defined below. `LazyRegistry` remains available with its existing contract.
The complete contract is in `docs/content/user/declared-registry.md`.

#### Explicit adapter inspection (from 0.15.0, #36)

Current source accepts keyword-only `load_policy="adapter"` on `DeclaredRegistry`.
The default `"strict"` retains 0.14.0's soft dependency precheck. The explicit adapter
policy omits that precheck to inspect a requested importable Python implementation;
identity validation, failure provenance/caching, retry/refresh, mutation and explicit
discovery remain. Unknown policies raise `ValueError`. Both filesystem and entry-point
routes support it. `LazyRegistry` is unchanged.

Visibility still follows current configuration. Restricted mode hides an absent
soft engine, including cached adapters; all-capability mode can expose its adapter
metadata. Importability/load diagnostics do not prove engine availability or scientific
execution. Inventory remains actual availability, and hosts retain `dep_digest` or
`check_dependency` on execution-dependent operations. Real adapter/transitive imports
can still fail. No engine is installed or silently substituted.

This is **not published 0.14.0 behavior**. Public use requires admitted DepDigest
>=0.15.0, publicly admitted under #37. Release preparation alone is not admission.
A controlled source experiment must pin the implementation commit. MolSysMT #382
adoption/parity and MolSysSuite #115 coordination remain separate from provider
source/publication evidence.

#### Concurrent declared value requests (from 0.15.1, #39)

Overlapping declared value requests on one shared registry wait for initialization
and share its cached value or failure cause, with one initialization/diagnostic.
This covers strict/adapter policies and filesystem/entry-point routes. True
same-thread recursion still fails; independent nested requests work. Per-registry
serialization includes different keys and cached lookups, preserving initiating
request provenance and unrelated-plugin laziness.

Initialization is synchronous. Initializers must not wait for another thread
needing the same registry. Mutation, discovery, retry/refresh and configuration
changes require external exclusive coordination. Metadata/views do not promise
atomic multi-operation snapshots; arbitrary cyclic cross-registry/import/thread
interactions are outside this scope. The 0.15.1 synchronization change
applied only to declared registries. The 0.16.0 lazy scan is described
in the migration notes above.

Public adoption requires DepDigest >=0.15.1, publicly admitted under #39. Published 0.15.0
explicitly lacks synchronization. This admission remains separate from MolSysMT
#382 integration/scientific parity and MolSysSuite #115 coordination.

### 3.1 Manual Configuration Registration
Useful for testing or dynamic plugin systems where a root `_depdigest.py` is not feasible.

```python
from depdigest import register_package_config, DepConfig

register_package_config(
    "my_dynamic_pkg",
    DepConfig(
        libraries={"secret_lib": {"type": "soft", "pypi": "secret"}},
        exception_class=ValueError,
    ),
)
```

You can remove or scope these overrides:

```python
from depdigest import unregister_package_config, temporary_package_config

unregister_package_config("my_dynamic_pkg")

with temporary_package_config("my_dynamic_pkg", DepConfig(libraries={})):
    ...
```

### 3.2 User Introspection
Expose a function to let users know their environment's status:

```python
from depdigest import get_info


def dependency_info():
    return get_info("MyLibrary")
```

Machine-readable status is also available:

```python
payload = get_info("MyLibrary", format="dict")  # or format='json'
```

`dict/json` outputs follow schema `depdigest.get_info@1.0`.

### 3.3 Architecture Audit in CI
Use the audit command to detect top-level imports of soft dependencies:

From 0.15.2, correction #47/#48 distinguishes relative internal imports
(`from .vina import VinaBackend`) from absolute external imports (`import vina`).
The former are excluded from external-package findings; 0.15.1 predates this fix.
Published adoption requires DepDigest >=0.15.2, admitted to public Conda under #49
after exact-source and installed qualification. The release receipt is
`devguide/evidence/release_0.15.2_2026-11-05.json`; receiving consumers own their
version selection and integration checks.

```bash
depdigest audit --src-root MyLibrary --soft-deps mdtraj,openmm
```

The scanner includes module/class control flow (`if`, `try`, loops, `with`,
`match`) and retains original source lines. Function and async-function bodies
remain delayed. Simple guards using explicit, unrebound `typing.TYPE_CHECKING`
imports (including aliases and negation) exclude only their typing branch;
other conditions are scanned conservatively. Rebindings, attribute assignments
or wildcard imports disable that exemption. Compound guards are not evaluated.

The audit scans source syntax, not call graphs or module reachability. Requested
adapter modules may need a narrowly documented `--exempt-file` decision. Dynamic
imports are outside its scope, and syntax-error files retain their historical
empty result. Pair static checks with syntax checks and import regressions.
Existing JSON keys, `--allow-violations` and explicit exemptions are preserved.
Provider change and guide adoption are tracked in `uibcdf/depdigest#27` and
`uibcdf/molsyssuite#95`; a provider source change does not update installed
consumer versions or synchronized guide copies by itself.

## Required behavior (non-negotiable)

### Optional original engines

Guard the narrowest external backend and keep imports inside the guarded function.
Native implementations, persisted results, and web-service reachability are distinct
capabilities. A provider's absence must not silently switch the requested method.

Declare installation routes explicitly. `pypi: None` and `conda: None` disable their
respective routes. The default Conda name is the import root. Use `channel`
for the declared Conda channel. The 0.15.2 Python inventory infers a PyPI
name when omitted. Set `pypi` to the distribution name for consistent
runtime and inventory suggestions across versions.

Executable dependencies use a logical key with `kind: 'executable'`, optionally
`executable: 'command-or-path'`. Their checks use the current PATH and permissions,
not Python import discovery, and never run or install the engine. For example:

```python
LIBRARIES = {
    "pocketeer": {"type": "soft", "pypi": "pocketeer", "conda": None},
    "fpocket": {
        "type": "soft",
        "kind": "executable",
        "executable": "fpocket",
        "pypi": None,
        "conda": "fpocket",
        "channel": "conda-forge",
    },
}
```

`@dep_digest` and `LazyRegistry` use the same availability rules. Module keys remain
import names for `kind: 'python'` (the default); executable keys are capability names.
Availability does not certify transitive imports, versions, ABI, service state, or
scientific correctness. Preserve those failures at the consumer boundary and test
the adapter against a direct upstream run. Full adoption examples are in
`docs/content/user/optional-engines.md` in the DepDigest repository.

1.  **Lazy Imports**: Never import a soft dependency at the module top-level. Always inside the guarded function.
2.  **Package Identity**: Use the importable package name for Python keys in `LIBRARIES` (e.g., `'openmm.unit'`); executable entries use a capability key and declare `kind: 'executable'`.
3.  **Standardization**: Use `@dep_digest` even for internal utility functions that depend on optional tools.

## SMonitor Integration

The 0.16.0 source keeps first-use setup and leaves global logging and
warning capture off by default. SMonitor 0.19.0 and later preserve existing
application policy and support scoped capture. In a restrictive
`smonitor.diagnostic_scope()`, DepDigest checks permission before rendering
plugin exception text. Older providers retain their own initialization and
capture behavior. The application still receives the real exception cause
on declared lookup failure. Treat that cause as application data.

Neither `@dep_digest` nor `check_dependency` adds a frame to SMonitor's call
chain. Successful checks emit no dependency event. When a requested dependency
is missing, DepDigest attempts to emit `DEP-ERR-MISS-001` with `library`,
`caller` and `install_hint`, then raises the configured exception even if
emission fails. The decorator supplies the guarded function's name as
`caller`. Direct users of `check_dependency` can supply it explicitly.

To include the calling operation in the trace, decorate the application's
entry point with `@signal` and enable tracing in SMonitor.

```python
from depdigest import dep_digest
from smonitor import signal


@dep_digest("mdtraj")
def load_trajectory(path):
    import mdtraj

    return mdtraj.load(path)


@signal(tags=["trajectory"])
def count_frames(path):
    return load_trajectory(path).n_frames
```

With MDTraj missing, both calls report `load_trajectory` in `extra.caller`.
Calling `load_trajectory("sample.pdb")` directly from an uninstrumented
script leaves the chain empty. Calling `count_frames("sample.pdb")` with
tracing enabled includes `count_frames` in `context.chain`.

`LazyRegistry` instruments its scan with `@signal(tags=["loader"])`. Both
`LazyRegistry` and `DeclaredRegistry` can emit `DEBUG` events for plugin load
failures (`DEP-DBG-LOAD-001`) and successes (`DEP-DBG-LOAD-002`). A successful
load only confirms that the plugin loaded. The engine may still fail when run.

---
*Document created on February 6, 2026, as the authority for DepDigest integration.*
