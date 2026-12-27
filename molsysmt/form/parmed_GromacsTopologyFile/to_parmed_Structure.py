from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="parmed.GromacsTopologyFile")
@dep_digest("parmed")
def to_parmed_Structure(
    item,
    atom_indices="all",
    structure_indices="all",
    copy_if_all=True,
    skip_digestion=False,
):
    """
    Converting from parmed.GromacsTopologyFile to parmed.Structure.


    Parameters
    ----------
    item : molecular system
        Parsed GROMACS topology.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Retain unique atoms in source order.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Positions on the coordinate or cell axis, in the requested order.
    copy_if_all : bool, default=True
        Compatibility option. Changing the form always produces an independent
        structure, even when this flag is False.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    parmed.Structure
        Independent ParmEd Structure with the selected atom and structure axes
        and retained provider interaction terms.


    .. versionadded:: 1.0.0
    """

    from copy import deepcopy

    from parmed import Structure

    from molsysmt._private.resident_inventory import retained_atoms
    from molsysmt._private.variables import is_all
    from molsysmt._recorda import record_conversion_result
    from molsysmt.form._whole_reader import require_topology_only
    from molsysmt.form.parmed_Structure.extract import (
        _select_atoms,
        _select_structures,
    )

    atoms = retained_atoms(item, atom_indices, to_parmed_Structure, provider="parmed")
    if not is_all(structure_indices) and item.coordinates is None and item.box is None:
        require_topology_only(
            structure_indices, method="parmed.GromacsTopologyFile to parmed.Structure"
        )
    result = item.copy(Structure)
    result.nrexcl = item.nrexcl
    result.unknown_functional = item.unknown_functional
    result.symmetry = deepcopy(item.symmetry)
    _select_structures(result, structure_indices)
    _select_atoms(result, atoms)
    record_conversion_result(
        "gromacs_structure_projection",
        molecule_templates_omitted=bool(getattr(item, "molecules", None)),
        n_atoms=len(result.atoms),
        n_explicit_pair_adjustments=len(result.adjusts),
        nrexcl=result.nrexcl,
        combining_rule=result.combining_rule,
    )
    return result
