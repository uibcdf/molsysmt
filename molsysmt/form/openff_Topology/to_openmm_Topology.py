from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="openff.Topology")
@dep_digest("openmm")
def to_openmm_Topology(item, skip_digestion=False, *, atom_indices="all"):
    """
    Converting from openff.Topology to openmm.Topology.


    Parameters
    ----------
    item : molecular system
        OpenFF topology with one or more molecules.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Selected positions. Each retained atom appears once in source order.

    Returns
    -------
    openmm.Topology
        OpenMM hierarchy with retained bonds, formal charges and periodic
        vectors. OpenFF supplies parent groups and global atom IDs before
        selection. Mechanical partial charges stay on the source.


    .. versionadded:: 1.0.0
    """

    from molsysmt._private.resident_inventory import retained_atoms
    from molsysmt._recorda import captures_outputs, record_conversion_result

    from ..openff_Molecule._atom_data import formal_charge_value
    from ..openmm_Topology.extract import extract

    atoms = retained_atoms(item, atom_indices, to_openmm_Topology, provider="openff")
    charges = [formal_charge_value(atom) for atom in item.atoms]
    topology = item.to_openmm()
    for charge, output in zip(charges, topology.atoms(), strict=True):
        output.formalCharge = charge
    result = extract(
        topology, atom_indices=atoms, copy_if_all=False, skip_digestion=True
    )
    if captures_outputs():
        record_conversion_result(
            "openff_topology",
            engine="openff.Topology.to_openmm",
            n_known_formal_charges=sum(
                atom.formalCharge is not None for atom in result.atoms()
            ),
            n_retained_bonds=result.getNumBonds(),
            periodic_box=result.getPeriodicBoxVectors() is not None,
            partial_charges_transferred=False,
        )
    return result
