# Top8000 side-chain rotamer centers

The data in `top8000.json` are adapted from the Richardson Lab at Duke
University's [Top8000 rotamer central values](https://github.com/rlabduke/reference_data/tree/7b0c33dd2885380f44c49ede639d84d5e87abad9/Top8000/Top8000_rotamer_central_values).
Copyright (c) 2016–2026 David C. Richardson, Jane S. Richardson, and
contributors. The source and this derivative are available under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

Each row retains the source `rotamer`, `n`, `frequency%` and `chiN_mean`
fields. The arrays preserve the published chi means in degrees, and
the rows are sorted by descending frequency with the rotamer name as
the tie break. Each residue records the Git blob of its input CSV.
The subset contains the 17 standard residues with side-chain torsion
paths that can be rotated without breaking a covalent ring.

The frequencies are empirical, backbone-independent priors used to order
geometric candidates. The placement uses MolSysMT's bundled Amber-derived
atomic geometry, so this dataset supplies torsions and frequencies.
[Hintze et al. (2016)](https://doi.org/10.1002/prot.25039).

To regenerate the table from a local checkout that contains the pinned source
revision, run `python molsysmt/data/_make/make_side_chain_rotamers.py /path/to/reference_data`
from the MolSysMT repository root.
