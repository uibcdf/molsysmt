import ast

import pytest

from devtools.scripts.validate_public_api_stability import (
    compare_signatures,
    extract_function_signatures,
    is_waiver_matched,
)


@pytest.mark.parametrize(
    "parameters, accepted",
    [
        ("item, skip=False, *, indices='all'", True),
        ("item, skip=False, *, indices", False),
        ("item, skip=False, *, indices=None", False),
        ("item, skip=False, *, indices='all', extra=False", False),
        ("item, skip=False, indices='all'", False),
        ("item, skip=True, *, indices='all'", False),
        ("skip=False, *, indices='all'", False),
        (None, False),
    ],
)
def test_review_only_accepts_the_named_keyword_addition(parameters, accepted):
    def signature(args):
        tree = ast.parse(f"def convert({args}): pass")
        return extract_function_signatures(tree)["convert"]

    review = {
        "reason": "Check the requested rows.",
        "added_keyword_only": {"indices": "all"},
    }
    matched, _ = is_waiver_matched(
        "adapter.py",
        "convert",
        {"adapter.py:convert": review},
        old_sig=signature("item, skip=False"),
        new_sig=signature(parameters) if parameters is not None else None,
    )
    assert matched is accepted


@pytest.mark.parametrize(
    "args, accepted",
    [
        ("*, limit=1, report=False, syntax='MolSysMT'", True),
        ("*, limit=1, syntax='MolSysMT', report=False", False),
        ("*, report=False, limit=1, syntax='MolSysMT'", False),
        ("*, limit=1, report=True, syntax='MolSysMT'", False),
    ],
)
def test_keyword_extension_must_follow_the_reviewed_anchor(args, accepted):
    def signature(parameters):
        return extract_function_signatures(ast.parse(f"def read({parameters}): pass"))[
            "read"
        ]

    review = {
        "reason": "Keep reporting options together.",
        "after_keyword_only": "limit",
        "added_keyword_only": {"report": False},
    }
    matched, _ = is_waiver_matched(
        "adapter.py",
        "read",
        {"adapter.py:read": review},
        old_sig=signature("*, limit=1, syntax='MolSysMT'"),
        new_sig=signature(args),
    )
    assert matched is accepted


def test_failure_count_excludes_information_about_waived_changes(monkeypatch, capsys):
    import sys

    from devtools.scripts import validate_public_api_stability as guard

    monkeypatch.setattr(sys, "argv", ["signature-guard"])
    monkeypatch.setattr(
        guard,
        "validate_api_stability",
        lambda **kwargs: (1, ["broken call", "Note: 2 waivers"]),
    )
    with pytest.raises(SystemExit) as stopped:
        guard.main()
    assert stopped.value.code == 1
    output = capsys.readouterr().out
    assert "1 violation(s)" in output and "Note: 2 waivers" in output


def test_compare_signatures_detects_parameter_inserted_in_middle():
    old_sig = {
        "pos_args": ["a", "c"],
        "pos_defaults": {},
        "kwonly_args": [],
        "kwonly_defaults": {},
        "vararg": None,
        "kwarg": None,
    }
    new_sig = {
        "pos_args": ["a", "b", "c"],
        "pos_defaults": {},
        "kwonly_args": [],
        "kwonly_defaults": {},
        "vararg": None,
        "kwarg": None,
    }
    diffs = compare_signatures(old_sig, new_sig, "dummy_fn")
    assert any("Positional parameters altered" in d for d in diffs)


def test_compare_signatures_detects_default_list_to_tuple():
    old_sig = {
        "pos_args": ["forcefield"],
        "pos_defaults": {"forcefield": "['AMBER99SB-ILDN', 'TIP3P']"},
        "kwonly_args": [],
        "kwonly_defaults": {},
        "vararg": None,
        "kwarg": None,
    }
    new_sig = {
        "pos_args": ["forcefield"],
        "pos_defaults": {"forcefield": "('AMBER99SB-ILDN', 'TIP3P')"},
        "kwonly_args": [],
        "kwonly_defaults": {},
        "vararg": None,
        "kwarg": None,
    }
    diffs = compare_signatures(old_sig, new_sig, "dummy_fn")
    assert any("Default value changed for 'forcefield'" in d for d in diffs)


