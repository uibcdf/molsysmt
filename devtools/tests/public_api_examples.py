"""Opt-in execution of the registered API examples with their optional providers.

Run this file explicitly with pytest. Each example starts with an empty namespace
and its own working directory, as it would when copied into a new Python session.
"""

import doctest
import inspect
import sys

import pytest

from devtools.scripts.validate_docstrings import registered_functions


@pytest.mark.parametrize(
    "function,symbol",
    [pytest.param(fn, name, id=name) for fn, name in registered_functions().items()],
)
def test_public_example(function, symbol, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    example = doctest.DocTestParser().get_doctest(
        inspect.getdoc(function),
        {},
        symbol,
        inspect.getfile(inspect.unwrap(function)),
        0,
    )
    # Some examples demonstrate rejection at the public validation boundary.
    # Decorators share code objects, so also identify the bound closure.
    code = function.__code__
    bindings = inspect.getclosurevars(function).nonlocals
    previous = sys.getprofile()
    called = False

    def observe(frame, event, arg):
        nonlocal called
        if (
            event == "call"
            and frame.f_code is code
            and all(frame.f_locals[k] is v for k, v in bindings.items())
        ):
            called = True
            sys.setprofile(previous)
        if previous is not None:
            previous(frame, event, arg)

    try:
        sys.setprofile(observe)
        result = doctest.DocTestRunner(optionflags=doctest.FAIL_FAST).run(example)
    finally:
        sys.setprofile(previous)
    assert result.attempted and not result.failed
    assert called, f"No example called {symbol}"
