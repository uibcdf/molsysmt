# Only names that denote a whole lipid in one group imply a molecule boundary.
# Future lipid fragments can be classified without joining this subset.
_single_group_lipids = ("POPC", "DOPC", "DSPC", "DMPC")
lipid_names = list(_single_group_lipids)
