"""Shared defaults for routed Studio panel tests."""

import pytest


@pytest.fixture
def analysis_module():
    return "structure"
