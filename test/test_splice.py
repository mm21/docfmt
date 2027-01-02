import ast

import pytest

from docfmt import Edit, LineIndex, apply_edits, split_lines

NON_BREAKS = ["\f", "\v", "\x1c", "\x1d", "\x1e", "\x85", "\u2028", "\u2029"]
"""
Characters which `str.splitlines()` considers line breaks, unlike Python's parser.
"""


def test_apply_edits_single():
    assert apply_edits("abcdef", [Edit(start=2, end=4, replacement="XY")]) == "abXYef"


def test_apply_edits_multiple_are_order_independent():
    edits = [
        Edit(start=4, end=5, replacement="E"),
        Edit(start=0, end=1, replacement="A"),
    ]
    assert apply_edits("abcdef", edits) == "AbcdEf"
    assert apply_edits("abcdef", list(reversed(edits))) == "AbcdEf"


def test_apply_edits_empty_is_identity():
    assert apply_edits("abc", []) == "abc"


def test_apply_edits_rejects_overlap():
    edits = [
        Edit(start=0, end=3, replacement="x"),
        Edit(start=2, end=5, replacement="y"),
    ]
    with pytest.raises(ValueError, match="Overlapping"):
        apply_edits("abcdef", edits)


def test_edit_rejects_inverted_range():
    with pytest.raises(ValueError, match="Invalid edit range"):
        Edit(start=5, end=2, replacement="")


def test_line_index_offsets():
    source = "abc\ndef\nghi\n"
    index = LineIndex(source)

    assert index.offset(1, 0) == 0
    assert index.offset(2, 0) == 4
    assert index.offset(2, 2) == 6
    assert index.line(2) == "def\n"
    assert index.line_count == 3


def test_line_index_handles_non_ascii_columns():
    # ast reports col_offset as a utf-8 byte offset, so a multi-byte character
    # must not shift the computed character offset
    source = 'x = "é"\ny = 1\n'
    index = LineIndex(source)

    assert index.offset(2, 0) == len('x = "é"\n')


def test_line_index_line_bounds():
    source = "abc\ndef\nghi"
    index = LineIndex(source)

    assert source[index.line_start(2) : index.line_end(2)] == "def\n"
    assert source[index.line_start(3) : index.line_end(3)] == "ghi"


def test_line_index_clamps_past_last_line():
    source = "abc\ndef\n"
    index = LineIndex(source)

    assert index.offset(3, 0) == len(source)
    assert index.line_start(3) == len(source)
    assert index.line_end(3) == len(source)
    assert index.line(3) == ""


@pytest.mark.parametrize("newline", ["\n", "\r\n", "\r"])
def test_split_lines_at_python_line_breaks(newline):
    lines = [f"a{newline}", newline, "b"]
    assert split_lines("".join(lines)) == lines


@pytest.mark.parametrize("char", NON_BREAKS, ids=ascii)
def test_split_lines_ignores_other_line_breaks(char):
    # str.splitlines() splits at these, but Python's own parser doesn't
    source = f"# a{char}b\nx = 1\n"
    assert split_lines(source) == [f"# a{char}b\n", "x = 1\n"]


@pytest.mark.parametrize("newline", ["\n", "\r\n", "\r"])
@pytest.mark.parametrize("char", NON_BREAKS, ids=ascii)
def test_line_index_matches_ast_positions(char, newline):
    source = newline.join([f"# a{char}b", f'x = "é{char}", name', ""])
    index = LineIndex(source)

    assign = ast.parse(source).body[0]
    assert isinstance(assign, ast.Assign)
    assert isinstance(assign.value, ast.Tuple)
    name = assign.value.elts[1]

    assert index.line_count == 2
    assert index.offset(name.lineno, name.col_offset) == source.index("name")
