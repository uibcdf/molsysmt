"""Project a mapped AMBER complex onto two verified partner models."""

from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.argdigest.amber_inheritance import DIGEST_OPTIONS
from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError
from molsysmt._recorda import (
    captures_outputs,
    record_execution,
    record_selection,
    recorded_call,
)

_CALLER = "molsysmt.molecular_mechanics.derive_amber_partner_models"


def _partition(carrier, selections, syntax, atoms, report):
    from molsysmt.basic import select

    sides = []
    for selection in selections:
        indices = (
            select(
                carrier,
                selection=selection,
                syntax=syntax,
                structure_indices=report["structure_indices"],
                chemical_state=report["chemical_state_index"],
            )
            if isinstance(selection, str)
            else selection
        )
        side = set(map(int, indices))
        if not side or len(side) != len(indices):
            raise ArgumentError(
                "selection",
                caller=_CALLER,
                message="Each partner needs unique carrier atoms.",
            )
        sides.append(side)
    left, right = sides
    if left & right or left | right != set(atoms):
        raise ArgumentError(
            "selection",
            caller=_CALLER,
            message="Both partners must partition the mapped complex exactly.",
        )
    return sides


def _project_map(mapping, keep):
    from molsysmt.element.atom import compose_atom_maps

    retained = np.flatnonzero(keep)
    inverse = np.full(len(keep), -1, dtype=np.int64)
    inverse[retained] = np.arange(len(retained))
    projection = dict(
        schema="molsysmt.atom_map@1",
        n_source_atoms=len(keep),
        n_output_atoms=len(retained),
        output_to_source_atom_indices=retained,
        source_to_output_atom_indices=inverse,
    )
    return compose_atom_maps([mapping, projection])


@recorded_call(_CALLER, "molecular_mechanics")
@arg_digest(**DIGEST_OPTIONS)
@dep_digest("openmm")
@dep_digest("parmed")
def derive_amber_partner_models(
    molecular_system,
    reference_model,
    selection,
    selection_2,
    *,
    output_directory,
    syntax="MolSysMT",
    skip_digestion=False,
    return_recorda=False,
):
    """Deriving two dry AMBER partners from a mapped OBC2/ACE complex.

    Parameters
    ----------
    molecular_system : molecular system
        Prepared carrier used to import the complex.
    reference_model : dict
        Unmodified result of import_amber_model with its original file.
    selection : str or array_like
        First partner on the carrier atom axis.
    selection_2 : str or array_like
        Second partner. Together the two nonempty selections must partition
        all mapped atoms without cutting bonded terms or exceptions.
    output_directory : str or pathlib.Path
        New directory under an existing parent for the two .prmtop files.
    syntax : str, default='MolSysMT'
        Syntax for string selections on the assigned state.
    skip_digestion : bool, default=False
        Whether to skip argument digestion.
    return_recorda : bool, default=False
        Whether to return the Recorda operation view alongside the result.

    Returns
    -------
    dict or tuple
        Two imported ``models`` in partner order and a ``report`` containing
        both inheritance checks. Each model maps carrier atoms directly to
        particles in retained complex order. With return_recorda, also
        return the operation view.

    Raises
    ------
    ArgumentError
        If the selections or destination are invalid.
    StructuralInconsistencyError
        If the input changed, a term crosses the boundary or parameters differ.

    Notes
    -----
    ParmEd strips the complement of each partner independently. Both
    files are reimported and checked before publication. Keep the files
    for subsequent verification. This operation preserves the prepared
    chemistry and does not assign missing parameters.

    See Also
    --------
    import_amber_model, compare_amber_parameter_inheritance

    Examples
    --------
    >>> import molsysmt as msm
    >>> try:
    ...     msm.third_party.openmm.amber.derive_amber_partner_models(msm.systems['pentalanine']['pentalanine.prmtop'],
    ...                                 {}, [0], [1], output_directory='partners')
    ... except msm.ArgumentError:
    ...     print('Import the mapped complex first.')
    Import the mapped complex first.

    .. admonition:: User guide

       See :ref:`Tutorial_Import_Amber_Model` for a mapped partition.

    .. versionadded:: Unreleased
    """
    import parmed

    from ._amber_parameter_inheritance import PROFILE, bonded, read_model
    from .compare_amber_parameter_inheritance import compare_amber_parameter_inheritance
    from .import_amber_model import import_amber_model

    target = Path(output_directory).absolute()
    if target.exists() or target.is_symlink() or not target.parent.is_dir():
        raise ArgumentError(
            "output_directory",
            caller=_CALLER,
            message="Choose a new directory under an existing parent.",
        )
    _, report, atoms, parameters = read_model(reference_model, "reference_model")
    if report["schema"] != PROFILE:
        raise ArgumentError(
            "reference_model",
            caller=_CALLER,
            message="Import the OBC2/ACE parent first.",
        )
    structures = report["structure_indices"]
    parent = import_amber_model(
        molecular_system,
        reference_model["source_filename"],
        reference_model["atom_map"],
        structure_indices=structures,
    )
    if parent["report"] != report:
        raise StructuralInconsistencyError(
            "The prepared carrier or AMBER import changed.", caller=_CALLER
        )
    sides = _partition(
        molecular_system, (selection, selection_2), syntax, atoms, report
    )
    bonded(parameters, atoms, sides[0])
    models, checks = [], []
    with TemporaryDirectory(dir=target.parent) as work:
        staged = Path(work) / "partners"
        staged.mkdir()
        for i, side in enumerate(sides, start=1):
            if i == 2:
                _, _, _, parameters = read_model(parent, "reference_model")
            keep = np.array([atom in side for atom in atoms])
            mapping = _project_map(parent["atom_map"], keep)
            parameters.strip((~keep).tolist())
            path = staged / f"partner_{i}.prmtop"
            parameters.save(str(path))
            partner = import_amber_model(
                molecular_system, path, mapping, structure_indices=structures
            )
            check = compare_amber_parameter_inheritance(parent, partner)
            if not check["inherited"]:
                difference = check["differences"][0]
                raise StructuralInconsistencyError(
                    f"Partner {i} changed {difference['kind']} during AMBER projection.",
                    caller=_CALLER,
                )
            partner["source_filename"] = str(target / path.name)
            models.append(partner)
            checks.append(check)
        if target.exists() or target.is_symlink():
            raise FileExistsError(target)
        staged.rename(target)

    summary = dict(
        schema="molsysmt.amber_partner_derivation@1",
        method="parmed.strip",
        software={**report["software"], "parmed": parmed.__version__},
        structure_indices=structures.copy(),
        chemical_state_index=report["chemical_state_index"],
        source_system_sha256=report["system_sha256"],
        source_atom_map_sha256=report["atom_map_sha256"],
        partner_atom_map_sha256=[
            model["report"]["atom_map_sha256"] for model in models
        ],
        inheritance=checks,
    )
    if captures_outputs():
        for i, model in enumerate(models, start=1):
            record_selection(
                f"partner_{i}",
                atom_indices=model["atom_map"]["output_to_source_atom_indices"],
            )
        record_execution("amber_partner_derivation", **summary)
    return {"models": models, "report": summary}
