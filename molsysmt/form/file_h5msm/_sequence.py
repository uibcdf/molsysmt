"""Read the two legacy H5MSM group columns on one file handle."""

from molsysmt._private.variables import is_all


def selected_groups(item, group_indices):
    from molsysmt.form.molsysmt_H5MSMFileHandler import (
        get_group_name_from_group,
        get_group_type_from_group,
    )
    from molsysmt.native import H5MSMFileHandler

    with H5MSMFileHandler(item, io_mode="r") as handler:
        names = get_group_name_from_group(
            handler, indices=group_indices, skip_digestion=True
        )
        kinds = get_group_type_from_group(
            handler, indices=group_indices, skip_digestion=True
        )
    positions = range(len(names)) if is_all(group_indices) else group_indices
    return names, kinds, positions
