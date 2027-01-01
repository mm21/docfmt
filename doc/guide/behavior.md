(behavior)=
# Behavior

docfmt normalizes docstring *layout* and never mutates author text. Adding a
trailing period is the one exception, and it is opt-in
(`--add-summary-period`).

Blank lines around docstrings are **preserved** by default. Normalization is
opt-in per position under `[tool.docfmt.blank-lines]`.

Structured content is copied verbatim and never rewrapped: fenced code blocks,
MyST directives, doctests, reST directives and field lists, tables, and lists.

## MyST directives

MyST directives nest by widening the fence, so fence *length* is significant:

````
```{note}
Test note
```
````

A block closes only on a fence of the same character with at least as many
markers and no info string, so a narrower inner fence is content:

`````
````{note}
```{warning}
Test warning
```
````
`````

Inline constructs such as `` `False`{l=python} `` are treated as unbreakable
atoms, so wrapping never splits an inline code span from its role attribute.

## Attribute docstrings

A string statement immediately following an assignment at module or class level
is an attribute docstring, including annotation-only attributes:

```python
package: str
"""
Import name of the package.
"""
```
