---
summary: Preserve the final CONECT declaration in a PDB fragment without END.
issue: MolI/molsysmt#831
status: resolved
opened: 2026-12-31
closed: 2026-12-31
severity: medium
verification: reproduced
area: [form, native]
guard: tests/form/file_pdb/test_connectivity_policy.py::test_terminal_conect_without_end_preserves_the_last_distinct_pair
normative: devguide/forms_and_conversions.md
blocked_by: []
supersedes: []
---

# Reading a terminal PDB connectivity record

[BindingMT #2](https://git.uibcdf.org/MolI/bindingmt/issues/2) reported
an `IndexError` when the last record was `CONECT 1700 1694`. On Linux
with Python 3.14.10, `msm.convert(str(path), to_form="molsysmt.MolSys")`
reproduced the failure at the next line lookup in `parse_format33`.

The [PLOS supplement](https://journals.plos.org/plosone/article/file?id=10.1371%2Fjournal.pone.0269072.s001.tar&type=supplementary)
has SHA-256 `5494932d4944c392cbd345c3ae1fe887987c6e5c6f49cb69d5cc3a4cf5e7f6ef`.
Use member `Supplementary_Materials/provided_protocol/3K97_A_4CD.native.pdb`
with SHA-256 `e38f42eb7b20f0234f906879e59ec69c407cee45a3a3d8073b2a561e7d7c98ce`.

In `45447cd43` the parser gives a one-record lookahead an empty type at
EOF. The input count still ends at the last physical line. With default
settings and with `get_missing_bonds=False`, the original and a copy
ending in `END` yielded identical coordinates, 23 ordered atom IDs and
identical bond tables. The 25 explicit pairs match the serials on the
23 source lines. The file remained unchanged.

The original also declares the last pair in reverse. The regression
uses a last pair declared only once, with inference disabled. Losing
the final line fails the test even if all coordinates survive. It covers
file and text inputs, absent and present newlines, CRLF and explicit
`END`. The [DBREF check](../../../tests/native/test_pdb_split_dbref.py)
requires a format diagnostic when a mandatory second record is missing.
