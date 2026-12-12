"""Two waters with sparse PDB serials, explicit connectivity and three models."""

import numpy as np

import molsysmt as msm
from molsysmt.form import _dict_modules, load_converter

ATOMS = [5, 3, 4, 5]
LAST = np.array([[0.900, 0.200, 0.010], [0.995, 0.200, 0.010], [0.876, 0.292, 0.010]])


def waters(tmp_path, *, changed=False):
    path = tmp_path / "waters.pdb"
    text = "CRYST1   20.000   30.000   40.000  90.00  90.00  90.00 P 1           1\n"
    for k in range(3):
        text += f"MODEL     {k + 7:4d}\n"
        for i in range(2):
            for j, (name, x, y) in enumerate(
                [("O", 0, 0), ("H1", 0.95, 0), ("H2", -0.24, 0.92)]
            ):
                text += (
                    f"HETATM{10 + 10 * i + j:5d} {(' ' + name):4s} HOH A{7 + i:4d}    "
                    f"{x + 5 * i + 2 * k:8.3f}{y + k:8.3f}{0.1 * i:8.3f}  1.00  0.00"
                    f"          {name[0]:>2s}  \n"
                )
        text += "ENDMDL\n"
    text += "CONECT   10   11   12\nCONECT   20   21   22\nEND\n"
    path.write_text(text)
    if changed:
        before, after = text.rsplit("MODEL", 1)
        path.write_text(before + "MODEL" + after.replace("HETATM   20", "HETATM   42"))
    return path


def convert(
    source, item, target, public, *, atoms="all", rows="all", filename=None, **kwargs
):
    if public:
        return msm.convert(
            item,
            to_form=str(filename) if filename else target,
            selection=atoms,
            structure_indices=rows,
            **kwargs,
        )
    module = _dict_modules[source]
    adapter = load_converter(module, module._convert_to[target])
    if filename is not None:
        kwargs["output_filename"] = str(filename)
    return adapter(item, atom_indices=atoms, structure_indices=rows, **kwargs)
