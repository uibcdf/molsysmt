from ._correspondence_axes import flat_axis


def digest_query_indices(query_indices, caller=None):
    return flat_axis(query_indices, "query_indices", caller)