def test_compare_signatures_detects_parameter_added_at_end():
    old_sig = {
        "pos_args": ["a", "b"],
        "pos_defaults": {},
        "kwonly_args": [],
        "kwonly_defaults": {},
        "vararg": None,
        "kwarg": None,
    }
    new_sig = {
        "pos_args": ["a", "b", "c"],
        "pos_defaults": {},
        "kwonly_args": [],
        "kwonly_defaults": {},
        "vararg": None,
        "kwarg": None,
    }
    diffs = compare_signatures(old_sig, new_sig, "dummy_fn")
    assert any("Added positional parameter(s)" in d for d in diffs)


def test_compare_signatures_detects_parameter_dropped():
    old_sig = {
        "pos_args": ["a", "b"],
        "pos_defaults": {},
        "kwonly_args": [],
        "kwonly_defaults": {},
        "vararg": None,
        "kwarg": None,
    }
    new_sig = {
        "pos_args": ["a"],
        "pos_defaults": {},
        "kwonly_args": [],
        "kwonly_defaults": {},
        "vararg": None,
        "kwarg": None,
    }
    diffs = compare_signatures(old_sig, new_sig, "dummy_fn")
    assert any("Dropped positional parameter 'b'" in d for d in diffs)


def test_compare_signatures_detects_order_swap():
    old_sig = {
        "pos_args": ["a", "b"],
        "pos_defaults": {},
        "kwonly_args": [],
        "kwonly_defaults": {},
        "vararg": None,
        "kwarg": None,
    }
    new_sig = {
        "pos_args": ["b", "a"],
        "pos_defaults": {},
        "kwonly_args": [],
        "kwonly_defaults": {},
        "vararg": None,
        "kwarg": None,
    }
    diffs = compare_signatures(old_sig, new_sig, "dummy_fn")
    assert any("Positional parameters altered" in d for d in diffs)


def test_compare_signatures_identical_passes():
    sig = {
        "pos_args": ["a", "b"],
        "pos_defaults": {"b": "None"},
        "kwonly_args": ["c"],
        "kwonly_defaults": {"c": "True"},
        "vararg": None,
        "kwarg": None,
    }
    diffs = compare_signatures(sig, sig, "dummy_fn")
    assert diffs == []


def test_public_signatures_exclude_local_closures_and_qualify_class_methods():
    import ast

    from devtools.scripts.validate_public_api_stability import (
        extract_function_signatures,
    )

    source = """
def calculate(source):
    def table(frame):
        return frame
    class Local:
        def copy(self, value):
            return value
    return source
class First:
    def copy(self, value=None):
        return value
class Second:
    def copy(self, count):
        return count
class _Private:
    def helper(self):
        pass
if True:
    def conditional_public(value):
        pass
"""
    signatures = extract_function_signatures(ast.parse(source))
    assert set(signatures) == {
        "calculate",
        "First.copy",
        "Second.copy",
        "conditional_public",
    }
    assert signatures["First.copy"]["pos_defaults"] == {"value": "None"}
    assert signatures["Second.copy"]["pos_args"] == ["self", "count"]


