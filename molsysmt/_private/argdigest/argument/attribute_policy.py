from molsysmt._private.smonitor import ArgumentError


def digest_attribute_policy(attribute_policy, caller=None):
    """Validate the policy used for one-sided structural attributes."""

    if isinstance(attribute_policy, str) and attribute_policy in {
        "intersection",
        "strict",
    }:
        return attribute_policy
    if isinstance(attribute_policy, dict) and caller in {
        "molsysmt.basic.add.add",
        "molsysmt.build.add_missing_residues.add_missing_residues",
        "molsysmt.build.add_terminal_atoms.add_terminal_atoms",
        "molsysmt.build.apply_hydrogen_addition.apply_hydrogen_addition",
        "molsysmt.build.add_missing_terminal_cappings.add_missing_terminal_cappings",
        "molsysmt.build.add_missing_heavy_atoms.add_missing_heavy_atoms",
        "molsysmt.build.mutate.mutate",
        "molsysmt.build.add_missing_hydrogens.add_missing_hydrogens",
        "molsysmt.form.molsysmt_MolSys.add.add",
        "molsysmt.form.molsysmt_Structures.add.add",
        "molsysmt.native.molsys.add",
        "molsysmt.native.structures.add",
    }:
        from molsysmt.native._atom_attribute_projection import PARTIAL_ATOM_ATTRIBUTES

        if all(
            name in PARTIAL_ATOM_ATTRIBUTES
            and isinstance(policy, str)
            and policy == "preserve"
            for name, policy in attribute_policy.items()
        ):
            return dict(attribute_policy)
    raise ArgumentError(
        "attribute_policy",
        value=attribute_policy,
        caller=caller,
        message=None,
    )
