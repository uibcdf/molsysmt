from molsysmt._private.argdigest import arg_digest


@arg_digest(form="openff.Topology")
def to_molsysmt_Structures(
    item,
    atom_indices="all",
    structure_indices="all",
    skip_digestion=False,
    *,
    use_first_conformers=False,
):
    """
    Converting from openff.Topology to molsysmt.Structures.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    use_first_conformers : bool, default=False
        Accept the first conformers of multiple molecules as one positioned
        system. A single molecule supplies its first pose automatically.
        The periodic box is independent of coordinate availability.

    Returns
    -------
    molsysmt.Structures
        Resulting object in molsysmt.Structures form.


    .. versionadded:: 1.0.0
    """

    import numpy as np

    from molsysmt import pyunitwizard as puw
    from molsysmt._private.argdigest.argument.use_first_conformers import (
        digest_use_first_conformers,
    )
    from molsysmt._private.smonitor import ArgumentError
    from molsysmt._private.variables import is_all
    from molsysmt._recorda import (
        _recorded_indices,
        captures_outputs,
        record_conversion_result,
    )
    from molsysmt.basic._index_validation import (
        validate_element_indices,
        validate_structure_indices,
    )
    from molsysmt.native import Structures

    from ._geometry import describe_geometry

    # convert() forwards adapter-specific keywords without digesting them.
    digest_use_first_conformers(use_first_conformers, caller=to_molsysmt_Structures)
    geometry = describe_geometry(item, use_first_conformers)
    atoms = validate_element_indices(
        item,
        atom_indices,
        "atom",
        "atom_indices",
        to_molsysmt_Structures,
        count_getter=lambda _: item.n_atoms,
    )
    if atoms is None:
        raise ArgumentError("atom_indices", caller=to_molsysmt_Structures)
    structures = validate_structure_indices(
        item,
        structure_indices,
        to_molsysmt_Structures,
        count_getter=lambda _: geometry.n_structures,
    )
    rows = geometry.n_structures if is_all(structures) else len(structures or [])

    def length_rows(read_quantity, shape):
        if not rows:
            return puw.standardize(puw.quantity(np.empty((0, *shape)), "nm"))
        values = np.asarray(read_quantity().m_as("nanometer"), dtype=np.float64)
        if values.shape != shape or not np.isfinite(values).all():
            raise ArgumentError(
                "item",
                caller=to_molsysmt_Structures,
                message=f"Expected finite OpenFF length vectors of shape {shape}.",
            )
        return puw.standardize(
            puw.quantity(np.repeat(values[None], rows, axis=0), "nm")
        )

    coordinates = box = None
    if geometry.has_positions and structures is not None:
        coordinates = length_rows(item.get_positions, (item.n_atoms, 3))
        if not is_all(atoms):
            coordinates = coordinates[:, atoms, :]
    if geometry.has_box and structures is not None:
        box = length_rows(lambda: item.box_vectors, (3, 3))

    result = Structures(coordinates=coordinates, box=box)
    if captures_outputs():
        record_conversion_result(
            "openff_geometry",
            n_molecules=item.n_molecules,
            use_first_conformers=use_first_conformers,
            position_source=geometry.position_source,
            n_omitted_conformers=geometry.n_omitted_conformers,
            periodic_box=box is not None,
            n_structures=rows,
            source_atom_indices=_recorded_indices(atoms),
            source_structure_indices=_recorded_indices(structures),
        )
    return result
