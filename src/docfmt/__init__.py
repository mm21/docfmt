"""
Reliable docstring formatter.

Docstrings are located via `ast` structure and rewritten by surgical text splices, so
everything outside a docstring is preserved byte-for-byte. Results are verified for AST
equivalence and idempotency before being written.
"""

__submodules__ = [
    "errors",
    "splice",
    "config",
    "discovery",
    "wrap",
    "interior",
    "gates",
    "formatter",
    "cli",
]

# isort: off
# <AUTOGEN_INIT>
from .errors import (
    DocfmtError,
    ParseError,
    InternalError,
)
from .splice import (
    Edit,
    apply_edits,
    split_lines,
    LineIndex,
)
from .config import (
    DEFAULT_LINE_LENGTH,
    PRESERVE,
    BlankLines,
    BlankLineRules,
    Config,
    find_config_file,
    load_table,
    config_from_table,
)
from .discovery import (
    DocstringKind,
    StringLiteral,
    DocstringSite,
    parse_string_literal,
    iter_docstring_nodes,
    discover,
)
from .wrap import (
    tokenize_atoms,
    wrap_paragraph,
)
from .interior import (
    BlockKind,
    Block,
    parse_blocks,
    format_literal,
)
from .gates import (
    structural_signature,
    assert_ast_equivalent,
)
from .formatter import (
    format_source,
    format_source_checked,
)
from .cli import (
    main,
)

__all__ = [
    "DocfmtError",
    "ParseError",
    "InternalError",
    "Edit",
    "apply_edits",
    "split_lines",
    "LineIndex",
    "DEFAULT_LINE_LENGTH",
    "PRESERVE",
    "BlankLines",
    "BlankLineRules",
    "Config",
    "find_config_file",
    "load_table",
    "config_from_table",
    "DocstringKind",
    "StringLiteral",
    "DocstringSite",
    "parse_string_literal",
    "iter_docstring_nodes",
    "discover",
    "tokenize_atoms",
    "wrap_paragraph",
    "BlockKind",
    "Block",
    "parse_blocks",
    "format_literal",
    "structural_signature",
    "assert_ast_equivalent",
    "format_source",
    "format_source_checked",
    "main",
]
# </AUTOGEN_INIT>
