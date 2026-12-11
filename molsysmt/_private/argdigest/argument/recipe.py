from molsysmt._private.smonitor import ArgumentError


def digest_recipe(recipe, caller=None):
    if recipe is None or isinstance(recipe, dict):
        return recipe
    raise ArgumentError("recipe", value=recipe, caller=caller)
