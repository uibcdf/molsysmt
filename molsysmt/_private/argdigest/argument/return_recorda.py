from molsysmt._private.smonitor import ArgumentError


def digest_return_recorda(return_recorda, caller=None):
    if type(return_recorda) is bool:
        return return_recorda

    raise ArgumentError("return_recorda", value=return_recorda, caller=caller)
