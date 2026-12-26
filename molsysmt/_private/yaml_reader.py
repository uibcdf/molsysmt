"""Recognize native YAML and reuse the decoded document during one operation."""

from os import PathLike
from pathlib import Path

from .query_readers import read_input

_SUFFIXES = (".yaml", ".yml")


def _load_yaml(item):
    import yaml

    with open(item, encoding="utf-8") as stream:
        return yaml.safe_load(stream)


def read_document(item):
    return read_input(item, _load_yaml)


def is_yaml_document(item, kind):
    """Detect native documents from their format and kind fields."""
    if not isinstance(item, (str, PathLike)) or not str(item).endswith(_SUFFIXES):
        return False
    if not Path(item).is_file():
        return False
    try:
        data = read_document(item)
    except (ImportError, OSError, UnicodeError, ValueError):
        return False
    except Exception as error:
        from yaml import YAMLError

        if isinstance(error, YAMLError):
            return False
        raise
    return (
        isinstance(data, dict)
        and data.get("format") == "molsysmt"
        and data.get("kind") == kind
    )
