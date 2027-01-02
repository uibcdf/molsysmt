import numpy as np
import pandas as pd

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.atom_types import normalize_atom_type
from molsysmt._private.smonitor import (
    CrossChainCovalentBondsWarning,
    FormatError,
    MolecularSystemMismatchWarning,
    warn,
)

# https://mmcif.wwpdb.org/dictionaries/mmcif_pdbx_v50.dic/Index/

_CALLER = "molsysmt.form.mmcif_PdbxContainers_DataContainer.to_molsysmt_MolSys"


@arg_digest(form="mmcif.PdbxContainers.DataContainer")
def to_molsysmt_MolSys(
    item,
    atom_indices="all",
    structure_indices="all",
    skip_digestion=False,
    *,
    get_missing_bonds=True,
):
    """
    Converting from mmcif.PdbxContainers.DataContainer to molsysmt.MolSys.


    Parameters
    ----------
    item : mmcif.PdbxContainers.DataContainer
        Parsed mmCIF or BinaryCIF categories for one molecular entry.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    get_missing_bonds : bool, default=True
        Whether to use the existing template, terminal-H, peptide-link and
        distance candidate rules for missing connectivity. TPO intra-group
        heavy bonds use the exact CCD-derived reference. False preserves only
        mapped chem_comp_bond and supported struct_conn declarations. It neither
        removes declared bonds nor certifies a complete graph.

    Returns
    -------
    molsysmt.MolSys or list
        One native ensemble for compatible model inventories, or one native
        system per incompatible model, each retaining its deposited model label.

    Raises
    ------
    FormatError
        If an assembly generator has an empty operation factor or more than
        two operation factors, which this reader cannot interpret, or source
        model labels are partly missing, invalid or conflicting. Also raised
        for unusable atom or component names and for unidentified non-polymers.

    Notes
    -----
    Primary occupancies are dimensionless floating-point arrays on the same
    atom/structure axes as coordinates. Unknown mmCIF values (``?`` or ``.``)
    remain NaN; an entirely unavailable field remains ``None``. Alternate
    sites are reduced independently within each model, choosing the largest
    known occupancy and preferring label A on a tie, then source order. If
    every alternate occupancy is unknown, the first source variant is retained.
    All variants and their original observations remain in ``alternate_location``.
    B factors are read in square angstroms and standardized to square
    nanometers by default. Both CIF missing tokens remain NaN on the site
    axis. An absent column yields None. Numeric zero is a measured value.
    Deposited deuterium and tritium element symbols are represented as
    hydrogen with isotope mass number 2 or 3 on the native atom axis.
    Each atom and component name uses the author value when available and the
    label value otherwise. Native atom IDs retain the source ``_atom_site.id``
    spelling for each retained site. Non-polymer components can be read from
    ``pdbx_nonpoly_scheme`` when absent from ``pdbx_entity_nonpoly``.

    Deposited atom_site.pdbx_PDB_model_num spelling is retained as string
    structure_id values on the existing ascending numeric model axis. Selected
    structure indices preserve their order and repetitions independently of
    these labels. Wholly missing labels remain None; atom rows then describe
    one unlabeled structure. Partly missing, invalid or conflicting model
    labels raise FormatError. Incompatible model inventories produce a warning
    and separate systems, each with its own deposited label, in the requested
    structure order including repetitions.
    For an aligned ensemble, different chemical assignments and bond
    tables become distinct states on the shared atom axis. The first
    model on the numeric axis supplies the reference chemistry. Known
    formal charges in elementary-charge units include zero. Missing
    charge cells remain unassigned.

    Entity and chain indices follow their first occurrence among represented
    atom sites. Revisiting an earlier label does not affect allocation of the
    next index. Entity metadata is joined by the declared entity ID, independently
    of category row order. Textual and zero-padded entity IDs remain labels;
    entity declarations without represented atom sites do not add empty axes.

    All generator rows for an assembly ID are retained in source order,
    including repeated operations. Distinct chain sets are stored per operation.
    ``build.make_bioassembly`` applies each operation to its own chains in
    catalogue order. Translation vectors retain length units. Unsupported operation
    expressions fail conversion rather than returning a partial assembly.

    Examples
    --------
    >>> import molsysmt as msm
    >>> molsys = msm.convert(msm.systems['chicken villin HP35']['1vii.bcif.gz'])
    >>> molsys.structures.occupancy.shape
    (1, 596)
    >>> msm.get(molsys, element='atom', selection=[0, 1], occupancy=True).shape
    (1, 2)
    >>> declared = msm.convert(msm.systems['chicken villin HP35']['1vii.bcif.gz'],
    ...                        get_missing_bonds=False)
    >>> set(declared.chemical_states.get_bonds()['evidence'])
    {'explicit'}
    >>> msm.get(declared, connectivity_completeness=True)
    'partial'

    .. admonition:: Tutorial

       See :ref:`Tutorial_Form_mmcif_PdbxContainers_DataContainer`.


    .. versionadded:: 1.0.0
    """
    return _project_molsys(
        item, atom_indices, structure_indices, get_missing_bonds, inspection=False
    )


