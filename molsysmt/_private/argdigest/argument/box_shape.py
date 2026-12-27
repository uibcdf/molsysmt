from molsysmt._private.smonitor import ArgumentError

_box_shape_values = [
    "cubic",
    "truncated octahedral",
    "rhombic dodecahedral",
]


def digest_box_shape(box_shape, caller=None):

    if caller == "molsysmt.basic.convert.convert":
        from molsysmt._private.argdigest.mdcrd import _box

        return _box(box_shape, caller=caller)

    if caller == "molsysmt.build.solvate.solvate" and box_shape == "rectangular":
        return box_shape

    if caller == "molsysmt.basic.get.get" or (
        caller
        and caller.endswith(("molsysmt.basic.iterator.__init__", ".iterators.__init__"))
    ):
        if isinstance(box_shape, bool):
            return box_shape
        else:
            raise ArgumentError(
                "box_shape", value=box_shape, caller=caller, message=None
            )

    if isinstance(box_shape, str):
        if box_shape.lower() in _box_shape_values:
            return box_shape.lower()

    raise ArgumentError("box_shape", value=box_shape, caller=caller, message=None)
