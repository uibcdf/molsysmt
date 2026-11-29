from molsysmt._private.smonitor import ArgumentError


def digest_side_chain_method(side_chain_method, caller=None):
    if side_chain_method is None or (
        isinstance(side_chain_method, str) and side_chain_method == "rotamer"
    ):
        return side_chain_method
    raise ArgumentError("side_chain_method", value=side_chain_method, caller=caller)
