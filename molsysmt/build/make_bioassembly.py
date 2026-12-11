import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.variables import is_all, is_iterable_of_iterables

_CALLER = "molsysmt.build.make_bioassembly"


@arg_digest()
def make_bioassembly(
    molecular_system,
    bioassembly=None,
    structure_indices=0,
    to_form=None,
    skip_digestion=False,
    *,
    return_report=False,
):
    """
    Constructing a biological assembly from its asymmetric unit.

    Many structures deposited in the PDB represent only the asymmetric unit, while the
    biologically relevant form (the bioassembly) is obtained by applying a set of
    rotation and translation operations to replicate the chains. This function reads
    the bioassembly transformation matrices stored in the molecular system, applies
    them, and returns the fully assembled system.


    Parameters
    ----------
    molecular_system : molecular system
        Molecular system in any supported MolSysMT format.
    bioassembly : str or dict, default=None
        Name of a stored assembly, or an operation dictionary containing
        ``chain_indices``, ``rotations`` and ``translations``. Rotations have
        shape (n_operations, 3, 3) and must be proper rotation matrices.
        Translations carry length units and have shape (n_operations, 3), or
        are a list of unit-bearing vectors. Chain indices select a common set
        or the same set repeated per operation. Different per-operation sets
        are not supported by this builder. None selects the first stored assembly.
        The supplied dictionary is not modified.
    structure_indices : int, list, tuple, or numpy.ndarray, default=0
        Positional structure indices to include, preserving their order and
        repetitions. Each assembly operation is applied to every selected
        structure. Use 'all' for the full structure axis; the default selects
        structure 0. These are indices, not structure IDs.
    to_form : object, default=None
        Output molecular-system form. None retains the resident input form;
        file inputs are loaded as molsysmt.MolSys before assembly construction.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    return_report : bool, default=False
        Return the assembly and its source correspondence. Reports support
        native MolSys inputs or file inputs loaded as MolSys, and native
        MolSys outputs.

    Returns
    -------
    molecular system or dict
        The biological assembly as a merged molecular system in the form specified
        by ``to_form``. With ``to_form=None``, resident inputs retain their form
        and file inputs produce a molsysmt.MolSys. With ``return_report=True``,
        return a dictionary with ``molecular_system`` and ``report``. The
        report gives the selected assembly ID, original and output structure
        indices, the operations in input order and one record per output
        chain. Each chain record has source and output chain indices and IDs,
        an operation index and ``atom_correspondence`` with two columns
        (source atom index, output atom index).


    Raises
    ------
    NotImplementedError
        Raised when the bioassembly specifies different chain sets for different
        operators or an input/output form cannot provide a correspondence report.


    Notes
    -----
    Each transformation in the bioassembly consists of a rotation matrix and a
    translation vector. The function extracts the relevant chains, applies each
    rotation and translation in sequence, and merges all transformed copies into
    a single molecular system.

    Source ``chain_id`` values are preserved for their first occurrence. Generated
    copies that would repeat an identifier receive the next unused uppercase
    identifier (``A`` through ``Z``, then ``AA``, ``AB``, and so on). Author-provided
    ``chain_name`` values are preserved and may repeat across copies.

    Operation positions refer to the input assembly definition. For each
    position the report records the rotation and unit-bearing translation
    applied to the source, plus whether that transform is exactly the
    identity. The native assembly catalogue stores these transforms without
    the deposited operator identifiers. The report marks those identifiers
    unavailable. An explicit operation dictionary has no assembly ID.
    For a file input, source indices refer to its native MolSys representation.

    Examples
    --------
    >>> import molsysmt as msm
    >>> path = msm.systems['Barnase-Barstar']['1brs.bcif.gz']
    >>> molsys = msm.convert(path)
    >>> assembled_molsys = make_bioassembly(molsys, bioassembly='1')
    >>> chain_ids = msm.get(assembled_molsys, element='chain', chain_id=True)
    >>> len(chain_ids) == len(set(chain_ids))
    True
    >>> result = make_bioassembly(molsys, bioassembly='1', return_report=True)
    >>> result['report']['chain_copies'][0]['source_chain_id'] == chain_ids[0]
    True


    .. admonition:: Tutorial with more examples

       See :ref:`Tutorial_Make_bioassembly`.


    .. versionadded:: 1.0.0
    """

    from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError
    from molsysmt.basic import convert, copy, extract, get, merge
    from molsysmt.form import is_file
    from molsysmt.native import MolSys
    from molsysmt.structure import rotate, translate

    if is_file(molecular_system):
        molecular_system = convert(
            molecular_system, to_form="molsysmt.MolSys", skip_digestion=True
        )

    if return_report and (
        not isinstance(molecular_system, MolSys)
        or to_form not in (None, "molsysmt.MolSys")
    ):
        raise NotImplementedError(
            "Assembly correspondence requires native MolSys axes."
        )
    if return_report and molecular_system.topology is None:
        raise StructuralInconsistencyError(
            reason="Assembly correspondence requires a source chain and atom inventory.",
            caller=_CALLER,
        )
    assembly_id = None
    if bioassembly is None or isinstance(bioassembly, str):
        aux_bioassemblies = get(molecular_system, bioassembly=True)
        assembly_id = (
            next(iter(aux_bioassemblies)) if bioassembly is None else bioassembly
        )
        bioassembly = aux_bioassemblies[assembly_id]

    chains = bioassembly["chain_indices"]
    if is_iterable_of_iterables(chains):
        if any(not np.array_equal(scope, chains[0]) for scope in chains[1:]):
            raise NotImplementedError(
                "Assembly construction requires the same chain set for every operation."
            )
        chains = chains[0]
    if isinstance(chains, int):
        chains = [chains]

    selection = "chain_index in @chains"
    if return_report:
        topology = molecular_system.topology
        if any(index < 0 or index >= topology.n_chains for index in chains):
            raise ArgumentError(
                "bioassembly",
                caller=_CALLER,
                message="An operation references an unknown source chain.",
            )
        selection = np.flatnonzero(topology.atoms["chain_index"].isin(chains)).astype(
            np.int64, copy=False
        )
    subsystem = extract(
        molecular_system,
        structure_indices=structure_indices,
        selection=selection,
        syntax="MolSysMT",
        skip_digestion=True,
    )

    units = []
    for rotation, translation in zip(
        bioassembly["rotations"], bioassembly["translations"], strict=True
    ):
        rotation = rotation[np.newaxis, np.newaxis, :, :]
        value, unit = puw.get_value_and_unit(translation)
        translation = puw.quantity(
            value[np.newaxis, np.newaxis, :], unit, standardized=True
        )
        transformed = copy(subsystem, skip_digestion=True)
        transformed = rotate(transformed, rotation=rotation, skip_digestion=True)
        units.append(
            translate(transformed, translation=translation, skip_digestion=True)
        )

    _make_chain_ids_unique(units)

    output = merge(units, to_form=to_form, skip_digestion=True)

    if return_report:
        report = _assembly_report(
            molecular_system,
            subsystem,
            output,
            bioassembly,
            assembly_id,
            selection,
            structure_indices,
        )
        return {"molecular_system": output, "report": report}
    return output


