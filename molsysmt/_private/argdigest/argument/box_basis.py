from molsysmt._private.smonitor import ArgumentChoiceError


def digest_box_basis(box_basis, caller=None):
    choices = ("preserve", "reduce")
    if isinstance(box_basis, str) and box_basis in choices:
        return box_basis
    raise ArgumentChoiceError("box_basis", box_basis, choices, caller=caller)
