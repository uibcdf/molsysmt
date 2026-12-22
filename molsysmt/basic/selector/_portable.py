"""Parsing and rendering the common atom-selection expression profile."""

import ast
import re
from dataclasses import dataclass

_KEYWORDS = {"name": "atom_name", "resname": "group_name", "index": "atom_index"}
_NATIVE_FIELDS = {value: key for key, value in _KEYWORDS.items()}
_LABEL = re.compile(r"[0-9]*[A-Z][A-Z0-9_]*")
_BARE_MDTRAJ_LABEL = re.compile(r"[A-Z][A-Z0-9]*")
_EXTERNAL_TOKEN = re.compile(r"==|!=|[()=!]|[^\s()=!]+")
_INDEX = re.compile(r"[0-9]+")
MAX_PORTABLE_INDEX = 2**31 - 1


def _precedence(syntax):
    return {"or": 1, "and": 1 if syntax == "MDAnalysis" else 2, "not": 3}


@dataclass(frozen=True)
class _Membership:
    field: str
    values: tuple[str | int, ...]


@dataclass(frozen=True)
class _Logic:
    operator: str
    operands: tuple["_Expression", ...]


_Expression = _Membership | _Logic | bool


def _membership(field, values):
    if field == "atom_index":
        if any(
            type(value) is not int or not 0 <= value <= MAX_PORTABLE_INDEX
            for value in values
        ):
            raise ValueError(
                "Atom indices must be non-negative integers within the signed 32-bit range."
            )
    elif any(
        not isinstance(value, str) or not _LABEL.fullmatch(value) for value in values
    ):
        raise ValueError(
            f"{field} requires exact uppercase labels containing a letter in the portable profile."
        )
    return _Membership(field, tuple(values))


def _native_expression(node):
    if isinstance(node, ast.BoolOp):
        operator = "and" if isinstance(node.op, ast.And) else "or"
        return _Logic(
            operator, tuple(_native_expression(operand) for operand in node.values)
        )
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
        return _Logic("not", (_native_expression(node.operand),))
    if (
        not isinstance(node, ast.Compare)
        or len(node.ops) != 1
        or not isinstance(node.left, ast.Name)
    ):
        raise ValueError(
            "Expected a literal comparison, membership predicate or Boolean expression."
        )

    field = node.left.id
    if field not in _NATIVE_FIELDS:
        raise ValueError(f"The predicate {field!r} is outside the portable profile.")
    operator = node.ops[0]
    value = node.comparators[0]
    if isinstance(operator, (ast.Eq, ast.NotEq)) and isinstance(value, ast.Constant):
        values = (value.value,)
    elif isinstance(operator, (ast.In, ast.NotIn)) and isinstance(
        value, (ast.List, ast.Tuple)
    ):
        if any(not isinstance(item, ast.Constant) for item in value.elts):
            raise ValueError("Membership lists must contain only literal values.")
        values = tuple(item.value for item in value.elts)
    else:
        raise ValueError(
            f"The comparison for {field!r} has no portable representation."
        )
    predicate = _membership(field, values)
    return (
        _Logic("not", (predicate,))
        if isinstance(operator, (ast.NotEq, ast.NotIn))
        else predicate
    )


class _ExternalParser:
    def __init__(self, selection, syntax):
        self.syntax = syntax
        self.tokens = iter(_EXTERNAL_TOKEN.findall(selection))
        self.current = next(self.tokens, None)
        self.precedence = _precedence(syntax)

    def _take(self):
        token = self.current
        self.current = next(self.tokens, None)
        return token

    def parse(self):
        result = self._expression()
        if self.current is not None:
            raise ValueError(
                f"Unexpected token {self.current!r} in the portable query."
            )
        return result

    def _expression(self, minimum=1):
        operands = [self._operand()]
        previous = None
        while (
            self.current in ("and", "or") and self.precedence[self.current] >= minimum
        ):
            operator = self._take()
            right = self._expression(self.precedence[operator] + 1)
            if previous is not None and previous != operator:
                operands = [_Logic(previous, tuple(operands))]
            operands.append(right)
            previous = operator
        return operands[0] if previous is None else _Logic(previous, tuple(operands))

    def _operand(self, negated=False):
        token = self._take()
        if token == "(":
            result = self._expression()
            if self._take() != ")":
                raise ValueError("A closing parenthesis is required.")
            return result
        if token == "not":
            return _Logic("not", (self._operand(negated=True),))
        if token == "all":
            return True
        if token == "none" and self.syntax != "MDAnalysis":
            return False
        if token not in _KEYWORDS:
            raise ValueError(
                f"The predicate {token!r} is outside the portable profile."
            )

        operator = None
        if self.current in ("==", "!=") and self.syntax == "MDTraj":
            if negated:
                raise ValueError(
                    "Parenthesize an MDTraj comparison before applying 'not'."
                )
            operator = self._take()
        values = []
        while self.current not in (None, "(", ")", "and", "or"):
            literal = self._take()
            if token == "index":
                if not _INDEX.fullmatch(literal):
                    raise ValueError(
                        f"{literal!r} is not a portable atom-index literal."
                    )
                values.append(int(literal))
            elif self.syntax == "MDTraj":
                if (
                    len(literal) > 2
                    and literal[0] == literal[-1]
                    and literal[0] in "\"'"
                ):
                    values.append(literal[1:-1])
                elif _BARE_MDTRAJ_LABEL.fullmatch(literal):
                    values.append(literal)
                else:
                    raise ValueError(
                        f"{literal!r} is not an exact MDTraj label in the portable profile."
                    )
            else:
                values.append(literal)
        if not values or (operator is not None and len(values) != 1):
            raise ValueError(
                f"The portable {token!r} predicate requires literal values."
            )

        predicate = _membership(_KEYWORDS[token], values)
        return _Logic("not", (predicate,)) if operator == "!=" else predicate


def parse_expression(selection, syntax):
    if syntax == "MolSysMT":
        if selection in ("all", "All", "ALL"):
            return True
        return _native_expression(ast.parse(selection, mode="eval").body)
    return _ExternalParser(selection, syntax).parse()


def render_expression(expression, syntax, parent=None, right=False):
    if isinstance(expression, _Logic):
        operator = expression.operator
        if operator == "not":
            result = "not " + render_expression(
                expression.operands[0], syntax, operator
            )
        else:
            parts = (
                render_expression(operand, syntax, operator, right=position > 0)
                for position, operand in enumerate(expression.operands)
            )
            result = f" {operator} ".join(parts)
        if parent is not None and operator != parent:
            precedences = _precedence(syntax)
            if precedences[operator] < precedences[parent] or (
                right and precedences[operator] == precedences[parent]
            ):
                return f"({result})"
        return result
    if expression is True:
        return "atom_index not in []" if syntax == "MolSysMT" else "all"
    if expression is False or not expression.values:
        return {
            "MolSysMT": "atom_index in []",
            "MDTraj": "none",
            "MDAnalysis": "not (all)",
            "VMD": "none",
        }[syntax]
    if syntax == "MolSysMT":
        if len(expression.values) == 1:
            return f"{expression.field} == {expression.values[0]!r}"
        return f"{expression.field} in {list(expression.values)!r}"
    values = expression.values
    if syntax == "MDTraj" and expression.field != "atom_index":
        values = tuple(
            value if _BARE_MDTRAJ_LABEL.fullmatch(value) else repr(value)
            for value in values
        )
    return _NATIVE_FIELDS[expression.field] + " " + " ".join(map(str, values))
