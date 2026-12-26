from molsysmt._private.argdigest.record_metadata import record_text


def digest_description(description, caller=None):
    return record_text(description, "description", caller)
