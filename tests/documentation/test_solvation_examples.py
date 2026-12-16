"""Execute Module 25 solvation calls on a local solute with no assigned charge."""

import ast
import json
from pathlib import Path

import pytest

import molsysmt as msm

COURSE = Path(__file__).resolve().parents[2] / "docs/content/course"


@pytest.mark.parametrize(
    "domain,variable,cation,concentrations",
    [
        ("Alzheimer", "complex_sys", "NA", [0, 0.15]),
        ("Enzyme", "system", "NA", [0, 0.10]),
        ("Antiviral", "molsys", "NA", [0.15]),
        ("Biophysics", "molsys", "K", [0.30]),
    ],
)
def test_course_salt_pairs_do_not_assume_neutralization(
    domain, variable, cation, concentrations
):
    lesson = COURSE / f"Path_{domain}/25_Solvation_Engineering.ipynb"
    calls = []
    for cell in json.loads(lesson.read_text())["cells"]:
        if cell["cell_type"] == "code":
            code = ast.parse("".join(cell["source"]))
            calls.extend(
                node
                for node in ast.walk(code)
                if isinstance(node, ast.Call)
                and ast.unparse(node.func) == "msm.build.solvate"
            )
    solute = msm.build.build_peptide("AlaValPro", engine="MolSysMT")
    for call, concentration in zip(calls, concentrations, strict=True):
        output = eval(
            compile(ast.Expression(call), str(lesson), "eval"),
            {"msm": msm, variable: solute},
        )
        report = output.chemical_states._states[0]._preparation_history[-1]["report"]
        assert report["solvation"]["charge_source"] == "not_required"
        assert report["requested"]["ionic_strength_molar"] == pytest.approx(
            concentration
        )
        assert report["charge"]["total_elementary_charge"] is None
        ions = list(
            msm.get(
                output, element="group", selection='group_type=="ion"', group_name=True
            )
        )
        pairs = report["added"]["salt_pairs"]
        waters_before_replacement = msm.get(output, n_waters=True) + len(ions)
        assert pairs == int(waters_before_replacement * concentration / 55.4 + 0.5)
        assert (pairs > 0) == (concentration > 0)
        assert ions.count(cation) == ions.count("CL") == pairs
        assert len(ions) == 2 * pairs