def test_private_refactor_passes_but_public_parameter_removal_fails(
    tmp_path, monkeypatch
):
    from devtools.scripts import validate_public_api_stability as guard

    private = tmp_path / "molsysmt/_private/charges.py"
    public = tmp_path / "molsysmt/physchem/charges.py"
    private.parent.mkdir(parents=True)
    public.parent.mkdir(parents=True)
    private.write_text("def changed_private_helper(): pass\n")
    public.write_text("def calculate(source): return source\n")
    monkeypatch.setattr(
        guard, "get_changed_python_files", lambda *args: [private, public]
    )
    old = "def calculate(source):\n    def table(frame): return frame\n    return source\n"
    monkeypatch.setattr(guard, "get_git_file_content", lambda *args: old)
    assert guard.validate_api_stability(repo_root=tmp_path)[0] == 0
    public.write_text("def calculate(): return None\n")
    status, messages = guard.validate_api_stability(repo_root=tmp_path)
    assert status == 1
    assert any(
        "Dropped positional parameter 'source'" in message for message in messages
    )
    assert not any(
        "charges.py: Public function 'table'" in message for message in messages
    )


def test_private_module_is_not_frozen_and_public_method_remains_protected(
    tmp_path, monkeypatch
):
    from devtools.scripts import validate_public_api_stability as guard

    private = tmp_path / "molsysmt/topology/_chemical_graph.py"
    public = tmp_path / "molsysmt/native/molsys.py"
    private.parent.mkdir(parents=True)
    public.parent.mkdir(parents=True)
    private.write_text("def renamed_internal(): pass\n")
    public.write_text("class MolSys:\n    def copy(self): pass\n")
    monkeypatch.setattr(
        guard, "get_changed_python_files", lambda *args: [private, public]
    )
    monkeypatch.setattr(
        guard,
        "get_git_file_content",
        lambda ref, path: (
            "def old_helper(value): pass\n"
            if path.endswith("_chemical_graph.py")
            else "class MolSys:\n    def copy(self, value): pass\n"
        ),
    )
    status, messages = guard.validate_api_stability(repo_root=tmp_path)
    assert status == 1
    assert all("_chemical_graph" not in message for message in messages)
    assert any(
        "MolSys.copy" in message and "Dropped positional" in message
        for message in messages
    )


def test_builder_getter_is_checked_at_its_public_adapter(monkeypatch):
    from pathlib import Path

    from devtools.scripts import validate_public_api_stability as guard
    from molsysmt.form.molsysmt_MolSysBuilder import (
        get_topological_attributes as adapter,
    )

    path = Path(adapter.__file__).resolve()
    root = path.parents[3]
    monkeypatch.setattr(guard, "get_changed_python_files", lambda *_: [path])
    monkeypatch.setattr(
        guard,
        "get_git_file_content",
        lambda *_: (
            "def get_atom_name_from_atom(item, indices='all', skip_digestion=False): pass"
        ),
    )
    assert guard.validate_api_stability(repo_root=root)[0] == 0
    monkeypatch.delattr(adapter, "get_atom_name_from_atom")
    status, messages = guard.validate_api_stability(repo_root=root)
    assert status == 1
    assert "get_atom_name_from_atom" in messages[0]


def test_delegated_getter_must_still_be_exported_with_its_original_signature(
    monkeypatch,
):
    from pathlib import Path

    from devtools.scripts.validate_public_api_stability import _delegated_getters
    from molsysmt.form.string_pdb_id import get_structural_attributes as adapter

    path = Path(adapter.__file__)
    relative = adapter.__name__.replace(".", "/") + ".py"
    name = "get_coordinates_from_atom"
    before = extract_function_signatures(
        ast.parse(
            f"def {name}(item, indices='all', structure_indices='all', skip_digestion=False): pass"
        )
    )[name]
    assert not compare_signatures(
        before, _delegated_getters(path, relative, {name})[name], name
    )

    def get_coordinates_from_atom(item, indices="all", skip_digestion=False):
        return []

    get_coordinates_from_atom.__module__ = adapter.__name__
    monkeypatch.setattr(adapter, name, get_coordinates_from_atom)
    assert compare_signatures(
        before, _delegated_getters(path, relative, {name})[name], name
    )
    monkeypatch.setattr(adapter, "__all__", [])
    assert not _delegated_getters(path, relative, {name})
    with pytest.raises(RuntimeError, match="outside the checkout"):
        _delegated_getters(path.with_suffix(".other"), relative, {name})
