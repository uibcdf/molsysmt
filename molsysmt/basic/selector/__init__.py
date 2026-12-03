from . import mdanalysis, mdtraj, molsysmt

## Selection Syntaxes
_dict_select = {
    "MolSysMT": molsysmt.select,
    "MDTraj": mdtraj.select,
    "MDAnalysis": mdanalysis.select,
}

_dict_indices_to_selection = {
    "MDTraj": mdtraj.indices_to_selection,
}
