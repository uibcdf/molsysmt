"""What is known about the forms without importing any of them.

Every `molsysmt/form/<plugin>/` directory declares its identity in a `form.json`: the form
name, the category, the file extension, and -- for forms that hold an instance of a class
-- the `(top-level module, class name)` an item of that form has.

Reading those declarations costs one `os.scandir` and 89 small reads, about 2 ms, once per
process. Learning the same facts by importing the plugins costs about 3.9 s and pulls in
every third-party library MolSysMT can talk to, which is what used to happen the first
time anything asked a question about forms.

The class key is compared as **strings**, so recognising an `openmm.Topology` never
imports OpenMM. Only acting on it does.

`devtools/scripts/generate_form_declarations.py` writes the declarations, and
`tests/test_form_plugin_conventions.py` fails if one stops matching its module.
"""

import json
import os
from functools import lru_cache

_catalogue = None


def _load():
    """Read every declaration. Called once; the result is held for the process."""

    global _catalogue

    if _catalogue is not None:
        return _catalogue

    root = os.path.dirname(os.path.abspath(__file__))
    by_form = {}
    with os.scandir(root) as entries:
        # Ambiguous strings such as bare CCC must resolve in the same order
        # on every filesystem and in every checkout.
        for entry in sorted(entries, key=lambda entry: entry.name):
            if not entry.is_dir() or entry.name == "__pycache__":
                continue
            try:
                with open(os.path.join(entry.path, "form.json")) as handler:
                    declaration = json.load(handler)
            except FileNotFoundError:
                continue
            declaration["plugin"] = entry.name
            by_form[declaration["form_name"]] = declaration

    forms_lowercase = {name.lower(): name for name in by_form}
    class_index = {}
    extension_index = {}
    for name, declaration in by_form.items():
        keys = declaration.get("item_class_keys")
        if keys is None and declaration.get("item_class_key") is not None:
            keys = [declaration["item_class_key"]]
        if keys:
            for key in keys:
                if key is not None:
                    class_index[(key[0], key[1])] = name
        if "extension" in declaration:
            extensions = (
                declaration["extension"],
                *declaration.get("extension_aliases", ()),
            )
            for extension in extensions:
                owner = extension_index.setdefault(extension.lower(), name)
                if owner != name:
                    raise ValueError(
                        f"File extension {extension!r} belongs to both {owner} and {name}."
                    )

    _catalogue = {
        "by_form": by_form,
        "forms_lowercase": forms_lowercase,
        "class_index": class_index,
        "extension_index": extension_index,
        "extension_suffixes": tuple(sorted(extension_index, key=len, reverse=True)),
        "string_prefixes": tuple(
            sorted(
                (name.removeprefix("string:") + ":", name)
                for name, declaration in by_form.items()
                if declaration["form_type"] == "string"
            )
        ),
    }
    return _catalogue


def form_names():
    """
    Every declared form name.
    """

    return tuple(_load()["by_form"])


def forms_lowercase():
    """
    Lowercased visible form name -> the canonical spelling, including registrations.
    """

    from molsysmt.form import _dict_modules

    return {name.lower(): name for name in _dict_modules}


def form_type(form_name):
    """
    `'file'`, `'string'` or `'class'`, or None for an unknown form.

    Parameters
    ----------
    form_name : object
        Canonical form name whose category is being requested.
    """

    declaration = _load()["by_form"].get(form_name)
    if declaration is not None:
        return declaration["form_type"]
    module = module_of(form_name)
    return None if module is None else module.form_type


def plugin_of(form_name):
    """
    The subpackage implementing a form, or None when it is not declared.

    Parameters
    ----------
    form_name : object
        Canonical form name whose implementing package is being requested.
    """

    declaration = _load()["by_form"].get(form_name)
    return None if declaration is None else declaration["plugin"]


def form_of_class(item):
    """
    The form whose items are instances of this item's class, or None.

    Walks the item's own class and its bases, so a subclass of a supported class is
    recognised as the form it specialises. No import happens: the comparison is between
    the strings a class carries and the strings a form declared.

    Parameters
    ----------
    item : molecular system
        Argument item.
    """

    index = _load()["class_index"]
    for klass in type(item).__mro__:
        module = klass.__module__
        form = index.get((module.split(".", 1)[0], klass.__name__))
        if form is not None:
            return form
    return None


def form_of_extension(name):
    """
    The file form a path names, or None.

    Longest extension first, so `1l2y.bcif.gz` is a `file:bcif.gz` and not a `file:gz`.
    Molecular text is rejected before suffix inspection, and only extension-sized slices
    are copied. Consequently, auxiliary memory does not grow with an in-memory molecular
    payload or a long path.

    Parameters
    ----------
    name : object
        Argument name.
    """

    index = _load()["extension_index"]
    if "\n" in name or "\r" in name:
        return None

    for extension in _load()["extension_suffixes"]:
        suffix_length = len(extension) + 1
        if len(name) < suffix_length:
            continue
        suffix = name[-suffix_length:]
        if suffix[0] == "." and suffix[1:].lower() == extension:
            return index[extension]
    return None


def _form_of_prefix(item):
    """Return a declared string-prefix candidate without parsing or copying payloads.

    The caller must still confirm the candidate with its actual form detector.
    """
    for prefix, form in _load()["string_prefixes"]:
        if item.startswith(prefix):
            return form
    return None


def module_of(form_name):
    """
    Import and return the plugin implementing a form. Only that one.

    Delegate loading, visibility, overrides and cache ownership to DepDigest.
    The host catalogue supplies declarations; it does not keep a competing cache.

    Parameters
    ----------
    form_name : object
        Canonical visible form name whose adapter is being requested.
    """

    from molsysmt.form import _dict_modules

    if form_name not in _dict_modules:
        return None
    return _dict_modules[form_name]


@lru_cache(maxsize=None)
def forms_of_type(*form_types):
    """The declared forms of the given categories, in catalogue order. No imports.

    Cached: the sweep that falls back on this asks for the same categories every time, and
    the catalogue does not change while the process runs.
    """

    return tuple(
        name
        for name, declaration in _load()["by_form"].items()
        if declaration["form_type"] in form_types
    )
