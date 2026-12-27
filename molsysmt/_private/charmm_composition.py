"""Pair CHARMM coordinates with the inventory that owns their connectivity."""

from molsysmt._private.smonitor import StructuralInconsistencyError

_PSF = {"file:psf", "openmm.CharmmPsfFile"}
_CRD = {"file:crd", "openmm.CharmmCrdFile"}


def is_psf_crd_pair(forms):
    return (
        isinstance(forms, (list, tuple))
        and len(forms) == 2
        and not _PSF.isdisjoint(forms)
        and not _CRD.isdisjoint(forms)
    )


def _check_axis(psf, crd):
    """Validate every row before restricting either inventory."""
    from openmm.app import PDBFile

    atoms = psf.atom_list
    columns = (crd.positions, crd.atomno, crd.attype, crd.resname, crd.resno, crd.segid)
    if crd.natom != len(atoms) or any(len(col) != len(atoms) for col in columns):
        raise StructuralInconsistencyError(
            reason="PSF and CRD must have the same atom count in every column.",
            caller="molsysmt.convert",
        )

    # CharmmPsfFile applies the PDB replacement tables at parse time.
    # CharmmCrdFile keeps the names as supplied.
    PDBFile._loadNameReplacementTables()
    previous_group = None
    for i, atom in enumerate(atoms):
        group = (crd.segid[i], crd.resno[i])
        label = crd.resname[i]
        residue = PDBFile._residueNameReplacements.get(label, label)
        name = PDBFile._atomNameReplacements.get(residue, {}).get(
            crd.attype[i], crd.attype[i]
        )
        # Segment labels and residue numbers can differ across the two files.
        # Their boundaries and the order of the atoms must still agree.
        first = i == 0 or atom.residue is not atoms[i - 1].residue
        if (
            first != (group != previous_group)
            or residue != atom.residue.resname
            or name != atom.name
            or (i and crd.atomno[i] <= crd.atomno[i - 1])
        ):
            raise StructuralInconsistencyError(
                reason=(
                    f"PSF and CRD atom axes disagree at atom index {i}. Check the "
                    "atom and group names, group boundaries and CRD serial order."
                ),
                caller="molsysmt.convert",
            )
        previous_group = group


def compose_psf_crd(items, forms):
    """Read both complete axes once, leaving selection to the native converter."""
    from molsysmt._recorda import record_conversion_result
    from molsysmt.form.openmm_CharmmCrdFile.get_structural_attributes import (
        get_coordinates_from_atom,
    )
    from molsysmt.form.openmm_CharmmPsfFile._projection import read_native
    from molsysmt.form.openmm_CharmmPsfFile.get_structural_attributes import (
        get_box_from_system,
    )

    index = 0 if forms[0] in _PSF else 1
    psf, crd = items[index], items[1 - index]
    if forms[index] == "file:psf":
        from molsysmt.form.file_psf.to_openmm_CharmmPsfFile import (
            to_openmm_CharmmPsfFile,
        )

        psf = to_openmm_CharmmPsfFile(psf, skip_digestion=True)
    if forms[1 - index] == "file:crd":
        from molsysmt.form.file_crd._card import read_card

        crd = read_card(crd)

    _check_axis(psf, crd)
    coordinates = (
        crd.coordinates()
        if forms[1 - index] == "file:crd"
        else get_coordinates_from_atom(crd, skip_digestion=True)
    )
    box = get_box_from_system(psf, skip_digestion=True)
    result = read_native(psf, coordinates=coordinates, box=box)
    record_conversion_result(
        "psf_crd",
        inventory_source=forms[index],
        coordinate_source=forms[1 - index],
        box_source=forms[index] if box is not None else None,
        axis_checks=[
            "count",
            "atom_names",
            "group_names",
            "group_boundaries",
            "serial_order",
        ],
        n_checked_atoms=len(psf.atom_list),
    )
    return result
