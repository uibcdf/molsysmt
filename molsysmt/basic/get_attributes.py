from smonitor import signal

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.query_readers import with_query_readers


@signal(tags=["api", "get"])
@with_query_readers
@arg_digest()
def get_attributes(
    molecular_system,
    include_none=False,
    attribute_type="all",
    output_type="list",
    skip_digestion=False,
):
    """
    Retrieving available attributes from a molecular system.

    This function inspects the input molecular system and reports which attributes are available
    according to MolSysMT’s attribute registry. The result can be returned either as a dictionary
    mapping attribute names to booleans or as a list containing only the present attributes.


    Parameters
    ----------
    molecular_system : molecular system
        Molecular system in any supported MolSysMT format.
    include_none : bool, default=False
        Whether to include attributes whose value is `None`.
    attribute_type : str or None, default='all'
        Attribute category used to filter the comparison or result.
    output_type : str, default='list'
        Representation used for the returned result.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    dict or list
        If ``output_type == 'dictionary'``: dictionary with attribute names as keys and
        booleans as values indicating availability. If ``output_type == 'list'``: list with the names of attributes
        present.


    Raises
    ------
    NotSupportedFormError
        If the input molecular system has an unsupported form.
    ArgumentError
        If input arguments are invalid or inconsistent.


    Notes
    -----
    - For PDB identifiers, checking assigned observations retrieves the
      deposited entry. Use ``include_none=True`` for a local check of
      declared support without contacting RCSB.
    - For complementary inputs with a chemical formal-charge provider,
      discovery excludes the standalone mechanical formal-charge column.
    - For an MDTraj HDF5 path or reader, field discovery checks the stored
      datasets and embedded topology without reading trajectory records.
      With ``include_none=True``, optional fields are listed even if absent.
    - An H5MSM path shares one reader across this attribute inventory. A
      later call reads the file again. Stored state-dependent values follow
      the reference state. Use ``get`` to request another state.
    - Supported molecular-system forms are summarized in :ref:`Introduction_Forms`.
    - Selection strings must follow one of the syntaxes described in
      :ref:`Introduction_Selection`.


    See Also
    --------
    :func:`molsysmt.basic.has_attribute`
        Check whether a specific attribute exists in a molecular system.
    :func:`molsysmt.basic.get_form`
        Retrieve the form of a molecular system.
    :func:`molsysmt.basic.get` :
        Retrieve attribute values from a molecular system.


    Examples
    --------
    >>> import molsysmt as msm
    >>> molsys = msm.convert(msm.systems['T4 lysozyme L99A']['181l.h5msm'])
    >>> attributes = msm.get_attributes(molsys, output_type='dictionary')
    >>> attributes['box']
    True
    >>> attributes['forcefield']
    False
    >>> output = msm.get_attributes(molsys, output_type='list')
    >>> isinstance(output, list)
    True
    >>> 'molecule_id' in output
    True
    >>> 'forcefield' in output
    False


    .. admonition:: Tutorial with more examples

       See the following tutorial for a practical demonstration of how to use this function,
       along with additional examples:
       :ref:`Tutorial_Get_attributes`.

    .. versionadded:: 1.0.0
    """

    from molsysmt.attribute.attributes import attributes as _all_attributes
    from molsysmt.form import _dict_modules

    from . import get_form

    if not isinstance(molecular_system, (list, tuple)):
        molecular_system = [molecular_system]

    from contextlib import nullcontext

    from molsysmt._private.h5msm import has_h5msm_path

    scope = nullcontext()
    if has_h5msm_path(molecular_system):
        from molsysmt.form.file_h5msm._modular_query import query_scope

        scope = query_scope(molecular_system)
    with scope:
        forms_in = get_form(molecular_system)

        if attribute_type == "all":
            output = {ii: False for ii in _all_attributes}
        else:
            output = {
                ii: False
                for ii in _all_attributes
                if _all_attributes[ii][attribute_type]
            }

        from molsysmt._private.mechanics_parameters import formal_charge_sources

        charge_sources = formal_charge_sources(forms_in)
        for form_in, item in zip(forms_in, molecular_system):
            adapter = _dict_modules[form_in]
            discover = getattr(adapter, "_present_attributes", None)
            if discover is not None and not include_none:
                requested = {
                    key
                    for key, enabled in adapter.attributes.items()
                    if enabled and key in output
                }
                for key in discover(item, requested):
                    output[key] = True
                continue
            for key, value in adapter.attributes.items():
                if key == "formal_charge" and form_in not in charge_sources:
                    continue
                if value and key in output:
                    if _dict_modules[form_in].has_attribute(
                        item, key, include_none=include_none, skip_digestion=True
                    ):
                        output[key] = value

    if output_type == "dictionary":
        return output
    elif output_type == "list":
        return [att for att in output if output[att]]
