"""Reading atom-site observations and resolving deposited alternate locations."""

from typing import NamedTuple

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import FormatError
from molsysmt._recorda import captures_outputs, record_conversion_result

_CALLER = "molsysmt.form.mmcif_PdbxContainers_DataContainer.to_molsysmt_MolSys"


def _site_b_factor(value, atom_id):
    if value is None or str(value).strip() in {".", "?"}:
        return np.nan
    try:
        number = float(value)
    except (ValueError, TypeError):
        number = np.nan
    if not np.isfinite(number):
        raise FormatError(
            reason=f"Invalid _atom_site.B_iso_or_equiv {value!r} for atom ID {atom_id!r}.",
            caller=_CALLER,
        )
    return number


def atom_site_name(record, columns, field, atom_id):
    """Prefer author naming and fall back to a usable label."""
    author, label = f"auth_{field}", f"label_{field}"
    for name in (author, label):
        index = columns.get(name)
        if index is not None:
            value = record[index]
            if value is not None and str(value).strip() not in {"", ".", "?"}:
                return value
    raise FormatError(
        reason=f"_atom_site.id {atom_id!r} has neither a usable {author} nor {label}.",
        caller=_CALLER,
    )


def site_names(rows, columns, field, atom_ids):
    """Resolve the preferred column once and handle missing names per source row."""
    index = columns.get(f"auth_{field}", columns.get(f"label_{field}"))
    if index is None:
        for row, atom_id in zip(rows, atom_ids, strict=True):
            yield atom_site_name(row, columns, field, atom_id)
        return
    for position, value in enumerate(column_values(rows, index)):
        if value is None or str(value).strip() in {"", ".", "?"}:
            value = atom_site_name(rows[position], columns, field, atom_ids[position])
        yield value


class Observations(NamedTuple):
    atom_ids: np.ndarray
    coordinates: np.ndarray
    occupancy: np.ndarray
    alternate_ids: np.ndarray
    b_factor: np.ndarray


def column_values(rows, index):
    """Use decoded columns directly and fall back to provider rows."""
    columns = getattr(rows, "columns", None)
    if columns is not None:
        return columns[index]
    return (row[index] for row in rows)


def read_observations(rows, columns):
    """Read source rows in order, keeping numeric coordinates and B in angstrom units."""
    ids = columns["id"]
    x, y, z = (columns[f"Cartn_{axis}"] for axis in "xyz")
    alt = columns["label_alt_id"]
    occ = columns.get("occupancy")
    bf = columns.get("B_iso_or_equiv")

    if hasattr(rows, "columns"):
        from molsysmt import _rust

        if hasattr(_rust, "_cif_site_observations"):
            data = rows.columns
            try:
                atom_ids, coordinates, occupancy, b_factor = (
                    _rust._cif_site_observations(
                        data[ids],
                        [data[x], data[y], data[z]],
                        data[occ] if occ is not None else None,
                        data[bf] if bf is not None else None,
                    )
                )
            except (ValueError, TypeError, OverflowError) as error:
                raise FormatError(reason=str(error), caller=_CALLER) from error
            rows.projection_engine = "rust"
            return Observations(
                np.asarray(atom_ids, dtype=object),
                coordinates,
                occupancy,
                np.asarray(data[alt], dtype=object),
                b_factor[np.newaxis, :],
            )

    coordinates = np.empty((1, len(rows), 3), dtype=float)
    for axis, field in enumerate((x, y, z)):
        coordinates[0, :, axis] = np.fromiter(
            column_values(rows, field), dtype=float, count=len(rows)
        )
    atom_ids = np.fromiter(
        map(str, column_values(rows, ids)), dtype=object, count=len(rows)
    )
    alternate_ids = np.fromiter(column_values(rows, alt), dtype=object, count=len(rows))
    occupancy = np.full(len(rows), np.nan)
    if occ is not None:
        for index, value in enumerate(column_values(rows, occ)):
            if value is not None and str(value).strip() not in {"", ".", "?"}:
                occupancy[index] = float(value)

    b_factor = np.full((1, len(rows)), np.nan)
    if bf is not None:
        for index, value in enumerate(column_values(rows, bf)):
            b_factor[0, index] = _site_b_factor(value, atom_ids[index])

    return Observations(atom_ids, coordinates, occupancy, alternate_ids, b_factor)


def author_group_id(record, columns):
    """Form the deposited group label and indicate whether it has an insertion code."""
    group_id = record[columns["auth_seq_id"]]
    insertion = record[columns["pdbx_PDB_ins_code"]]
    if insertion not in {".", "?"}:
        return str(group_id) + insertion, True
    return group_id, False


def choose_primary_sites(variant_indices, site_keys, occupancy, alternate_ids):
    """Group variants by site and choose the primary row using deposited occupancy."""
    sites = {}
    for index, key in zip(variant_indices, site_keys, strict=True):
        sites.setdefault(key, []).append(index)
    primary_sites = {}
    for rows in sites.values():
        site_occupancy = occupancy[rows]
        known = np.flatnonzero(np.isfinite(site_occupancy))
        if known.size:
            best = known[
                np.isclose(site_occupancy[known], np.max(site_occupancy[known]))
            ]
            label_a = best[alternate_ids[rows][best] == "A"]
            primary = rows[label_a[0] if label_a.size else best[0]]
        else:
            primary = rows[0]
        primary_sites[primary] = rows
    return primary_sites


def retained_site_indices(n_atoms, primary_sites):
    """Return the canonical atom axis and the alternate source rows it omits."""
    dropped = [
        index
        for primary, rows in primary_sites.items()
        for index in rows
        if index != primary
    ]
    return np.setdiff1d(np.arange(n_atoms), dropped), dropped


def alternate_payload(primary_sites, retained, observations):
    """Place the source variants on the retained atom axis."""
    output = {}
    index_map = {old: new for new, old in enumerate(retained)}
    for primary, rows in primary_sites.items():
        output[index_map[primary]] = {
            "location_id": observations.alternate_ids[rows],
            "occupancy": observations.occupancy[rows],
            "b_factor": puw.quantity(
                observations.b_factor[0, rows], "angstroms**2", standardized=True
            ),
            "atom_id": observations.atom_ids[rows],
            "coordinates": puw.quantity(
                observations.coordinates[0, rows, :], "angstroms", standardized=True
            ),
        }
    return [output]


def alternate_site_facts(primary_sites):
    return {
        "primary_policy": "highest_known_occupancy_then_A_then_source_order",
        "unknown_occupancy_policy": "first_deposited",
        "scope": "source_models_before_selection",
        "site_count": len(primary_sites),
        "variant_count": sum(len(rows) for rows in primary_sites.values()),
        "nonfirst_primary_count": sum(
            int(primary != rows[0]) for primary, rows in primary_sites.items()
        ),
    }


def b_factor_facts(b_factor):
    from molsysmt._recorda import _recorded_indices

    missing = np.flatnonzero(np.isnan(b_factor[0]))
    return {
        "atom_axis": "retained_source_sites_before_output_selection",
        "missing_count": int(missing.size),
        "missing_indices": _recorded_indices(missing),
        "source_unit": "angstrom**2",
    }


def record_alternate_sites(primary_sites):
    if captures_outputs() and primary_sites:
        record_conversion_result(
            "alternate_sites", **alternate_site_facts(primary_sites)
        )


def record_b_factors(b_factor):
    if captures_outputs():
        record_conversion_result("cif_b_factor", **b_factor_facts(b_factor))
