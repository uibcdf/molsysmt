"""Run the public standard-name examples without treating bare None as output."""

import doctest
import inspect
from unittest.mock import call, patch

from molsysmt.element.group import amino_acid


def test_standard_name_examples_execute_exactly_as_documented():
    example = doctest.DocTestParser().get_doctest(
        inspect.getdoc(amino_acid.get_standard_name),
        {},
        "native-standard-name",
        None,
        0,
    )
    with patch.object(
        amino_acid, "get_standard_name", wraps=amino_acid.get_standard_name
    ) as observed:
        result = doctest.DocTestRunner().run(example)
    assert result.failed == 0
    assert observed.call_args_list == [
        call("MSE"),
        call("SEP"),
        call("ALA"),
        call("HOH"),
        call("GLH", naming_scheme="amber"),
        call("GLH", naming_scheme="legacy"),
        call("CYX", naming_scheme="ccd"),
    ]
    assert [case.want.strip() for case in example.examples if case.want] == [
        "'MET'",
        "'SER'",
        "None",
        "None",
        "'GLU'",
        "'GLN'",
        "None",
    ]
