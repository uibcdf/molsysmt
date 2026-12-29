"""Reading explicitly declared crystal operations from supported sources."""

import numpy as np
from smonitor import signal

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError

from .get_box_from_lengths_and_angles import get_box_from_lengths_and_angles


@signal(tags=["api", "pbc"])
@arg_digest()
def get_crystal_symmetry(molecular_system):
    """Reading Cartesian crystallographic operations declared in a PDB source.

    Parameters
    ----------
    molecular_system : file:pdb or molsysmt.PDBFileHandler
        PDB source with explicit REMARK 290 SMTRY matrices.

    Returns
    -------
    dict
        Source space-group label, row-vector box, box source, and ordered
        operations. Each operation has its original integer identifier, a
        dimensionless rotation matrix and a translation in nm. For input row
        coordinates ``x``, the Cartesian action is ``x @ rotation.T + translation``.
        The box is None without cell data. An identity SCALE accompanying
        a wholly blank CRYST1 cell also leaves the box absent.

    Raises
    ------
    ArgumentError
        If the source is not a supported PDB form.
    FileContentError
        If the PDB cell is incomplete, nonnumeric or physically invalid.
    StructuralInconsistencyError
        If the source has no explicit operations, or if an operation or
        SCALE matrix is malformed.

    Notes
    -----
    Explicit PDB SMTRY records operate in Cartesian coordinates. An explicit
    SCALE matrix provides the orientation of the cell axes. Without SCALE,
    CRYST1 determines the conventional PDB orientation. Biological assembly
    BIOMT records and transformations inferred from a space-group label are
    outside this reader's contract.

    See Also
    --------
    molsysmt.pbc.get_crystal_neighbors
        Enumerating nearby positions over a finite lattice shell.

    Examples
    --------
    >>> import molsysmt as msm
    >>> pdb = msm.systems['T4 lysozyme L99A']['181l.pdb']
    >>> symmetry = msm.pbc.get_crystal_symmetry(pdb)
    >>> [operation['operation_id'] for operation in symmetry['operations']]
    [1, 2, 3, 4, 5, 6]

    .. versionadded:: 1.0.0
    """
    from molsysmt.basic import convert, get_form

    caller = "molsysmt.pbc.get_crystal_symmetry"
    form = get_form(molecular_system)
    if form == "file:pdb":
        handler = convert(molecular_system, to_form="molsysmt.PDBFileHandler")
        try:
            return _from_pdb_entry(handler.entry, caller)
        finally:
            handler.close()
    if form != "molsysmt.PDBFileHandler":
        raise ArgumentError(
            "molecular_system",
            value=molecular_system,
            caller=caller,
            message="Expected a local PDB file or parsed PDBFileHandler.",
        )

    return _from_pdb_entry(molecular_system.entry, caller)


def _from_pdb_entry(entry, caller):
    if entry is None:
        raise StructuralInconsistencyError(
            reason="The PDB handler has no parsed entry.", caller=caller
        )
    rows = {}
    for remark in entry.title.remarks or ():
        if remark.remarkNum != 290:
            continue
        for line in remark.message.splitlines():
            if not line.startswith("SMTRY"):
                continue
            try:
                label, operation, *coefficients = line.split()
                row = {"SMTRY1": 0, "SMTRY2": 1, "SMTRY3": 2}[label]
                operation = int(operation)
                values = np.asarray(coefficients, dtype=float)
                if (
                    operation <= 0
                    or values.shape != (4,)
                    or not np.isfinite(values).all()
                ):
                    raise ValueError(line)
            except (ValueError, KeyError) as error:
                raise StructuralInconsistencyError(
                    reason=f"Invalid PDB crystallographic transform row {line!r}.",
                    caller=caller,
                ) from error
            operation_rows = rows.setdefault(operation, {})
            if row in operation_rows:
                raise StructuralInconsistencyError(
                    reason=f"Duplicate SMTRY row {row + 1} for operation {operation}.",
                    caller=caller,
                )
            operation_rows[row] = values

    if not rows:
        raise StructuralInconsistencyError(
            reason="The PDB source has no explicit REMARK 290 SMTRY operations.",
            caller=caller,
        )
    operations = []
    for operation, operation_rows in rows.items():
        if len(operation_rows) != 3:
            raise StructuralInconsistencyError(
                reason=f"PDB crystallographic operation {operation} needs three SMTRY rows.",
                caller=caller,
            )
        matrix = np.asarray([operation_rows[row] for row in range(3)])
        rotation = matrix[:, :3]
        if not np.allclose(rotation @ rotation.T, np.eye(3), rtol=0, atol=2e-6):
            raise StructuralInconsistencyError(
                reason=f"PDB crystallographic operation {operation} has a nonorthogonal rotation.",
                caller=caller,
            )
        operations.append(
            {
                "operation_id": operation,
                "rotation": rotation.copy(),
                "translation": puw.quantity(matrix[:, 3].copy() * 0.1, "nm"),
            }
        )

    cell = entry.crystallographic_and_coordinate_transformation
    cryst1 = cell.cryst1
    blank_cell = cryst1 is not None and cryst1.a is None
    box = box_source = None
    if cell.scale is not None:
        scale = np.array(
            [
                [getattr(cell.scale, f"s{row}{column}") for column in (1, 2, 3)]
                for row in (1, 2, 3)
            ],
            dtype=float,
        )
        # An identity SCALE can accompany a blank CRYST1 in NMR deposits.
        if blank_cell and np.array_equal(scale, np.eye(3)):
            return {
                "space_group": cryst1.sGroup or None,
                "box": None,
                "box_source": None,
                "operations": operations,
            }
        try:
            vectors = np.linalg.inv(scale).T * 0.1
            if not np.isfinite(vectors).all():
                raise ValueError("Nonfinite lattice vectors")
        except (np.linalg.LinAlgError, ValueError) as error:
            raise StructuralInconsistencyError(
                reason="PDB SCALE must define finite, independent lattice vectors.",
                caller=caller,
            ) from error
        box = puw.quantity(vectors, "nm")
        box_source = "SCALE"
    elif cryst1 is not None and not blank_cell:
        try:
            box = get_box_from_lengths_and_angles(
                puw.quantity(np.array([cryst1.a, cryst1.b, cryst1.c]), "angstrom"),
                puw.quantity(
                    np.array([cryst1.alpha, cryst1.beta, cryst1.gamma]), "degrees"
                ),
            )[0]
        except ArgumentError as error:
            raise StructuralInconsistencyError(
                reason="PDB CRYST1 must define a valid unit cell.", caller=caller
            ) from error
        box_source = "CRYST1"

    return {
        "space_group": (cryst1.sGroup or None) if cryst1 is not None else None,
        "box": box,
        "box_source": box_source,
        "operations": operations,
    }
