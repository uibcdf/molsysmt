"""Distinguish absent MDTraj labels from present text across read routes."""

import pytest

import molsysmt as msm

md = pytest.importorskip("mdtraj")


def test_missing_serial_and_chain_id_are_never_stringified():
    top = md.Topology()
    for chain, serial in [(None, None), ("None", 0), ("A", 9)]:
        group = top.add_residue("LIG", top.add_chain(chain_id=chain))
        top.add_atom("C", md.element.carbon, group, serial=serial)
    questions = {
        "atom_id": ["9", None, "0", None],
        "chain_id": ["A", None, "None", None],
    }
    for item in (top, msm.convert(top, to_form="molsysmt.MolSys")):
        args = dict(element="atom", selection=[2, 0, 1, 0])
        for key, expected in questions.items():
            assert msm.get(item, **args, **{key: True}) == expected
        assert (
            msm.get(
                item, **args, **dict.fromkeys(questions, True), output_type="dictionary"
            )
            == questions
        )
