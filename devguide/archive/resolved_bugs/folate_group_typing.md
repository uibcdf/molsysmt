---
summary: Keep known ligands out of amino acid selections when atom names coincide.
issue: MolI/molsysmt#826
status: resolved
opened: 2026-12-30
closed: 2026-12-31
severity: high
verification: reproduced
area: [form, native]
guard: tests/form/file_pdb/test_naming_context.py::test_folate_atom_names_do_not_establish_a_peptide
normative: devguide/ALGORITHMS.md
blocked_by: []
supersedes: []
---

# Folate in the C-alpha selection of 1RX2

[AlloMT #84](https://git.uibcdf.org/MolI/allomt/issues/84) reported an extra
C-alpha in chain A. On the deposited PDB with SHA-256
`9958d393f69be7a3eec019cb7caa33291e995feef8b3f670bfee42b0ec40ccd7`,
`msm.select(system, selection='chain_id=="A" and group_type=="amino acid" and atom_name=="CA"')`
included atom index 1292 of FOL 161, yielding 160 positions.

The PDB adapter and native reconstruction both overrode the catalogue on a
five-name match. They now share the group classifier. The default and explicit
CCD routes each return exactly author positions 1 through 159 in order.
FOL 161 and NAP 164 remain small molecules. The regression exercises text,
file and handler input, both native targets, and reconstruction independently.
