"""Reading cell and assembly metadata from mmCIF category tables."""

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


def read_bioassembly(item, chain_ids):
    """Build assembly operations on the given order of source chain IDs."""
    bioassembly = {}

    if item.exists("pdbx_struct_oper_list") and item.exists("pdbx_struct_assembly_gen"):
        operators = {}

        index_att = {
            jj: ii
            for ii, jj in enumerate(
                item.getObj("pdbx_struct_oper_list").getAttributeList()
            )
        }
        for record in item.getObj("pdbx_struct_oper_list"):
            matrix = np.zeros([3, 3], dtype=float)
            vector = np.zeros([3], dtype=float)
            matrix[0, 0] = record[index_att["matrix[1][1]"]]
            matrix[0, 1] = record[index_att["matrix[1][2]"]]
            matrix[0, 2] = record[index_att["matrix[1][3]"]]
            matrix[1, 0] = record[index_att["matrix[2][1]"]]
            matrix[1, 1] = record[index_att["matrix[2][2]"]]
            matrix[1, 2] = record[index_att["matrix[2][3]"]]
            matrix[2, 0] = record[index_att["matrix[3][1]"]]
            matrix[2, 1] = record[index_att["matrix[3][2]"]]
            matrix[2, 2] = record[index_att["matrix[3][3]"]]
            vector[0] = record[index_att["vector[1]"]]
            vector[1] = record[index_att["vector[2]"]]
            vector[2] = record[index_att["vector[3]"]]
            vector = puw.quantity(vector, unit="angstroms", standardized=True)
            operators[str(record[index_att["id"]])] = {
                "matrix": matrix,
                "vector": vector,
            }

        index_att = {
            jj: ii
            for ii, jj in enumerate(
                item.getObj("pdbx_struct_assembly_gen").getAttributeList()
            )
        }
        old_chain_id_to_chain_index = {jj: ii for ii, jj in enumerate(chain_ids)}
        for record in item.getObj("pdbx_struct_assembly_gen"):
            assembly_id = str(record[index_att["assembly_id"]])
            aux = {"chain_indices": [], "rotations": [], "translations": []}
            old_chain_ids = record[index_att["asym_id_list"]].split(",")
            aux["chain_indices"] = [
                old_chain_id_to_chain_index[ii] for ii in old_chain_ids
            ]
            operation_expression = record[index_att["oper_expression"]]
            if isinstance(operation_expression, int):
                operation_expression = str(operation_expression)
            oper = []
            oper2 = []
            parenCount = operation_expression.count("(")
            if parenCount == 0:
                if "," in operation_expression:
                    oper.extend(operation_expression.split(","))
                else:
                    oper.append(operation_expression)
            if parenCount == 1:
                oper.extend(_parse_operation_expression(operation_expression))
            if parenCount == 2:
                temp = operation_expression.find(")")
                oper.extend(
                    _parse_operation_expression(operation_expression[0 : temp + 1])
                )
                oper2.extend(
                    _parse_operation_expression(operation_expression[temp + 1 :])
                )
            if (
                not oper
                or any(not factor for factor in oper)
                or (parenCount == 2 and not oper2)
            ):
                raise FormatError(
                    reason=(
                        f"Unsupported or empty operation expression "
                        f"{operation_expression!r} for assembly {assembly_id!r}."
                    ),
                    caller="molsysmt.form.mmcif_PdbxContainers_DataContainer.to_molsysmt_MolSys",
                )
            if len(oper2) == 0:
                for ii in oper:
                    aux["rotations"].append(operators[str(ii)]["matrix"])
                    aux["translations"].append(operators[str(ii)]["vector"])
            else:
                for ii in oper:
                    for jj in oper2:
                        aux_trans, aux_rot = _compose_operation(
                            operators[str(ii)]["vector"],
                            operators[str(ii)]["matrix"],
                            operators[str(jj)]["vector"],
                            operators[str(jj)]["matrix"],
                        )
                        aux["rotations"].append(aux_rot)
                        aux["translations"].append(aux_trans)

            if assembly_id not in bioassembly:
                bioassembly[assembly_id] = aux
            else:
                previous = bioassembly[assembly_id]
                previous_chains = previous["chain_indices"]
                if previous_chains and isinstance(previous_chains[0], list):
                    previous_chains.extend(
                        [list(aux["chain_indices"]) for _ in aux["rotations"]]
                    )
                elif previous_chains != aux["chain_indices"]:
                    previous["chain_indices"] = [
                        list(previous_chains) for _ in previous["rotations"]
                    ] + [list(aux["chain_indices"]) for _ in aux["rotations"]]
                previous["rotations"].extend(aux["rotations"])
                previous["translations"].extend(aux["translations"])
    return bioassembly or None


def _parse_operation_expression(expression):
    operations = []
    stops = [",", "-", ")"]

    currentOp = ""
    i = 1

    # Iterate over the operation expression
    while i in range(1, len(expression) - 1):
        pos = i

        # Read an operation
        while expression[pos] not in stops and pos < len(expression) - 1:
            pos += 1
        currentOp = expression[i:pos]

        # Handle single operations
        if expression[pos] != "-":
            operations.append(currentOp)
            i = pos

        # Handle ranges
        if expression[pos] == "-":
            pos += 1
            i = pos

            # Read in the range's end value
            while expression[pos] not in stops:
                pos += 1
            end = int(expression[i:pos])

            # Add all the operations in [currentOp, end]
            for val in range((int(currentOp)), end + 1):
                operations.append(str(val))
            i = pos
        i += 1
    return operations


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
