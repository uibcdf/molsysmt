from molsysmt._private.yaml_reader import is_yaml_document


def is_form(item):
    """
    Checking whether an item is an instance of form file:structures_yaml.


    Parameters
    ----------
    item : molecular system
        Argument item.

    Returns
    -------
    bool
        True if condition is satisfied, False otherwise.


    .. versionadded:: 1.0.0
    """
    return is_yaml_document(item, "structures")
