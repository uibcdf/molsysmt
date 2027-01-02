from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="mdtraj.Topology")
@dep_digest("parmed")
@dep_digest("openmm")
def to_parmed_Structure(item, atom_indices="all", skip_digestion=False):
    """
    Converting from mdtraj.Topology to parmed.Structure.


    Parameters
    ----------
    item : molecular system
        MDTraj topology to convert. It contains no coordinates or force-field parameters.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include. Selected atoms retain source order.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    parmed.Structure
        Converted topology with selected segment labels in residue segid fields,
        without coordinates or assigned force-field parameters.

    Examples
    --------
    >>> import molsysmt as msm
    >>> source = msm.convert(msm.systems['Trp-Cage']['1l2y.pdb'],
    ...                      to_form='mdtraj.Topology', selection=[0])
    >>> converted = to_parmed_Structure(source)
    >>> len(converted.atoms) == source.n_atoms and converted.coordinates is None
    True

    .. versionadded:: 1.0.0
    """

    from molsysmt._recorda import captures_outputs, record_conversion_result
    from molsysmt.form.openmm_Topology.to_parmed_Structure import (
        to_parmed_Structure as openmm_Topology_to_parmed_Structure,
    )

    from ._selection import retained_atoms
    from .extract import extract
    from .to_openmm_Topology import to_openmm_Topology

    atom_indices = retained_atoms(item, atom_indices, to_parmed_Structure)
    selected = extract(
        item, atom_indices=atom_indices, copy_if_all=False, skip_digestion=True
    )
    tmp_item = to_openmm_Topology(selected, skip_digestion=True)
    tmp_item = openmm_Topology_to_parmed_Structure(tmp_item, skip_digestion=True)
    for source, group in zip(selected.residues, tmp_item.residues, strict=True):
        group.segid = source.segment_id or ""
    if captures_outputs():
        record_conversion_result(
            "mdtraj_parmed_inventory",
            n_groups=len(tmp_item.residues),
            n_segment_labels=sum(bool(group.segid) for group in tmp_item.residues),
            n_bonds=len(tmp_item.bonds),
        )

    return tmp_item
