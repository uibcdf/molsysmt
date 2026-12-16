from molsysmt._private.argdigest import arg_digest
from molsysmt._private.mechanics_parameters import checked_positions
from molsysmt._private.smonitor import NotWithThisFormError
from molsysmt._private.variables import is_all


@arg_digest(form="molsysmt.MolecularMechanics")
def extract(
    item,
    atom_indices="all",
    structure_indices="all",
    copy_if_all=True,
    skip_digestion=False,
):
    """
    Extracting a subset of elements or structures from form molsysmt.MolecularMechanics.

    Parameters
    ----------
    item : molsysmt.MolecularMechanics
        Source item in molsysmt.MolecularMechanics form.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    copy_if_all : object
        Argument copy_if_all.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysmt.MolecularMechanics
        Resulting object in molsysmt.MolecularMechanics form.

    .. versionadded:: 1.0.0
    """

    form = "molsysmt.MolecularMechanics"

    if not is_all(structure_indices):
        raise NotWithThisFormError(
            caller="molsysmt.extract",
            form=form,
            requested_attribute="structure_indices",
            message=f"Form {form!r} does not contain structures to extract.",
        )

    if is_all(atom_indices):
        return item.copy() if copy_if_all else item

    size = item._atom_count()
    if size is None:
        raise NotWithThisFormError(
            caller="molsysmt.extract",
            form=form,
            requested_attribute="atom_indices",
            message=f"Form {form!r} has no per-atom parameters to extract.",
        )

    positions = checked_positions(atom_indices, size)
    if (
        item.partial_charge_assignment is not None
        or item.atom_type_assignment is not None
    ):
        from molsysmt._private.smonitor import StructuralInconsistencyError

        if positions.tolist() != list(range(size)):
            raise StructuralInconsistencyError(
                reason="Project named assignments on their parent MolSys to retain the chemical context."
            )
    output = item.copy()
    if item.n_parameter_sets and positions.tolist() != list(range(size)):
        from molsysmt.native._mechanical_parameter_sets import drop_sets

        drop_sets(output, "molsysmt.extract")
    if output.atoms_ff is not None:
        output.atoms_ff = output.atoms_ff.iloc[positions].reset_index(drop=True)
    return output
