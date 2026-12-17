"""Sharing verified terminal-cap layouts for coverage and label matching."""

from copy import deepcopy
from hashlib import sha256
from importlib.resources import files


def _catalogue(name, cache, caller):
    from molsysmt.element.atom import get_atom_type_from_atom_name
    from molsysmt.element.group.terminal_capping import (
        get_group_db,
        n_terminal_capping_names,
    )

    key = ("terminal_cap_reference", name)
    if key not in cache:
        variants = get_group_db(name)["topology"]
        basename = (
            "n_terminal.json" if name in n_terminal_capping_names else "c_terminal.json"
        )
        package = "molsysmt.data.databases.terminal_cappings"
        digest = sha256(files(package).joinpath(basename).read_bytes()).hexdigest()
        resource = f"{package}/{basename}"
        elements = {
            atom: get_atom_type_from_atom_name(atom)
            for variant in variants
            for atom in variant["atoms"]
        }
        cache[key] = variants, elements, resource, digest
        from molsysmt import _ackredit

        reference = dict(
            id=f"dataset:molsysmt-terminal-cap-catalogue:{digest}",
            type="dataset",
            title="Historical MolSysMT terminal-cap atom/bond catalogue",
            url=f"https://github.com/uibcdf/molsysmt/blob/main/molsysmt/data/databases/terminal_cappings/{basename}",
            roles=["chemical_reference_data"],
        )
        with _ackredit.scope(caller) as provider:
            _ackredit.credit(provider, [reference], caller, contextual=True)
    return cache[key]


def matching_cap_names(name, source_names, target_names, edges, cache, caller):
    """Translate complete cap layouts without changing atom order or stored labels."""
    if name not in {"ACE", "NME"}:
        raise ValueError("Only ACE and NME have reviewed methyl aliases.")
    variants, _, _, _ = _catalogue(name, cache, caller)

    def layout(names):
        for variant in variants:
            if sorted(names) == sorted(variant["atoms"]):
                return variant
        raise ValueError(
            f"Require a complete catalogued {name} layout for methyl aliases."
        )

    source = layout(source_names)
    target = layout(target_names)
    if {frozenset(pair) for pair in source["bonds"]} != edges:
        raise ValueError(f"The {name} bonds do not match the cap catalogue.")
    # Use explicit methyl numbers, never order within a group or proximity.
    aliases = {key: f"H{i}" for i in (1, 2, 3) for key in (f"HH3{i}", f"{i}HH3")}
    if name == "NME":
        aliases["CH3"] = "C"
    by_role = {aliases.get(key, key): key for key in target["atoms"]}
    return [by_role[aliases.get(key, key)] for key in source_names]


def template(name, names, cache, naming_scheme):
    """Keep one agreed heavy layout without interpreting a bare cap label."""
    if naming_scheme not in ("amber", "legacy"):
        return None
    from molsysmt._private.amino_acid_templates import is_hydrogen
    from molsysmt.element.group.terminal_capping import (
        group_names,
        n_terminal_capping_names,
    )

    if name not in group_names:
        return None
    variants, elements, resource, digest = _catalogue(
        name, cache, "molsysmt.build.get_residue_chemical_coverage"
    )
    heavy_sets = [
        {atom for atom in variant["atoms"] if not is_hydrogen(atom)}
        for variant in variants
    ]
    compatible = [heavy for heavy in heavy_sets if names <= heavy]
    signatures = {frozenset(heavy) for heavy in (compatible or heavy_sets)}
    if len(signatures) != 1:
        # NME may use C or CH3. A missing methyl name cannot choose either axis.
        return None
    expected = set(next(iter(signatures)))
    candidates = [
        (index, variant)
        for index, (variant, heavy) in enumerate(zip(variants, heavy_sets))
        if heavy == expected
    ]
    return dict(
        expected=expected,
        elements=elements,
        orders=None,
        candidates=candidates,
        modified=False,
        identity=dict(
            group_name=name,
            naming_scheme=naming_scheme,
            family="terminal_capping",
            backbone_roles=["C"] if name in n_terminal_capping_names else ["N"],
            resource=resource,
            variant_indices=[index for index, _ in candidates],
            variant_sources={
                str(index): dict(resource=resource, packaged_sha256=digest)
                for index, _ in candidates
            },
            provenance=deepcopy(
                dict(packaged_sha256=digest, original_sources="unassessed")
            ),
            element_reference="standard_atom_name_mapping",
        ),
    )
