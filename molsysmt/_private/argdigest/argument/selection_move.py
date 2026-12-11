"""Accept an explicit moving population or the aligned component default."""


def digest_selection_move(selection_move, syntax="MolSysMT", caller=None):
    if selection_move is None:
        return None
    from .selection import digest_selection

    return digest_selection(selection_move, syntax=syntax, caller=caller)
