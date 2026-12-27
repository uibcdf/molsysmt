from molsysmt.native.mdcrd_file_handler import MDCRDFileHandler


def is_form(item):
    """Recognizing an AMBER trajectory with a bound record layout."""
    return isinstance(item, MDCRDFileHandler)
