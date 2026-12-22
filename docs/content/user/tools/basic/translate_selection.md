(Tutorial_Translate_Selection)=
# Translate selection

*Translating a selection rule between syntaxes.*

Use {func}`molsysmt.basic.translate_selection` to reuse a query in another
selection engine. The function translates the rule without loading a system.

:::{versionadded} 1.0.0
:::

:::{admonition} API documentation
:class: dropdown

{func}`molsysmt.basic.translate_selection`
:::

## Basic usage

Translate a rule for matching atoms named `CA` in two group names.

```python
import molsysmt as msm

query = msm.translate_selection(
    'atom_name == "CA" and group_name in ["ALA", "GLY"]',
    syntax="MolSysMT",
    to_syntax="VMD",
)
assert query == "name CA and resname ALA GLY"
```

The receiver evaluates the atom and group names in its own inventory. Literal
indices still refer to positions. Keep the same positional meaning when a rule
contains them.

## Preserving Boolean grouping

MDAnalysis reads unparenthesized `and` and `or` from left to right. MolSysMT,
MDTraj and VMD give `and` higher precedence. The translated expression keeps
the grouping of the source dialect.

```python
query = msm.translate_selection(
    "name CA or name N and resname GLY", syntax="MDAnalysis", to_syntax="VMD"
)
assert query == "(name CA or name N) and resname GLY"
```

The portable profile includes exact uppercase names, non-negative atom-index
literals, `and`, `or`, `not` and parenthesized expressions. Wildcards, regular
expressions, geometry, connectivity and provider-defined shortcuts such as
`protein` raise `msm.ArgumentError`. See the
{ref}`user-foundations-support-selection-syntaxes` for the supported spellings.

To export the atoms already selected on a specific system, use
{func}`molsysmt.basic.select` with `to_syntax`.
