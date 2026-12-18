"""Resolve single-source conversion targets without loading converters."""

_MOLSYS = "molsysmt.MolSys"


def canonical_target_form(to_form):
    """Identify the destination independently of the source and its adapters."""
    from molsysmt._private.h5msm import has_h5msm_path
    from molsysmt.form import _dict_modules

    if to_form in _dict_modules:
        return to_form
    # Match the writer without opening a pre-existing destination as an input.
    if has_h5msm_path(to_form):
        return "file:h5msm"
    from molsysmt.basic import get_form

    return get_form(to_form)


def h5msm_input_form(source):
    """Choose the native domain supplied to the modular writer."""
    from molsysmt.form import _dict_modules

    if not isinstance(source, str):
        return _MOLSYS
    if source in {"molsysmt.MolecularMechanics", "molsysmt.MolecularMechanicsDict"}:
        return "molsysmt.MolecularMechanics"
    routes = _dict_modules[source]._convert_to
    for domain in ("molsysmt.Structures", "molsysmt.ChemicalStates"):
        if source == domain or (_MOLSYS not in routes and domain in routes):
            return domain
    return _MOLSYS


def missing_psf_assignments(source, target):
    """An inventory alone cannot supply the working columns of a typed PSF."""
    if target == "file:psf" and source in {"molsysmt.Topology", "openmm.Topology"}:
        return ("partial_charge", "atom_ff_type")
    return ()


def conversion_targets(source, target):
    """Return the ordered destinations for a single source, without running a leg."""
    from molsysmt.form import _dict_modules

    if target == "file:h5msm":
        domain = h5msm_input_form(source)
        return (target,) if domain == source else (domain, target)
    routes = _dict_modules[source]._convert_to
    if target in routes:
        return (target,)
    if missing_psf_assignments(source, target):
        return ()
    if _MOLSYS in routes and target in _dict_modules[_MOLSYS]._convert_to:
        return (_MOLSYS, target)
    return ()
