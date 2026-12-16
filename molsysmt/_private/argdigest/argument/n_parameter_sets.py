from ._attribute_query import digest_query_flag


def digest_n_parameter_sets(n_parameter_sets, caller=None):
    return digest_query_flag("n_parameter_sets", n_parameter_sets, caller)
