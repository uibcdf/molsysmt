"""Preserve serial labels shared by resident MDTraj forms."""


def identifier(label):
    """Keep an integer where the spelling survives a round trip."""
    if label is None:
        return None
    try:
        number = int(label)
    except ValueError:
        return label
    return number if str(number) == str(label) else label
