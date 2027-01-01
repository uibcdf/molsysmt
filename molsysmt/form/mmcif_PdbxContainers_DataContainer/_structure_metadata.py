"""Reading cell and assembly metadata from mmCIF category tables."""

import re

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import FormatError


def read_cell(item):
    """Build the periodic box from crystallographic cell measurements."""
    check_if_cell = True
    if item.exists("exptl"):
        if "NMR" in item.getObj("exptl").getValue("method"):
            check_if_cell = False

    if item.exists("cell") and check_if_cell:
        from molsysmt.pbc import get_box_from_lengths_and_angles

        index_att = {
            jj: ii for ii, jj in enumerate(item.getObj("cell").getAttributeList())
        }

        cell_data = item.getObj("cell").data[0]

        cell_lengths = np.empty([1, 3], dtype="float64")
        cell_angles = np.empty([1, 3], dtype="float64")

        cell_lengths[0, 0] = cell_data[index_att["length_a"]]
        cell_lengths[0, 1] = cell_data[index_att["length_b"]]
        cell_lengths[0, 2] = cell_data[index_att["length_c"]]

        cell_angles[0, 0] = cell_data[index_att["angle_alpha"]]
        cell_angles[0, 1] = cell_data[index_att["angle_beta"]]
        cell_angles[0, 2] = cell_data[index_att["angle_gamma"]]

        cell_lengths = puw.quantity(cell_lengths, "angstroms")
        cell_angles = puw.quantity(cell_angles, "degrees")

        box = get_box_from_lengths_and_angles(
            cell_lengths, cell_angles, skip_digestion=True
        )
        box = puw.standardize(box)

    else:
        box = None
    return box


_CALLER = "molsysmt.form.mmcif_PdbxContainers_DataContainer.to_molsysmt_MolSys"


def _operations(expression, operators, assembly_id):
    """Resolve one list or two factors without ignoring unparsed text."""
    expression = str(expression).strip()

    def invalid():
        raise FormatError(
            reason=f"Invalid operation expression {expression!r} for assembly {assembly_id!r}.",
            caller=_CALLER,
        )

    factors = re.fullmatch(r"\(([^()]+)\)(?:\s*\(([^()]+)\))?", expression)
    if factors is None and ("(" in expression or ")" in expression):
        invalid()
    resolved = []
    for factor in factors.groups() if factors else (expression,):
        ids = []
        if factor is not None:
            for raw in factor.split(","):
                token = raw.strip()
                if token in operators:
                    ids.append(token)
                    continue
                interval = re.fullmatch(r"([0-9]+)\s*-\s*([0-9]+)", token)
                if not interval:
                    invalid()
                try:
                    first, last = map(int, interval.groups())
                except ValueError:
                    invalid()
                # Reject impossible intervals before materializing a range.
                if last < first or last - first >= len(operators):
                    invalid()
                for number in range(first, last + 1):
                    if str(number) not in operators:
                        invalid()
                    ids.append(str(number))
        resolved.append(ids)
    return resolved[0], resolved[1] if len(resolved) == 2 else []


def _operators(item):
    """Read the named matrix and translation fields in deposited units."""
    table = item.getObj("pdbx_struct_oper_list")
    fields = [
        "id",
        *(f"matrix[{i}][{j}]" for i in (1, 2, 3) for j in (1, 2, 3)),
        *(f"vector[{i}]" for i in (1, 2, 3)),
    ]
    operators = {}
    try:
        columns = [table.getAttributeList().index(field) for field in fields]
        for row in table:
            key = str(row[columns[0]]).strip()
            if key in {"", ".", "?"} or key in operators:
                raise ValueError("Missing or duplicate operator ID.")
            values = np.asarray([row[c] for c in columns[1:]], dtype=float)
            if not np.isfinite(values).all():
                raise ValueError("Nonfinite operator.")
            operators[key] = (
                puw.quantity(values[9:], unit="angstroms", standardized=True),
                values[:9].reshape(3, 3),
            )
    except (IndexError, TypeError, ValueError, OverflowError) as error:
        raise FormatError(
            reason=f"Invalid CIF assembly operator table. {error}", caller=_CALLER
        ) from error
    return operators


def read_bioassembly(item, chain_ids):
    """Build assembly operations on the given order of source chain IDs."""
    if not item.exists("pdbx_struct_assembly_gen"):
        return None
    if not item.exists("pdbx_struct_oper_list"):
        raise FormatError(reason="Missing CIF assembly operator table.", caller=_CALLER)
    operators = _operators(item)
    table = item.getObj("pdbx_struct_assembly_gen")
    chain_positions = {str(cid): i for i, cid in enumerate(chain_ids)}
    bioassembly = {}
    for record in table:
        try:
            key, chain_list, expression = (
                record[table.getAttributeList().index(field)]
                for field in ("assembly_id", "asym_id_list", "oper_expression")
            )
            assembly_id = str(key).strip()
            if assembly_id in {"", ".", "?"}:
                raise ValueError("Missing assembly ID.")
            chains = [
                chain_positions[name.strip()] for name in str(chain_list).split(",")
            ]
        except (KeyError, IndexError, TypeError, ValueError) as error:
            raise FormatError(
                reason=f"Invalid CIF assembly generator. {error}", caller=_CALLER
            ) from error

        left, right = _operations(expression, operators, assembly_id)
        assembly = bioassembly.setdefault(
            assembly_id, {"chain_indices": [], "rotations": [], "translations": []}
        )
        for i in left:
            for j in right or [None]:
                translation, rotation = operators[i]
                if j is not None:
                    translation, rotation = _compose_operation(
                        translation, rotation, *operators[j]
                    )
                assembly["chain_indices"].append(chains.copy())
                assembly["rotations"].append(rotation)
                assembly["translations"].append(translation)
    for assembly in bioassembly.values():
        scopes = assembly["chain_indices"]
        if all(scope == scopes[0] for scope in scopes):
            assembly["chain_indices"] = scopes[0]
    return bioassembly or None


def _compose_operation(trans1, rot1, trans2, rot2):

    trans1_value, trans1_unit = puw.get_value_and_unit(trans1)
    trans2_value, trans2_unit = puw.get_value_and_unit(trans2)

    op1 = np.zeros([4, 4], dtype=float)
    op1[3, 3] = 1.0
    op1[:3, :3] = rot1
    op1[:3, 3] = trans1_value

    op2 = np.zeros([4, 4], dtype=float)
    op2[3, 3] = 1.0
    op2[:3, :3] = rot2
    op2[:3, 3] = trans2_value

    composed = np.dot(op1, op2)

    output_trans = puw.quantity(composed[:3, 3], trans1_unit)
    output_rot = composed[:3, :3]

    return output_trans, output_rot
