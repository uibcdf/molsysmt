import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError
from molsysmt._private.variables import is_all

from ._tetrahedral_geometry import signed_tetrahedral_volume_times_six

_CALLER = "molsysmt.structure.get_alpha_carbon_chirality"
_ATOM_NAMES = ("CA", "N", "C", "CB")


def _positions(indices, size, argument):
    if is_all(indices):
        return np.arange(size, dtype=np.int64)
    if indices is None or np.any(indices >= size):
        raise ArgumentError(argument, value=indices, caller=_CALLER)
    return indices


@arg_digest()
def get_alpha_carbon_chirality(
    molecular_system, group_indices="all", structure_indices="all", skip_digestion=False
):
    """Measuring the geometric handedness of peptide alpha carbons.

    Parameters
    ----------
    molecular_system : molecular system
        System with readable topology and coordinates. Assigned bonds and
        chemical states are optional.
    group_indices : int, array-like of int or 'all', default='all'
        Zero-based input group positions. Preserve order and repetitions.
    structure_indices : int, array-like of int or 'all', default='all'
        Zero-based input structure positions. Preserve order and repetitions.
    skip_digestion : bool, default=False
        Skip argument digestion for already validated inputs.

    Returns
    -------
    dict
        Source group and structure indices. `atom_indices` has one ordered
        (CA, N, C, CB) quartet per group, with -1 for an unresolved slot.
        `status`, `sign` and unit-bearing `scalar_triple_product` have shape
        (n_structures, n_groups). Status is 'l_like', 'd_like', 'coplanar',
        'achiral_glycine', 'missing_atoms', 'ambiguous_atoms',
        'nonfinite_coordinates' or 'unsupported_group'. Sign is +1 or -1
        for oriented centers and 0 otherwise. An unmeasured product is NaN.

    Raises
    ------
    ArgumentError
        If a group or structure position is invalid.
    StructuralInconsistencyError
        If topology or coordinates are absent.

    Notes
    -----
    The product is cross(N-CA, C-CA) dot (CB-CA), six times the signed
    tetrahedral volume in nm³. The coplanarity bound is 32 times machine
    epsilon times the product of the three vector lengths. The calculation
    uses the supplied Cartesian coordinates. Make each quartet whole before
    measuring structures with periodic images. The orientation convention
    describes the standard amino acids and common Amber protonation variants.

    See Also
    --------
    molsysmt.physchem.get_cip_stereochemistry
        Assigning absolute stereochemistry from chemical information.

    Examples
    --------
    >>> import molsysmt as msm
    >>> peptide = msm.build.build_peptide("AlaGly")
    >>> report = msm.structure.get_alpha_carbon_chirality(peptide)
    >>> str(report["status"][0, 1])
    'achiral_glycine'

    .. admonition:: User guide

       :ref:`Tutorial_Get_alpha_carbon_chirality`

    .. versionadded:: Unreleased
    """
    from molsysmt.basic import convert
    from molsysmt.element.group.amino_acid.codes import aa3_to_aa1
    from molsysmt.native import MolSys
    from molsysmt.topology._named_atoms import named_atoms

    native = (
        molecular_system
        if isinstance(molecular_system, MolSys)
        else convert(molecular_system, to_form="molsysmt.MolSys")
    )
    topology, structures = native.topology, native.structures
    if topology is None or structures is None or structures._coordinates is None:
        raise StructuralInconsistencyError(
            reason="Alpha-carbon chirality requires topology and coordinates.",
            caller=_CALLER,
        )
    groups = _positions(group_indices, topology.n_groups, "group_indices")
    selected = _positions(
        structure_indices, structures.n_structures, "structure_indices"
    )
    names = topology.groups["group_name"].iloc[groups]
    types = topology.groups["group_type"].iloc[groups]
    supported_names = set(aa3_to_aa1) - {"ASX", "GLX", "XAA", "XLE", "PYL", "SEC"}
    supported_names.update(("ASH", "CYM", "CYX", "GLH", "HID", "HIE", "HIP", "LYN"))
    supported = (names.isin(supported_names) & types.eq("amino acid")).to_numpy(
        dtype=bool, na_value=False
    )
    quartets = np.full((len(groups), 4), -1, dtype=np.int64)
    group_status = np.full(len(groups), "unsupported_group", dtype="U24")
    atom_table = named_atoms(topology) if supported.any() else ()
    for row in np.flatnonzero(supported):
        atoms = [atom_table[groups[row]].get(name, ()) for name in _ATOM_NAMES]
        quartets[row] = [idx[0] if len(idx) == 1 else -1 for idx in atoms]
        if names.iat[row] == "GLY":
            group_status[row] = "achiral_glycine"
        elif any(len(idx) > 1 for idx in atoms):
            group_status[row] = "ambiguous_atoms"
        elif any(len(idx) == 0 for idx in atoms):
            group_status[row] = "missing_atoms"
        else:
            group_status[row] = "coplanar"

    statuses = np.repeat(group_status[None], len(selected), axis=0)
    products = np.full(statuses.shape, np.nan)
    signs = np.zeros(statuses.shape, dtype=np.int8)
    valid = group_status == "coplanar"
    if valid.any() and len(selected):
        xyz = structures.get_coordinates(quartets[valid].ravel(), selected)
        xyz = puw.get_value(xyz, to_unit="nm").reshape(len(selected), -1, 4, 3)
        with np.errstate(invalid="ignore", over="ignore"):
            product = signed_tetrahedral_volume_times_six(xyz)
            scale = np.prod(
                np.linalg.norm(xyz[..., 1:, :] - xyz[..., :1, :], axis=-1), axis=-1
            )
        finite = np.isfinite(product) & np.isfinite(scale)
        bound = 32 * np.finfo(xyz.dtype).eps * scale
        positive = finite & (product > bound)
        negative = finite & (product < -bound)
        signs[:, valid] = positive.astype(np.int8) - negative
        products[:, valid] = np.where(finite, product, np.nan)
        statuses[:, valid] = np.select(
            (positive, negative, finite),
            ("l_like", "d_like", "coplanar"),
            default="nonfinite_coordinates",
        )
    return dict(
        group_indices=groups,
        structure_indices=selected,
        atom_indices=quartets,
        status=statuses,
        sign=signs,
        scalar_triple_product=puw.quantity(products, "nm**3"),
    )
