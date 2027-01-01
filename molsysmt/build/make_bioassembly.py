import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.variables import is_all, is_iterable_of_iterables
from molsysmt._recorda import (
    captures_outputs,
    record_execution,
    record_selection,
    recorded_call,
)

_CALLER = "molsysmt.build.make_bioassembly"


@recorded_call(_CALLER, "molecular_preparation")
@arg_digest()
def make_bioassembly(
    molecular_system,
    bioassembly=None,
    structure_indices=0,
    to_form=None,
    skip_digestion=False,
    *,
    return_report=False,
    return_recorda=False,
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
        or one set for each operation. None selects the first stored assembly.
        The supplied dictionary is not modified.
    structure_indices : int, list, tuple, or numpy.ndarray, default=0
        Positional structure indices to include, preserving their order and
        repetitions. Each assembly operation is applied to every selected
        structure. Use 'all' for the full structure axis; the default selects
        structure 0. These are indices, not structure IDs.
    to_form : str or None, default=None
        Output molecular-system form. None retains the resident input form;
        file inputs are loaded as molsysmt.MolSys before assembly construction.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    return_report : bool, default=False
        Return the assembly and its source correspondence. Reports support
        native MolSys inputs or file inputs loaded as MolSys, and native
        MolSys outputs.
    return_recorda : bool, default=False
        Return the ordinary result and a Recorda operation record as a pair.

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
    ArgumentError
        An operation selects no chains or references an unknown chain.
    NotImplementedError
        An input or output form cannot provide a correspondence report.


    Notes
    -----
    Each transformation in the bioassembly consists of a rotation matrix and a
    translation vector. The function extracts the relevant chains, applies each
    rotation and translation in sequence, and merges all transformed copies into
    a single molecular system. Each operation contributes its selected atoms
    in source order. Repeated operations create distinct copies. In a native
    MolSys, every stored alternate observation follows its atom's operator.
    Selecting its location before
    assembly or on the corresponding copy gives the same coordinates.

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
    An active Recorda session can record the applied operations, selected
    structures and available chain correspondence. With both report flags
    enabled, the complete native dictionary is the first element of the pair.

    Examples
    --------
    >>> import molsysmt as msm
    >>> path = msm.systems['Barnase-Barstar']['1brs.bcif.gz']
    >>> molsys = msm.convert(path)
    >>> assembled_molsys = msm.build.make_bioassembly(molsys, bioassembly='1')
    >>> chain_ids = msm.get(assembled_molsys, element='chain', chain_id=True)
    >>> len(chain_ids) == len(set(chain_ids))
    True
    >>> result = msm.build.make_bioassembly(molsys, bioassembly='1', return_report=True)
    >>> result['report']['chain_copies'][0]['source_chain_id'] == chain_ids[0]
    True


    .. admonition:: Tutorial with more examples

       See :ref:`Tutorial_Make_bioassembly`.


    .. versionadded:: 1.0.0
    """

    from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError
    from molsysmt.basic import convert, extract, get, merge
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
    if isinstance(chains, (int, np.integer)):
        chains = [chains]
    n_ops = len(bioassembly["rotations"])
    scopes = chains if is_iterable_of_iterables(chains) else [chains] * n_ops
    if not n_ops or len(scopes) != n_ops or any(len(scope) == 0 for scope in scopes):
        raise ArgumentError(
            "bioassembly",
            caller=_CALLER,
            message="Supply a nonempty chain set for each operation.",
        )
    native = (
        isinstance(molecular_system, MolSys) and molecular_system.topology is not None
    )
    topology = molecular_system.topology if native else None
    n_chains = topology.n_chains if native else get(molecular_system, n_chains=True)
    if any(index < 0 or index >= n_chains for scope in scopes for index in scope):
        raise ArgumentError(
            "bioassembly",
            caller=_CALLER,
            message="An operation references an unknown source chain.",
        )

    units = []
    selections = []
    extracted = {}
    n_alternate_positions = 0
    for scope, rotation, translation in zip(
        scopes, bioassembly["rotations"], bioassembly["translations"], strict=True
    ):
        key = tuple(scope)
        if key not in extracted:
            atoms = (
                np.flatnonzero(topology.atoms["chain_index"].isin(scope))
                if native
                else None
            )
            subsystem = extract(
                molecular_system,
                structure_indices=structure_indices,
                selection=atoms if native else "chain_index in @scope",
                syntax="MolSysMT",
                skip_digestion=True,
            )
            extracted[key] = (subsystem, atoms)
        subsystem, atoms = extracted[key]
        selections.append(atoms)
        rotation = rotation[np.newaxis, np.newaxis, :, :]
        value, unit = puw.get_value_and_unit(translation)
        translation = puw.quantity(
            value[np.newaxis, np.newaxis, :], unit, standardized=True
        )
        transformed = rotate(subsystem, rotation=rotation, skip_digestion=True)
        transformed = translate(
            transformed, translation=translation, skip_digestion=True
        )
        if isinstance(transformed, MolSys):
            n_alternate_positions += _move_alternate_positions(
                transformed.structures.alternate_location,
                rotation[0, 0],
                translation[0, 0],
            )
        units.append(transformed)

    _make_chain_ids_unique(units)

    output = merge(units, to_form=to_form, skip_digestion=True)

    recording = captures_outputs()
    report = None
    if return_report or (
        recording
        and native
        and molecular_system.structures is not None
        and isinstance(output, MolSys)
        and output.topology is not None
        and output.structures is not None
    ):
        report = _assembly_report(
            molecular_system,
            units,
            output,
            bioassembly,
            assembly_id,
            selections,
            structure_indices,
            include_atom_correspondence=return_report,
        )
    if recording:
        _record_assembly(
            bioassembly,
            assembly_id,
            scopes,
            structure_indices,
            report,
            n_alternate_positions,
        )
    if return_report:
        return {"molecular_system": output, "report": report}
    return output


def _move_alternate_positions(series, rotation, translation):
    """Apply the same rigid operator to sparse observations on the owned copy."""
    if series is None:
        return 0
    count = 0
    for sites in series:
        for site in sites.values():
            coordinates = site["coordinates"]
            values, unit = puw.get_value_and_unit(coordinates)
            shift = puw.get_value(translation, to_unit=unit)
            site["coordinates"] = puw.quantity(
                np.asarray(values) @ rotation.T + shift, unit
            )
            count += len(values)
    return count


def _assembly_report(
    source,
    units,
    output,
    assembly,
    assembly_id,
    selections,
    structure_indices,
    *,
    include_atom_correspondence,
):
    """Describe native extraction and merge axes used to construct the copies."""
    from molsysmt._private.smonitor import StructuralInconsistencyError

    topology = source.topology
    source_chain_ids = topology.chains["chain_id"].to_numpy(dtype=object, na_value=None)
    output_chain_ids = output.topology.chains["chain_id"].to_numpy(dtype=object)
    frames = (
        np.arange(source.structures.n_structures, dtype=np.int64)
        if is_all(structure_indices)
        else np.atleast_1d(np.asarray(structure_indices, dtype=np.int64)).copy()
    )
    if (
        sum(unit.topology.n_chains for unit in units) != output.topology.n_chains
        or sum(unit.topology.n_atoms for unit in units) != output.topology.n_atoms
        or output.structures.n_structures != len(frames)
    ):
        if not include_atom_correspondence:
            return None
        raise StructuralInconsistencyError(
            reason="The assembled axes do not match the source selection and operations.",
            caller=_CALLER,
        )
    if include_atom_correspondence:
        output_atom_chains = output.topology.atoms["chain_index"].to_numpy(
            dtype=np.int64, na_value=-1
        )

    copies = []
    atom_offset = 0
    chain_offset = 0
    for operation_index, (unit, atoms) in enumerate(
        zip(units, selections, strict=True)
    ):
        # A full extraction keeps the original chain axis. A subset orders
        # its chains by first atom occurrence.
        source_chains = (
            np.arange(topology.n_chains)
            if len(atoms) == topology.n_atoms
            else topology.atoms["chain_index"].iloc[atoms].unique()
        )
        if (
            len(source_chains) != unit.topology.n_chains
            or len(atoms) != unit.topology.n_atoms
        ):
            if not include_atom_correspondence:
                return None
            raise StructuralInconsistencyError(
                reason="An operation does not match the selected source axes.",
                caller=_CALLER,
            )
        if include_atom_correspondence:
            local_atoms = unit.topology.atoms.groupby("chain_index", sort=False).indices
        for local_chain, source_chain in enumerate(source_chains):
            output_chain = chain_offset + local_chain
            chain_copy = dict(
                source_chain_index=int(source_chain),
                source_chain_id=source_chain_ids[source_chain],
                output_chain_index=output_chain,
                output_chain_id=output_chain_ids[output_chain],
                operation_index=operation_index,
            )
            if include_atom_correspondence:
                positions = local_atoms.get(local_chain, np.empty(0, dtype=np.int64))
                output_atoms = positions + atom_offset
                if not np.all(output_atom_chains[output_atoms] == output_chain):
                    raise StructuralInconsistencyError(
                        reason="The assembled atom order does not match the output chain axis.",
                        caller=_CALLER,
                    )
                chain_copy["atom_correspondence"] = np.column_stack(
                    (atoms[positions], output_atoms)
                )
            copies.append(chain_copy)
        atom_offset += len(atoms)
        chain_offset += len(source_chains)
    return dict(
        schema="molsysmt.bioassembly@1",
        assembly_id=assembly_id,
        source_structure_indices=frames,
        output_structure_indices=np.arange(len(frames), dtype=np.int64),
        operations=list(_assembly_operations(assembly))
        if include_atom_correspondence
        else [],
        chain_copies=copies,
    )


def _assembly_operations(assembly):
    for index, (rotation, translation) in enumerate(
        zip(assembly["rotations"], assembly["translations"], strict=True)
    ):
        vector = np.asarray(puw.get_value(translation, to_unit="nm")).copy()
        yield dict(
            operation_index=index,
            operator_ids=None,
            rotation=np.array(rotation, copy=True),
            translation=puw.quantity(vector, "nm"),
            is_identity=np.array_equal(rotation, np.eye(3)) and not vector.any(),
        )


def _record_assembly(
    assembly, assembly_id, scopes, structure_indices, report, n_alternate_positions
):
    from itertools import islice

    operations = (
        report["operations"]
        if report is not None and report["operations"]
        else _assembly_operations(assembly)
    )
    copies = [] if report is None else report["chain_copies"]
    record_selection(
        "assembly_selection",
        chain_indices=list(dict.fromkeys(index for scope in scopes for index in scope)),
        structure_indices=structure_indices
        if report is None
        else report["source_structure_indices"],
    )
    record_execution(
        "bioassembly",
        schema="molsysmt.bioassembly@1",
        engine="MolSysMT",
        method="apply_assembly_operations",
        status="constructed",
        assembly_id=assembly_id,
        definition_source="explicit_operations"
        if assembly_id is None
        else "stored_assembly",
        n_operations=len(assembly["rotations"]),
        n_transformed_alternate_positions=n_alternate_positions,
        operations=[
            {
                "operation_index": operation["operation_index"],
                "source_chain_indices": [
                    int(i) for i in scopes[operation["operation_index"]][:32]
                ],
                "n_source_chains": len(scopes[operation["operation_index"]]),
                "operator_ids": operation["operator_ids"],
                "rotation": operation["rotation"].tolist(),
                "translation_nm": puw.get_value(
                    operation["translation"], to_unit="nm"
                ).tolist(),
                "is_identity": operation["is_identity"],
            }
            for operation in islice(operations, 16)
        ],
        n_chain_copies=None if report is None else len(copies),
        chain_copies=[
            {key: value for key, value in chain.items() if key != "atom_correspondence"}
            for chain in copies[:32]
        ],
        atom_correspondence="unavailable_native_axes"
        if report is None
        else "available_in_native_report",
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
