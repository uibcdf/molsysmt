"""Exercise the published graph access and complementary CHARMM examples."""

import re
from pathlib import Path

import pytest


@pytest.mark.parametrize(
    "label, provider",
    [
        ("parsed-top", "parmed"),
        ("top-inventory", "parmed"),
        ("mdcrd-layout", "numpy"),
        ("charmm-psf-crd", "openmm"),
        ("graph-labels", "networkx"),
        ("rdkit-conformers", "rdkit.Chem"),
    ],
)
def test_coordinate_recipe(label, provider):
    pytest.importorskip(provider)
    if label == "parsed-top":
        pytest.importorskip("openmm")
    page = (
        Path(__file__).parents[2]
        / "docs/content/user/cookbook/delivering_coordinates.md"
    )
    section = (
        page.read_text().split(f"(cookbook-{label})=", 1)[1].split("\n(cookbook-", 1)[0]
    )
    (example,) = re.findall(r"```python\n(.*?)\n```", section, re.S)
    namespace = {}
    exec(compile(example, str(page), "exec"), namespace)
    assert "molsys" in namespace
