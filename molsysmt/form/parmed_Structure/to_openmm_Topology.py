from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="parmed.Structure")
@dep_digest("openmm")
def to_openmm_Topology(item, atom_indices="all", skip_digestion=False):
    """
    Converting from parmed.Structure to openmm.Topology.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    openmm.Topology
        Independent hierarchy with selected serials, formal charges, insertion
        codes and the first periodic cell. Unassigned serials use one-based
        source positions. Mechanical partial charges stay in the source.

    Notes
    -----
    The target covalent graph omits unsupported and dative relationships.
    Use the public conversion report to inspect this loss before export.

    .. versionadded:: 1.0.0
    """

    from molsysmt._private.resident_inventory import retained_atoms
    from molsysmt.form.openmm_Topology.set import set_box_to_system
    from molsysmt.pbc import reduce_triclinic_box

    from .get_structural_attributes import get_box_from_system

    atoms = retained_atoms(item, atom_indices, to_openmm_Topology, provider="parmed")
    result = _selected_topology(item, atoms)
    if item.box is not None:
        box = get_box_from_system(item, structure_indices=[0], skip_digestion=True)
        set_box_to_system(result, value=reduce_triclinic_box(box), skip_digestion=True)
    return result


def _selected_topology(item, atom_indices, *, target="openmm.Topology"):
    """Build a fresh hierarchy without touching ParmEd's cached OpenMM object."""
    from types import SimpleNamespace

    from openmm import app

    from molsysmt._private.variables import is_all
    from molsysmt._recorda import captures_outputs, record_conversion_result
    from molsysmt.form._engine_bonds import engine_bond

    from ._chemical_state import _bond_record, _engine_omission

    result = app.Topology()
    selected = None if is_all(atom_indices) else set(atom_indices)
    atoms = {}
    last_group = last_chain = chain = None
    generated = 0
    known_charges = 0
    for index, source in enumerate(item.atoms):
        parent = source.residue
        if parent.chain != last_chain:
            # A skipped chain still separates two occurrences of the same label.
            chain = None
            last_chain = parent.chain
        if selected is not None and index not in selected:
            continue
        if parent is not last_group:
            if chain is None:
                chain = result.addChain(id=parent.chain)
            group = result.addResidue(
                parent.name,
                chain,
                id=str(parent.number),
                insertionCode=parent.insertion_code,
            )
            last_group = parent
        try:
            element = app.element.Element.getByAtomicNumber(source.atomic_number)
        except KeyError:
            element = None
        serial = source.number
        if serial is None or serial == -1:
            serial = index + 1
            generated += 1
        charge = source.formal_charge
        if charge is not None:
            known_charges += 1
            charge = int(charge)
        atoms[index] = result.addAtom(
            source.name, element, group, id=str(serial), formalCharge=charge
        )

    omissions = {}
    for bond in item.bonds:
        left, right = bond.atom1.idx, bond.atom2.idx
        if left not in atoms or right not in atoms:
            continue
        label = _engine_omission(bond)
        if label is not None:
            omissions[label] = omissions.get(label, 0) + 1
            continue
        kind, order = engine_bond(
            SimpleNamespace(**_bond_record(bond)), app, target=target
        )
        result.addBond(atoms[left], atoms[right], type=kind, order=order)
    if captures_outputs():
        from ._projection import record_projection

        record_projection(item, atom_indices, target)
        record_conversion_result(
            "parmed_topology",
            target=target,
            serial_source="atom.number",
            fallback="source_index_plus_one",
            n_generated_serials=generated,
            n_known_formal_charges=known_charges,
            omitted_relationships=omissions,
            n_retained_bonds=result.getNumBonds(),
            partial_charges_transferred=False,
        )
    return result
