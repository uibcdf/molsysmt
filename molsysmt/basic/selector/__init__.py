from . import mdanalysis, mdtraj, molsysmt, vmd

## Selection Syntaxes
_dict_select = {
    "MolSysMT": molsysmt.select,
    "MDTraj": mdtraj.select,
    "MDAnalysis": mdanalysis.select,
    "VMD": vmd.select,
}

_dict_indices_to_selection = {
    "MolSysMT": molsysmt.indices_to_selection,
    "MDTraj": mdtraj.indices_to_selection,
    "MDAnalysis": mdanalysis.indices_to_selection,
    "VMD": vmd.indices_to_selection,
}