def _project_molsys(
    item, atom_indices, structure_indices, get_missing_bonds, *, inspection
):
    """Share the deposited model mapping without announcing a preflight as a conversion."""

    from molsysmt._private.name_resolution import (
        classify_group_name as get_group_type_from_group_name,
    )
    from molsysmt._private.name_resolution import requires_naming_context
    from molsysmt._recorda import captures_outputs, record_conversion_result
    from molsysmt.build import get_missing_bonds as _get_missing_bonds
    from molsysmt.configure import min_length_protein
    from molsysmt.element.group import (
        get_bonded_atom_pairs,
    )
    from molsysmt.native import MolSys

    from ._bond_state import (
        BondAccumulator,
        covalent_pairs_from_struct_conn,
        infer_tpo_bonds,
        metadata_from_chem_comp_bond,
    )
    from ._model_axis import model_axis
    from ._structure_metadata import read_bioassembly, read_cell
    from ._structure_observations import (
        alternate_payload,
        author_group_id,
        choose_primary_sites,
        read_observations,
        record_alternate_sites,
        record_b_factors,
        retained_site_indices,
        site_names,
    )

    if isinstance(item, str):
        from .to_mmcif_PdbxContainers_DataContainer import (
            to_mmcif_PdbxContainers_DataContainer,
        )

        item = to_mmcif_PdbxContainers_DataContainer(item, skip_digestion=True)

    # Atom site

    with_insertions = False

    index_att = {
        jj: ii for ii, jj in enumerate(item.getObj("atom_site").getAttributeList())
    }

    n_atoms = len(item.getObj("atom_site").data)

    atom_name = np.empty(n_atoms, dtype=object)
    atom_type = np.empty(n_atoms, dtype=object)
    formal_charge = [pd.NA] * n_atoms

    group_index_from_atom = np.empty(n_atoms, dtype=int)
    chain_index_from_atom = np.empty(n_atoms, dtype=int)
    entity_index_from_atom = np.empty(n_atoms, dtype=int)

    atom_num_model, model_structure_ids = model_axis(item)

    rows = item.getObj("atom_site").data
    observations = read_observations(rows, index_att)
    if not inspection and captures_outputs() and hasattr(rows, "projection_engine"):
        record_conversion_result(
            "cif_site_projection",
            engine=rows.projection_engine,
            n_source_rows=len(rows),
        )
    atom_id, coordinates, occupancy, alternate_location, b_factor = observations
    b_column = index_att.get("B_iso_or_equiv")
    charge_column = index_att.get("pdbx_formal_charge")

    group_index_to_atom_indices = {}

    group_name = []
    source_group_ids = []

    chain_name = []
    chain_id = []

    entity_id = []

    former_group_id = None
    former_model = None
    group_index = -1

    former_chain_id = None
    chain_id_to_chain_index = {}
    chain_index = -1

    entity_id_to_entity_index = {}
    entity_index = -1

    chain_index_to_group_indices = {}
    chain_index_to_entity_index = []

    atom_names = site_names(rows, index_att, "atom_id", atom_id)
    group_names = site_names(rows, index_att, "comp_id", atom_id)
    type_column = index_att["type_symbol"]
    chain_column = index_att["label_asym_id"]
    chain_name_column = index_att["auth_asym_id"]
    entity_column = index_att["label_entity_id"]
    for atom_index, atom_record in enumerate(rows):
        source_atom_id = atom_id[atom_index]
        atom_type[atom_index] = atom_record[type_column].upper()
        atom_name[atom_index] = next(atom_names)
        if charge_column is not None:
            charge = atom_record[charge_column]
            if charge is not None and str(charge).strip() not in {"", ".", "?"}:
                try:
                    value = int(str(charge))
                    if not -32768 <= value <= 32767:
                        raise ValueError("Charge is outside the native integer range.")
                except ValueError as error:
                    raise FormatError(
                        f"Invalid _atom_site.pdbx_formal_charge {charge!r} for "
                        f"_atom_site.id {source_atom_id!r}.",
                        caller=_CALLER,
                    ) from error
                formal_charge[atom_index] = value

        aux_group_id, inserted = author_group_id(atom_record, index_att)
        with_insertions |= inserted
        aux_group_name = next(group_names)
        aux_chain_id = atom_record[chain_column]
        aux_chain_name = atom_record[chain_name_column]
        aux_entity_id = str(atom_record[entity_column])

        if aux_entity_id not in entity_id_to_entity_index:
            entity_index = len(entity_id)
            entity_id.append(aux_entity_id)
            entity_id_to_entity_index[aux_entity_id] = entity_index

        else:
            entity_index = entity_id_to_entity_index[aux_entity_id]

        if aux_chain_id not in chain_id_to_chain_index:
            chain_index = len(chain_id)
            chain_name.append(aux_chain_name)
            chain_id.append(aux_chain_id)
            chain_id_to_chain_index[aux_chain_id] = chain_index
            chain_index_to_entity_index.append(entity_index)
            chain_index_to_group_indices[chain_index] = []

        else:
            chain_index = chain_id_to_chain_index[aux_chain_id]

        if (
            former_group_id != aux_group_id
            or former_chain_id != aux_chain_id
            or former_model != atom_num_model[atom_index]
        ):
            group_index += 1
            group_name.append(aux_group_name)
            source_group_ids.append(aux_group_id)
            chain_index_to_group_indices[chain_index].append(group_index)
            group_index_to_atom_indices[group_index] = []
            former_group_id = aux_group_id
            former_chain_id = aux_chain_id
            former_model = atom_num_model[atom_index]

        group_index_from_atom[atom_index] = group_index
        chain_index_from_atom[atom_index] = chain_index
        entity_index_from_atom[atom_index] = entity_index
        group_index_to_atom_indices[group_index].append(atom_index)

    group_name = np.array(group_name, dtype="object")
    group_id = np.array(source_group_ids, dtype=object if with_insertions else int)
    chain_name = np.array(chain_name, dtype="object")
    chain_id = np.array(chain_id, dtype="object")
    entity_id = np.array(entity_id, dtype=object)

    # entities

    entity_category = item.getObj("entity")
    entity_attributes = {
        name: index for index, name in enumerate(entity_category.getAttributeList())
    }
    entity_records = {}
    for record in entity_category.data:
        source_entity_id = str(record[entity_attributes["id"]])
        if source_entity_id in entity_records:
            raise FormatError(
                "The entity category contains duplicate entity IDs.",
                caller="molsysmt.form.mmcif_PdbxContainers_DataContainer.to_molsysmt_MolSys",
            )
        entity_records[source_entity_id] = record
    if any(label not in entity_records for label in entity_id):
        raise FormatError(
            "atom_site references entity IDs absent from the entity category.",
            caller="molsysmt.form.mmcif_PdbxContainers_DataContainer.to_molsysmt_MolSys",
        )
    represented_entity_records = [entity_records[label] for label in entity_id]

    ## entity_poly

    aux_entity_polymer_type = {}

    if item.exists("entity_poly"):
        index_att = {
            jj: ii
            for ii, jj in enumerate(item.getObj("entity_poly").getAttributeList())
        }

        for record in item.getObj("entity_poly").data:
            entity_id_value = str(record[index_att["entity_id"]])
            if entity_id_value not in entity_id_to_entity_index:
                continue
            entity_index = entity_id_to_entity_index[entity_id_value]

            aux_dict = {}
            aux_dict["poly_type"] = record[index_att["type"]]
            aux_dict["seq"] = []
            aux_entity_polymer_type[entity_index] = aux_dict

        index_att = {
            jj: ii
            for ii, jj in enumerate(item.getObj("entity_poly_seq").getAttributeList())
        }

        for record in item.getObj("entity_poly_seq").data:
            entity_id_value = str(record[index_att["entity_id"]])
            if entity_id_value not in entity_id_to_entity_index:
                continue
            entity_index = entity_id_to_entity_index[entity_id_value]

            aux_entity_polymer_type[entity_index]["seq"].append(
                [record[index_att["num"]], record[index_att["mon_id"]]]
            )

    ## entity_non_poly and entity_branched

    aux_entity_non_polymer_type = {}
    aux_entity_branched_type = {}
    aux_chem_comp_dict = {}

    index_att = {
        jj: ii for ii, jj in enumerate(item.getObj("chem_comp").getAttributeList())
    }

    for record in item.getObj("chem_comp").data:
        comp_id = record[index_att["id"]]
        aux_chem_comp_dict[comp_id] = record[index_att["type"]]

    ### entity_non_poly

    non_polymer_entities = {
        entity_id[index]: index
        for index, record in enumerate(represented_entity_records)
        if record[entity_attributes["type"]] == "non-polymer"
    }
    for category_name, component_field in (
        ("pdbx_entity_nonpoly", "comp_id"),
        ("pdbx_nonpoly_scheme", "mon_id"),
    ):
        category = item.getObj(category_name)
        if category is None:
            continue
        columns = {
            name: index for index, name in enumerate(category.getAttributeList())
        }
        components = {}
        for record in category.data:
            source_id = str(record[columns["entity_id"]])
            entity_index = non_polymer_entities.get(source_id)
            if (
                entity_index is not None
                and entity_index not in aux_entity_non_polymer_type
            ):
                components.setdefault(entity_index, set()).add(
                    record[columns[component_field]]
                )
        for entity_index, component_ids in components.items():
            if (
                len(component_ids) != 1
                or not component_ids <= aux_chem_comp_dict.keys()
            ):
                raise FormatError(
                    reason=f"{category_name} does not identify a single chem_comp entry "
                    f"for non-polymer entity {entity_id[entity_index]!r}.",
                    caller=_CALLER,
                )
            comp_id = component_ids.pop()
            aux_entity_non_polymer_type[entity_index] = {
                "comp_id": comp_id,
                "comp_type": aux_chem_comp_dict[comp_id],
            }

    ### entity_branched

    index_att = {
        jj: ii for ii, jj in enumerate(item.getObj("entity").getAttributeList())
    }

    for entity_index, record in enumerate(represented_entity_records):
        if record[index_att["type"]] == "branched":
            aux_dict = {}
            represented_chain = next(
                index
                for index, linked_entity in enumerate(chain_index_to_entity_index)
                if linked_entity == entity_index
            )
            aux_group_indices = chain_index_to_group_indices[represented_chain]
            aux_dict["seq"] = list(group_name[aux_group_indices])
            aux_dict["comp_types"] = [aux_chem_comp_dict[ii] for ii in aux_dict["seq"]]
            aux_entity_branched_type[entity_index] = aux_dict

    ## entities

    entity_name = []
    entity_type = []

    index_att = {
        jj: ii for ii, jj in enumerate(item.getObj("entity").getAttributeList())
    }

    for entity_index, record in enumerate(represented_entity_records):
        aux_entity_name = record[index_att["pdbx_description"]]

        match record[index_att["type"]]:
            case "polymer":
                match aux_entity_polymer_type[entity_index]["poly_type"]:
                    case "polypeptide(L)":
                        if (
                            len(aux_entity_polymer_type[entity_index]["seq"])
                            >= min_length_protein
                        ):
                            aux_entity_type = "protein"
                        else:
                            aux_entity_type = "peptide"
                    case "other" if (
                        monomers := aux_entity_polymer_type[entity_index]["seq"]
                    ) and all(
                        str(aux_chem_comp_dict.get(name)).lower() == "peptide linking"
                        for _, name in monomers
                    ):
                        # A peptide declaration need not specify a handedness.
                        aux_entity_type = (
                            "protein"
                            if len(monomers) >= min_length_protein
                            else "peptide"
                        )
                    case "polysaccharide":
                        aux_entity_type = "polysaccharide"
                    case "polydeoxyribonucleotide":
                        aux_entity_type = "DNA"
                    case "polyribonucleotide":
                        aux_entity_type = "RNA"
                    case _:
                        aux_entity_type = "unknown"
            case "non-polymer":
                if entity_index not in aux_entity_non_polymer_type:
                    raise FormatError(
                        reason=f"Non-polymer entity {entity_id[entity_index]!r} has no "
                        "component declaration in pdbx_entity_nonpoly or pdbx_nonpoly_scheme.",
                        caller=_CALLER,
                    )
                match aux_entity_non_polymer_type[entity_index]["comp_type"]:
                    case "D-saccharide, beta linking":
                        aux_entity_type = "polysaccharide"
                    case "L-saccharide, beta linking":
                        aux_entity_type = "polysaccharide"
                    case "D-saccharide, alpha linking":
                        aux_entity_type = "polysaccharide"
                    case "L-saccharide, alpha linking":
                        aux_entity_type = "polysaccharide"
                    # case 'D-peptide linking':
                    #    aux_entity_type='peptide'
                    # case 'L-peptide linking':
                    #    aux_entity_type='peptide'
                    case "D-amino acid":
                        aux_entity_type = "amino acid"
                    case "L-amino acid":
                        aux_entity_type = "amino acid"
                    case "nucleotide":
                        aux_entity_type = "nucleotide"
                    case "nucleoside":
                        aux_entity_type = "nucleotide"
                    case "water":
                        aux_entity_type = "water"
                    case "solvent":
                        aux_entity_type = "water"
                    case "ion":
                        aux_entity_type = "ion"
                    case "ion, metal":
                        aux_entity_type = "ion"
                    case "small molecule":
                        aux_entity_type = "small molecule"
                    case "organic compound":
                        aux_entity_type = "small molecule"
                    case _:
                        aux_entity_type = get_group_type_from_group_name(
                            aux_entity_non_polymer_type[entity_index]["comp_id"]
                        )
            case "branched":
                if all(
                    [
                        ii
                        in [
                            "D-saccharide, beta linking",
                            "D-saccharide, alpha linking",
                            "L-saccharide, beta linking",
                            "L-saccharide, alpha linking",
                        ]
                        for ii in aux_entity_branched_type[entity_index]["comp_types"]
                    ]
                ):
                    n_saccharides = len(aux_entity_branched_type[entity_index]["seq"])
                    if n_saccharides == 1:
                        aux_entity_type = "monosaccharide"
                    elif n_saccharides == 2:
                        aux_entity_type = "disaccharide"
                    elif 3 <= n_saccharides <= 10:
                        aux_entity_type = "oligosaccharide"
                    else:
                        aux_entity_type = "polysaccharide"
                else:
                    aux_entity_type = "unknown"
            case "water":
                aux_entity_type = "water"
            case _:
                aux_entity_type = "unknown"

        entity_name.append(aux_entity_name)
        entity_type.append(aux_entity_type)

    entity_name = np.array(entity_name, dtype="object")
    entity_type = np.array(entity_type, dtype="object")

    # molecules

    molecule_index_from_group = np.empty(len(group_name), dtype=int)
    molecule_type = []
    molecule_name = []
    entity_index_from_molecule = []

    molecule_index = -1

    for chain_index, group_indices in chain_index_to_group_indices.items():
        aux_entity_index = chain_index_to_entity_index[chain_index]
        aux_entity_type = entity_type[aux_entity_index]
        aux_entity_name = entity_name[aux_entity_index]

        if aux_entity_type in [
            "protein",
            "peptide",
            "disaccharide",
            "oligosaccharide",
            "polysaccharide",
            "DNA",
            "RNA",
        ]:
            molecule_index += 1
            for group_index in group_indices:
                molecule_index_from_group[group_index] = molecule_index
            molecule_type.append(aux_entity_type)
            molecule_name.append(aux_entity_name)
            entity_index_from_molecule.append(aux_entity_index)
        else:
            for group_index in group_indices:
                molecule_index += 1
                molecule_index_from_group[group_index] = molecule_index
                molecule_type.append(aux_entity_type)
                molecule_name.append(aux_entity_name)
                entity_index_from_molecule.append(aux_entity_index)

    molecule_type = np.array(molecule_type, dtype="object")
    molecule_name = np.array(molecule_name, dtype="object")
    entity_index_from_molecule = np.array(entity_index_from_molecule, dtype=int)

    # bonds

    bond_accumulator = BondAccumulator()

    ## bonds intra-group

    atoms_without_bonds = []

    if item.exists("chem_comp_bond"):
        bonds_intra_group = {}
        chem_comp_bond_attributes = {
            name: index
            for index, name in enumerate(
                item.getObj("chem_comp_bond").getAttributeList()
            )
        }

        for record in item.getObj("chem_comp_bond"):
            component = record[chem_comp_bond_attributes["comp_id"]]
            atom1 = record[chem_comp_bond_attributes["atom_id_1"]]
            atom2 = record[chem_comp_bond_attributes["atom_id_2"]]
            metadata = metadata_from_chem_comp_bond(record, chem_comp_bond_attributes)
            bonds_intra_group.setdefault(component, []).append((atom1, atom2, metadata))

        for aux_group_index, aux_atom_indices in group_index_to_atom_indices.items():
            aux_atom_names = atom_name[aux_atom_indices]
            aux_group_name = group_name[aux_group_index]

            if aux_group_name in bonds_intra_group:
                if aux_group_name not in ["DOD"]:
                    for ii, jj in enumerate(aux_atom_names):
                        if jj.startswith("D"):
                            aux_atom_names[ii] = "H" + jj[1:]

                dict_aux = {ii: jj for ii, jj in zip(aux_atom_names, aux_atom_indices)}
                dict_mask = {ii: False for ii in aux_atom_names}

                aux_bond_records = []

                for at1, at2, metadata in bonds_intra_group[aux_group_name]:
                    try:
                        aux_bond_records.append(
                            (sorted([dict_aux[at1], dict_aux[at2]]), metadata)
                        )
                        dict_mask[at1] = True
                        dict_mask[at2] = True
                    except Exception:
                        pass

                # Mapped deposited evidence survives incomplete atom coverage,
                # irrespective of whether optional inference can supply more.
                for pair, metadata in aux_bond_records:
                    bond_accumulator.add(pair, **metadata)
                if not get_missing_bonds or aux_group_name == "TPO":
                    continue
                remains = [ii for ii, jj in dict_mask.items() if not jj]

                if len(remains):
                    if set(remains) == set(["H1", "H3"]):
                        for at1, at2 in [["N", "H1"], ["N", "H3"]]:
                            bond_accumulator.add(
                                sorted([dict_aux[at1], dict_aux[at2]]),
                                bond_type="covalent",
                                evidence="inferred",
                            )
                    elif len(aux_atom_indices) == 1:
                        pass
                    else:
                        aux_atom_pairs_bonded = (
                            None
                            if requires_naming_context(aux_group_name)
                            else get_bonded_atom_pairs(
                                aux_group_name,
                                aux_atom_names,
                                aux_atom_indices,
                                sorted=False,
                            )
                        )
                        if aux_atom_pairs_bonded is None:
                            atoms_without_bonds += aux_atom_indices
                        else:
                            bond_accumulator.extend(
                                aux_atom_pairs_bonded,
                                bond_type="covalent",
                                evidence="inferred",
                            )
    elif get_missing_bonds:
        for aux_group_index, aux_atom_indices in group_index_to_atom_indices.items():
            aux_atom_names = atom_name[aux_atom_indices].tolist()
            aux_group_name = group_name[aux_group_index]
            if aux_group_name == "TPO":
                continue
            aux_atom_pairs_bonded = (
                None
                if requires_naming_context(aux_group_name)
                else get_bonded_atom_pairs(
                    aux_group_name, aux_atom_names, aux_atom_indices
                )
            )
            if aux_atom_pairs_bonded is None:
                atoms_without_bonds += aux_atom_indices
            else:
                bond_accumulator.extend(
                    aux_atom_pairs_bonded,
                    bond_type="covalent",
                    evidence="inferred",
                )

    ## bonds extra-group

    ### peptidic bonds

    if get_missing_bonds:
        pair_groups_peptidic_bonds = []

        for chain_index, group_indices in chain_index_to_group_indices.items():
            aux_entity_index = chain_index_to_entity_index[chain_index]
            aux_entity_type = entity_type[aux_entity_index]
            aux_entity_name = entity_name[aux_entity_index]
            if aux_entity_type in ["protein", "peptide"]:
                if (
                    aux_entity_polymer_type[aux_entity_index]["poly_type"]
                    == "polypeptide(L)"
                ):
                    former_group_id = -10
                    former_group_index = -10
                    for aux_group_index in chain_index_to_group_indices[chain_index]:
                        aux_group_id = group_id[aux_group_index]
                        if not with_insertions:
                            if former_group_id + 1 == aux_group_id:
                                pair_groups_peptidic_bonds.append(
                                    [former_group_index, aux_group_index]
                                )
                        else:
                            if isinstance(former_group_id, int) and isinstance(
                                aux_group_id, int
                            ):
                                if former_group_id + 1 == aux_group_id:
                                    pair_groups_peptidic_bonds.append(
                                        [former_group_index, aux_group_index]
                                    )
                            elif isinstance(former_group_id, int) and isinstance(
                                aux_group_id, str
                            ):
                                if str(former_group_id) + "A" == aux_group_id:
                                    pair_groups_peptidic_bonds.append(
                                        [former_group_index, aux_group_index]
                                    )
                            elif isinstance(former_group_id, str) and isinstance(
                                aux_group_id, str
                            ):
                                if (
                                    former_group_id[:-1] == aux_group_id[:-1]
                                    and ord(aux_group_id[-1]) - ord(former_group_id[-1])
                                    == 1
                                ):
                                    pair_groups_peptidic_bonds.append(
                                        [former_group_index, aux_group_index]
                                    )
                            elif isinstance(former_group_id, str) and isinstance(
                                aux_group_id, int
                            ):
                                if int(former_group_id[:-1]) + 1 == aux_group_id:
                                    pair_groups_peptidic_bonds.append(
                                        [former_group_index, aux_group_index]
                                    )
                        former_group_id = aux_group_id
                        former_group_index = aux_group_index

        for group_index_1, group_index_2 in pair_groups_peptidic_bonds:
            atom_indices_1 = group_index_to_atom_indices[group_index_1]
            C_index = np.argwhere(atom_name[atom_indices_1] == "C")
            atom_indices_2 = group_index_to_atom_indices[group_index_2]
            N_index = np.argwhere(atom_name[atom_indices_2] == "N")
            if len(C_index) and len(N_index):
                bond_accumulator.add(
                    [atom_indices_1[C_index[0, 0]], atom_indices_2[N_index[0, 0]]],
                    bond_type="covalent",
                    evidence="inferred",
                )

    ### bonds in struct_conn

    atom_pairs_bonded_by_struct_conn = []

    for pair, metadata in covalent_pairs_from_struct_conn(item, atom_num_model):
        if pair not in bond_accumulator:
            atom_pairs_bonded_by_struct_conn.append(sorted(pair))
        bond_accumulator.add(
            pair, bond_type="covalent", evidence="explicit", **metadata
        )

    # alternate locations

    alt_atom_indices = np.where(~np.isin(alternate_location, [".", "?", ""]))[0]
    aux_alternate_location = None

    if len(alt_atom_indices):
        alt_atom_names = atom_name[alt_atom_indices]
        alt_group_indices = group_index_from_atom[alt_atom_indices]
        alt_chain_indices = chain_index_from_atom[alt_atom_indices]
        alt_group_ids = group_id[alt_group_indices]
        alt_chain_ids = chain_id[alt_chain_indices]
        alt_model_numbers = atom_num_model[alt_atom_indices]

        primary_sites = choose_primary_sites(
            alt_atom_indices,
            zip(
                alt_model_numbers,
                alt_atom_names,
                alt_group_ids,
                alt_chain_ids,
                strict=True,
            ),
            occupancy,
            alternate_location,
        )
        to_be_fixed_in_bonds = {
            row: primary
            for primary, rows in primary_sites.items()
            for row in rows
            if row != primary
        }

        atom_indices_to_be_kept, atoms_to_be_removed_with_alt_loc = (
            retained_site_indices(n_atoms, primary_sites)
        )
        dict_old_to_new_atom_indices = {
            jj: ii for ii, jj in enumerate(atom_indices_to_be_kept)
        }

        if len(atoms_without_bonds):
            atoms_without_bonds = np.setdiff1d(
                atoms_without_bonds, atoms_to_be_removed_with_alt_loc
            )
            atoms_without_bonds = [
                dict_old_to_new_atom_indices[ii] for ii in atoms_without_bonds
            ]

        if not inspection:
            record_alternate_sites(primary_sites)
        aux_alternate_location = alternate_payload(
            primary_sites, atom_indices_to_be_kept, observations
        )

        atom_name = atom_name[atom_indices_to_be_kept]
        atom_id = atom_id[atom_indices_to_be_kept]
        atom_type = atom_type[atom_indices_to_be_kept]
        formal_charge = [formal_charge[index] for index in atom_indices_to_be_kept]
        group_index_from_atom = group_index_from_atom[atom_indices_to_be_kept]
        chain_index_from_atom = chain_index_from_atom[atom_indices_to_be_kept]

        bond_accumulator = bond_accumulator.remap(
            atom_indices_to_be_kept,
            replacements=to_be_fixed_in_bonds,
        )

        coordinates = coordinates[:, atom_indices_to_be_kept, :]
        b_factor = b_factor[:, atom_indices_to_be_kept]
        occupancy = occupancy[atom_indices_to_be_kept]
        atom_num_model = atom_num_model[atom_indices_to_be_kept]

        if len(atom_pairs_bonded_by_struct_conn):
            aux_list = []
            for ii, jj in atom_pairs_bonded_by_struct_conn:
                ii = to_be_fixed_in_bonds.get(ii, ii)
                jj = to_be_fixed_in_bonds.get(jj, jj)
                if (
                    ii in dict_old_to_new_atom_indices
                    and jj in dict_old_to_new_atom_indices
                ):
                    aux_list.append(
                        [
                            dict_old_to_new_atom_indices[ii],
                            dict_old_to_new_atom_indices[jj],
                        ]
                    )
            atom_pairs_bonded_by_struct_conn = aux_list

    # coordinates, box, bioassembly, b-factor

    coordinates = puw.quantity(coordinates, "angstroms")
    coordinates = puw.standardize(coordinates)

    box = read_cell(item)
    bioassembly = read_bioassembly(item, chain_id)

    if not inspection:
        from ._quality import projection_facts

        quality = projection_facts(item)
        if quality and captures_outputs():
            record_conversion_result("modelcif_quality", **quality)
        if b_column is not None:
            record_b_factors(b_factor)
    b_factor = (
        None
        if b_column is None
        else puw.quantity(b_factor, unit="angstroms**2", standardized=True)
    )

    n_atoms = atom_name.shape[0]
    n_groups = group_name.shape[0]
    n_molecules = molecule_name.shape[0]
    n_entities = entity_name.shape[0]
    n_chains = chain_name.shape[0]

    tmp_item = MolSys(
        n_atoms=n_atoms,
        n_groups=n_groups,
        n_molecules=n_molecules,
        n_chains=n_chains,
        n_entities=n_entities,
    )

    tmp_item.topology.atoms["atom_name"] = atom_name
    tmp_item.topology.atoms["atom_id"] = atom_id
    for element in ("D", "T"):
        aliases = atom_type == element
        if aliases.any():
            atom_type[aliases], mass_number = normalize_atom_type(element)
            tmp_item.topology.atoms.loc[aliases, "isotope"] = mass_number
    tmp_item.topology.atoms["atom_type"] = atom_type
    tmp_item.topology.atoms["group_index"] = group_index_from_atom
    tmp_item.topology.atoms["chain_index"] = chain_index_from_atom
    if any(value is not pd.NA for value in formal_charge):
        tmp_item.chemical_states._set_chemical_state_atom_attribute(
            "formal_charge",
            pd.array(formal_charge, dtype="Int16"),
        )

    tmp_item.topology.groups["group_name"] = group_name
    tmp_item.topology.groups["group_id"] = pd.array(source_group_ids, dtype="string")
    tmp_item.topology.groups["molecule_index"] = molecule_index_from_group

    tmp_item.topology.molecules["molecule_name"] = molecule_name
    tmp_item.topology.molecules["molecule_id"] = np.arange(n_molecules, dtype=int)
    tmp_item.topology.molecules["molecule_type"] = molecule_type
    tmp_item.topology.molecules["entity_index"] = entity_index_from_molecule

    tmp_item.topology.chains["chain_name"] = chain_name
    tmp_item.topology.chains["chain_id"] = chain_id

    tmp_item.topology.entities["entity_name"] = entity_name
    tmp_item.topology.entities["entity_id"] = entity_id
    tmp_item.topology.entities["entity_type"] = entity_type

    tmp_item.structures.append(
        coordinates=coordinates,
        box=box,
        occupancy=None if np.isnan(occupancy).all() else occupancy[np.newaxis, :],
        alternate_location=aux_alternate_location,
        b_factor=b_factor,
        skip_digestion=True,
    )

    tmp_item.structures.bioassembly = bioassembly

    # Rebuild groups

    tmp_item.topology.rebuild_groups(redefine_ids=False, redefine_types=True)

    # Build bonds

    unresolved_naming_context = False
    if get_missing_bonds and len(atoms_without_bonds):
        from molsysmt._private.amino_acid_templates import inference_selection

        inference_atoms = inference_selection(tmp_item.topology, atoms_without_bonds)
        unresolved_naming_context = len(inference_atoms) < len(atoms_without_bonds)
        missing_bonds = _get_missing_bonds(
            tmp_item,
            selection=inference_atoms,
            skip_digestion=False,
        )

        if len(missing_bonds):
            bond_accumulator.extend(
                missing_bonds,
                bond_type="covalent",
                evidence="inferred",
            )

    tmp_item.chemical_states._set_chemical_state_bonds(bond_accumulator.to_dataframe())
    unassessed_tpo, tpo_record = (
        infer_tpo_bonds(tmp_item, bond_accumulator)
        if get_missing_bonds
        else (False, None)
    )
    reference_state = tmp_item.chemical_states._resolve_chemical_state()
    reference_state.connectivity_completeness = (
        "partial"
        if not get_missing_bonds
        or bond_accumulator.has_inference
        or bond_accumulator.has_conflict
        or unresolved_naming_context
        or unassessed_tpo
        else "complete"
    )
    if not inspection and captures_outputs():
        counts = (
            {}
            if reference_state.bonds.empty
            else reference_state.bonds["evidence"].value_counts()
        )
        record_conversion_result(
            "cif_connectivity",
            inference_enabled=get_missing_bonds,
            atom_axis="retained_source_sites_before_output_selection",
            declared_bond_count=int(counts.get("explicit", 0)),
            inferred_bond_count=int(counts.get("inferred", 0)),
            completeness=reference_state.connectivity_completeness,
            tpo_template=tpo_record,
        )

    # Rebuild components

    tmp_item.rebuild_components(
        redefine_indices=True,
        redefine_ids=True,
        redefine_names=True,
        redefine_types=True,
    )

    # Rebuild chains

    tmp_item.topology.rebuild_chains(
        redefine_indices=False,
        redefine_ids=False,
        redefine_types=True,
        redefine_names=False,
    )

    # Report newly declared bonds whose endpoints belong to different chains.
    atom_chain_indices = tmp_item.topology.atoms["chain_index"].to_numpy()
    cross_chain_pairs = [
        (first, second)
        for first, second in atom_pairs_bonded_by_struct_conn
        if atom_chain_indices[first] != atom_chain_indices[second]
    ]
    if cross_chain_pairs and not inspection:
        warn(
            CrossChainCovalentBondsWarning(
                molecular_system=tmp_item,
                atom_pairs=cross_chain_pairs,
                caller="molsysmt.form.mmcif_PdbxContainers_DataContainer.to_molsysmt_MolSys",
            )
        )

    # Models

    models = np.unique(atom_num_model)
    n_models = models.shape[0]

    repeated = None
    if n_models > 1:
        from ._repeated_models import repeated_models

        repeated = repeated_models(
            tmp_item, atom_num_model, models, model_structure_ids
        )
    if repeated is not None:
        tmp_item = repeated
        _record_model_chemistry(tmp_item.chemical_states, [0] * n_models, inspection)
    elif n_models > 1:
        item_per_model = []
        for model_index in models:
            aux_atom_indices = np.where(atom_num_model == model_index)[0].tolist()
            model = tmp_item.extract(atom_indices=aux_atom_indices, skip_digestion=True)
            model.structures.structure_id = np.asarray(
                [model_structure_ids[int(model_index)]], dtype=object
            )
            item_per_model.append(model)

        from molsysmt.basic import compare

        comparison = []
        for ii in range(1, n_models):
            aux = compare(
                item_per_model[0],
                item_per_model[ii],
                atom_name=True,
                atom_type=True,
                group_index=True,
                group_id=True,
                group_name=True,
                chain_index=True,
                chain_id=True,
                chain_name=True,
                component_index=True,
                # Only request identity-bearing fields. In basic.compare,
                # False requests inequality; it does not omit an attribute.
                molecule_index=True,
                molecule_name=True,
                skip_digestion=True,
            )
            comparison.append(
                aux
                and item_per_model[0]
                .topology.atoms["isotope"]
                .equals(item_per_model[ii].topology.atoms["isotope"])
            )

        if all(comparison):
            tmp_item = _combine_model_structures(item_per_model, inspection=inspection)

        else:
            if not inspection:
                warn(
                    MolecularSystemMismatchWarning(
                        caller=_CALLER,
                        n_models=n_models,
                    )
                )

            return _select_separate_models(
                item_per_model, structure_indices, atom_indices
            )

    elif n_models == 1 and model_structure_ids[int(models[0])] is not None:
        tmp_item.structures.structure_id = np.asarray(
            [model_structure_ids[int(models[0])]], dtype=object
        )

    del atom_num_model

    # Clean up

    del (
        atom_name,
        atom_id,
        atom_type,
        formal_charge,
        group_index_from_atom,
        chain_index_from_atom,
    )
    del (group_name, group_id)
    del (molecule_name, molecule_type, entity_index)
    del (chain_name, chain_id)
    del (entity_name, entity_id, entity_type)
    # Extract

    tmp_item.topology._molecules_dirty = False
    tmp_item.topology._entities_dirty = False

    tmp_item = tmp_item.extract(
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        copy_if_all=False,
        skip_digestion=True,
    )

    return tmp_item


