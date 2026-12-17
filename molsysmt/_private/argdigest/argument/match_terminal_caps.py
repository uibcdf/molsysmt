from molsysmt._private.smonitor import ArgumentError


def digest_match_terminal_caps(match_terminal_caps, caller=None):
    if type(match_terminal_caps) is bool:
        return match_terminal_caps
    raise ArgumentError("match_terminal_caps", value=match_terminal_caps, caller=caller)
