Docstring formatters that rebuild the file from a token stream are prone to a
particular class of bug: edits computed against one version of the token list get
applied to another, so behavior depends on how much unrelated code precedes the
docstring being formatted. The symptom is formatting that changes when you add or
remove an unrelated class elsewhere in the file.

docfmt is built so that cannot happen:

- **Docstrings are located by AST structure**, never by token heuristics or by
  matching line contents.
- **The file is never regenerated.** Formatting produces a set of non-overlapping
  character-range replacements against the original source; everything outside a
  docstring is preserved byte-for-byte.
- **Results are verified before they are written.** Every formatted file is
  checked for AST equivalence (nothing changed but docstring contents) and for
  idempotency (`format(format(x)) == format(x)`). A failure leaves the file
  untouched and reports an internal error rather than writing a bad result.
