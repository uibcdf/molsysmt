from molsysmt._private.smonitor import ArgumentError


def digest_view(view, caller=None):

    from molsysmt.basic import get_form

    in_form = get_form(view)

    if in_form == "molsysviewer.MolSysView":
        return view

    raise ArgumentError("view", value=view, caller=caller, message=None)
