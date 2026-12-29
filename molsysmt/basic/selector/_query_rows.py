"""Apply the same identifier semantics to each native selection table."""

import inspect
import io
import tokenize

import numpy as np
import pandas as pd


def query_tokens(expression):
    return list(tokenize.generate_tokens(io.StringIO(expression).readline))


def column_names(tokens):
    """Find possible columns without treating literals or @variables as fields."""
    return {
        token.string
        for index, token in enumerate(tokens)
        if token.type == tokenize.NAME
        and not (index and tokens[index - 1].string == "@")
    }


def _variables(expression, tokens):
    names = {
        tokens[i + 1].string for i, token in enumerate(tokens) if token.string == "@"
    }
    if not names:
        return {}
    from molsysmt._private.smonitor import ArgumentError

    # Resolve @names in the caller as before, without changing the caller's arrays.
    result = {}
    frame = inspect.currentframe().f_back.f_back
    try:
        while names and frame is not None:
            for namespace in (frame.f_locals, frame.f_globals):
                for name in names.intersection(namespace):
                    value = namespace[name]
                    result[name] = (
                        list(value) if isinstance(value, np.ndarray) else value
                    )
                    names.remove(name)
            frame = frame.f_back
    finally:
        del frame
    if names:
        raise ArgumentError(
            argument="selection",
            value=expression,
            caller="molsysmt.basic.selector.molsysmt.select",
            message=f"The variable '@{min(names)}' was not found in the call stack.",
        )
    return result


def _labels(value):
    if isinstance(value, (int, np.integer)) and not isinstance(value, bool):
        return str(value)
    if isinstance(value, (list, tuple, range, set, pd.Series, pd.Index)):
        return [_labels(v) for v in value]
    return value


def _range_column(series):
    values = series.dropna().astype(str)
    if values.str.fullmatch(r"\s*-?\d+\s*").all():
        numeric = pd.to_numeric(series, errors="coerce")
        if numeric.notna().sum() == len(values):
            return numeric
    from smonitor.integrations import context_extra

    from molsysmt._private.smonitor import SelectionWarning, warn

    warn(
        f"Selection uses numeric comparison on '{series.name}', but values are not integer-like strings. "
        "Using string ordering.",
        SelectionWarning,
        extra=context_extra(
            caller="molsysmt.basic.selector.molsysmt.select",
            operation="select",
            extra={"requested_attribute": series.name},
        ),
    )
    return None


def query_rows(table, expression, *, tokens=None):
    """Match IDs by spelling. Use an independent numeric view only for ordering."""
    if "_id" not in expression and "@" not in expression:
        return table.query(expression, engine="python")

    if tokens is None:
        tokens = query_tokens(expression)
    local = _variables(expression, tokens)
    parts = [(t.type, t.string) for t in tokens]
    ranges = {}
    for i, token in enumerate(tokens):
        column = token.string
        if (
            token.type != tokenize.NAME
            or not column.endswith("_id")
            or column not in table
            or (i and tokens[i - 1].string == "@")
        ):
            continue
        op = tokens[i + 1].string
        j = i + 2
        if op == "not" and tokens[j].string == "in":
            op = "not in"
            j += 1
        if op in ("<", "<=", ">", ">="):
            if (
                tokens[j].string not in ("+", "-", "@")
                and tokens[j].type != tokenize.NUMBER
            ):
                continue
            if column not in ranges:
                ranges[column] = _range_column(table[column])
            if ranges[column] is not None:
                key = f"_msm_numeric_{column}"
                table[key] = ranges[column]
                parts[i] = (tokenize.NAME, key)
                continue
        elif op not in ("==", "!=", "in", "not in"):
            continue

        # Change only this operand. The same @variable may also select indices.
        sequence = tokens[j].string in ("[", "(")
        if sequence:
            j += 1
        while j < len(tokens):
            if tokens[j].string == "@":
                name = tokens[j + 1].string
                key = f"_msm_labels_{j}"
                while key in local:
                    key += "_"
                local[key] = _labels(local[name])
                parts[j + 1] = (tokenize.NAME, key)
                j += 2
            elif tokens[j].type == tokenize.STRING:
                j += 1
            else:
                start = j
                if tokens[j].string in ("+", "-"):
                    j += 1
                if tokens[j].type != tokenize.NUMBER:
                    break
                try:
                    integer = int("".join(t.string for t in tokens[start : j + 1]), 0)
                except ValueError:
                    break
                if j != start:
                    parts[start] = None
                parts[j] = (tokenize.STRING, repr(str(integer)))
                j += 1
            if not sequence or tokens[j].string != ",":
                break
            j += 1

    return table.query(
        tokenize.untokenize(p for p in parts if p is not None),
        engine="python",
        local_dict=local,
    )