def _assembly_report(
    source, subsystem, output, assembly, assembly_id, atoms, structure_indices
):
    """Describe native extraction and merge axes used to construct the copies."""
    from molsysmt._private.smonitor import StructuralInconsistencyError

    topology = source.topology
    source_chains = (
        np.arange(topology.n_chains, dtype=np.int64)
        if len(atoms) == topology.n_atoms
        else np.asarray(
            topology.atoms["chain_index"].iloc[atoms].unique(), dtype=np.int64
        )
    )
    # Native extraction takes atoms in source order and (for a subset) chains in
    # first-atom order. Native merge appends each complete subsystem in turn.
    local_atoms = subsystem.topology.atoms.groupby("chain_index", sort=False).indices
    output_atom_chains = output.topology.atoms["chain_index"].to_numpy(
        dtype=np.int64, na_value=-1
    )
    source_chain_ids = topology.chains["chain_id"].to_numpy(dtype=object, na_value=None)
    output_chain_ids = output.topology.chains["chain_id"].to_numpy(dtype=object)
    n_ops = len(assembly["rotations"])
    frames = (
        np.arange(source.structures.n_structures, dtype=np.int64)
        if is_all(structure_indices)
        else np.atleast_1d(np.asarray(structure_indices, dtype=np.int64)).copy()
    )
    if (
        len(source_chains) != subsystem.topology.n_chains
        or len(atoms) != subsystem.topology.n_atoms
        or output.topology.n_chains != n_ops * len(source_chains)
        or output.topology.n_atoms != n_ops * len(atoms)
        or output.structures.n_structures != len(frames)
    ):
        raise StructuralInconsistencyError(
            reason="The assembled axes do not match the source selection and operations.",
            caller=_CALLER,
        )

    operations, copies = [], []
    for operation_index, (rotation, translation) in enumerate(
        zip(assembly["rotations"], assembly["translations"], strict=True)
    ):
        vector = np.asarray(puw.get_value(translation, to_unit="nm")).copy()
        operations.append(
            dict(
                operation_index=operation_index,
                operator_ids=None,
                rotation=np.array(rotation, copy=True),
                translation=puw.quantity(vector, "nm"),
                is_identity=np.array_equal(rotation, np.eye(3)) and not vector.any(),
            )
        )
        for local_chain, source_chain in enumerate(source_chains):
            positions = local_atoms.get(local_chain, np.empty(0, dtype=np.int64))
            output_chain = operation_index * len(source_chains) + local_chain
            output_atoms = positions + operation_index * len(atoms)
            if not np.all(output_atom_chains[output_atoms] == output_chain):
                raise StructuralInconsistencyError(
                    reason="The assembled atom order does not match the output chain axis.",
                    caller=_CALLER,
                )
            copies.append(
                dict(
                    source_chain_index=int(source_chain),
                    source_chain_id=source_chain_ids[source_chain],
                    output_chain_index=output_chain,
                    output_chain_id=output_chain_ids[output_chain],
                    operation_index=operation_index,
                    atom_correspondence=np.column_stack(
                        (atoms[positions], output_atoms)
                    ),
                )
            )
    return dict(
        schema="molsysmt.bioassembly@1",
        assembly_id=assembly_id,
        source_structure_indices=frames,
        output_structure_indices=np.arange(len(frames), dtype=np.int64),
        operations=operations,
        chain_copies=copies,
    )


def _make_chain_ids_unique(units):
    """Preserve source chain IDs once and replace assembly-copy collisions."""

    from molsysmt.basic import get
    from molsysmt.basic import set as set_attribute
    from molsysmt.element.chain import all_chain_names

    chain_ids_by_unit = []
    reserved_chain_ids = set()

    for unit in units:
        chain_ids = [
            str(chain_id)
            for chain_id in get(
                unit, element="chain", chain_id=True, skip_digestion=True
            )
        ]
        chain_ids_by_unit.append(chain_ids)
        reserved_chain_ids.update(chain_ids)

    used_chain_ids = set()
    available_chain_ids = iter(
        chain_id for chain_id in all_chain_names if chain_id not in reserved_chain_ids
    )

    for unit, chain_ids in zip(units, chain_ids_by_unit):
        output_chain_ids = []

        for chain_id in chain_ids:
            if chain_id not in used_chain_ids:
                output_chain_id = chain_id
            else:
                output_chain_id = next(available_chain_ids)

            output_chain_ids.append(output_chain_id)
            used_chain_ids.add(output_chain_id)

        set_attribute(
            unit,
            element="chain",
            chain_id=output_chain_ids,
            skip_digestion=True,
        )
