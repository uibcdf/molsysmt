"""Adapt only requested getters to the loaded molecular system."""

import functools
import inspect

from molsysmt._private.argdigest import arg_digest

form = "molsysviewer.View"


@functools.cache
def wrap_getter(func):
    signature = inspect.signature(func)
    has_skip = "skip_digestion" in signature.parameters

    @arg_digest(form=form)
    @functools.wraps(func)
    def wrapper(item, *args, **kwargs):
        """
        Performing wrapper on form molsysviewer.View.

        Parameters
        ----------
        item : molsysviewer.View
            Source item in molsysviewer.View form.

        Returns
        -------
        object
            Resulting object in object form.

        .. versionadded:: 1.0.0
        """
        from .to_molsysmt_MolSys import _loaded_system

        tmp_item = _loaded_system(item)
        if tmp_item is None:
            return None
        if has_skip:
            kwargs["skip_digestion"] = True
        return func(tmp_item, *args, **kwargs)

    wrapper.__signature__ = signature
    return wrapper