def _select_separate_models(models, structure_indices, atom_indices):
    """Project each requested model on its own atom inventory."""
    from molsysmt._private.variables import is_all
    from molsysmt.basic._index_validation import validate_structure_indices

    selected = validate_structure_indices(
        None, structure_indices, _CALLER, count_getter=lambda _: len(models)
    )
    if selected is None or is_all(selected):
        if is_all(atom_indices):
            return models
        selected = range(len(models))
    return [
        models[index].extract(atom_indices=atom_indices, skip_digestion=True)
        for index in selected
    ]


def _combine_model_structures(models, *, inspection=False):
    """Append structures whose stable atom inventories were already aligned."""
    from molsysmt.native._table_columns import equivalent

    first, *remaining = models
    chemistry = first.chemical_states
    state_indices = [0]
    for model in remaining:
        incoming = model.chemical_states._resolve_chemical_state()
        for state_index, state in enumerate(chemistry._states):
            # Component labels are generated before model extraction. State
            # identity follows assignments, graph and graph coverage.
            if (
                state.connectivity_completeness == incoming.connectivity_completeness
                and equivalent(state.atom_attributes, incoming.atom_attributes)
                and equivalent(state.bonds, incoming.bonds)
            ):
                break
        else:
            state_index = chemistry._append_state(incoming)
        state_indices.append(state_index)
        first.structures.append_structures(model.structures)

    if chemistry.n_chemical_states > 1:
        first._set_structure_chemical_state_indices(state_indices)
    _record_model_chemistry(chemistry, state_indices, inspection)
    return first


def _record_model_chemistry(chemistry, state_indices, inspection):
    """Capture the complete model axis before the caller selects structures."""
    from molsysmt._recorda import (
        _recorded_indices,
        captures_outputs,
        record_conversion_result,
    )

    if not inspection and captures_outputs():
        record_conversion_result(
            "cif_model_chemistry",
            scope="numeric_model_order_before_output_selection",
            n_models=len(state_indices),
            n_chemical_states=chemistry.n_chemical_states,
            structure_chemical_state_indices=_recorded_indices(state_indices),
        )
