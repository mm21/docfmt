(usage)=
# Usage

```
docfmt --in-place --recursive src test
docfmt --check src        # exit 1 if anything would change
docfmt --diff src
```

Configure via `[tool.docfmt]` in `pyproject.toml`:

```toml
[tool.docfmt]
in-place = true
recursive = true
summary-on-own-line = true
```

| Key | Default | Meaning |
| --- | --- | --- |
| `line-length` | black's, else 88 | wrap width; 0 disables wrapping |
| `summary-on-own-line` | `false` | put the summary below the opening quotes |
| `blank-after-description` | `false` | blank line before the closing quotes |
| `force-reflow` | `false` | refill prose that already fits |
| `add-summary-period` | `false` | append a period to summaries |
| `exclude` | `[]` | path fragments to skip when recursing |
| `in-place` | `false` | write changes instead of printing a diff |
| `check` | `false` | only report files which would change |
| `diff` | `false` | print a unified diff even in in-place or check mode |
| `recursive` | `false` | recurse into directories given as arguments |

An unrecognized key in `[tool.docfmt]` or `[tool.docfmt.blank-lines]` is an
error (exit code 2), so a typo cannot silently do nothing.

Command-line flags win over the config file. `--in-place` and `--check` select
their mode outright, so either overrides a mode set in the config file; setting
both in the config file is an error.

`line-length` is left unset by default and picked up from
`[tool.black] line-length` when black is configured, falling back to 88.

Blank-line rules live in their own table. Each is a count, or `"preserve"` to
leave the author's spacing alone:

```toml
[tool.docfmt.blank-lines]
before-class = "preserve"
after-module = 1
after-class = 1
after-function = "preserve"
after-attribute = 1
```
