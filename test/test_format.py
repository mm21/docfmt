from dataclasses import replace

import pytest

from docfmt import BlankLineRules, Config, format_source, format_source_checked

NON_BREAKS = ["\f", "\v", "\x1c", "\x1d", "\x1e", "\x85", "\u2028", "\u2029"]
"""
Characters which `str.splitlines()` considers line breaks, unlike Python's parser.
"""


def test_known_good_profile_is_stable_on_corpus_style(config):
    source = '''"""
Module summary.
"""

from dataclasses import dataclass


@dataclass(kw_only=True)
class Thing:
    """
    Class summary.
    """

    package: str
    """
    Import name of the package.
    """

    python: int = 3
    """
    Supported version.
    """

    @property
    def path(self) -> str:
        """
        Path to the package directory.
        """
        return ""
'''
    assert format_source(source, config) == source


def test_summary_on_own_line(config):
    source = '''def f():
    """Summary."""
'''
    expected = '''def f():
    """
    Summary.
    """
'''
    assert format_source(source, config) == expected


def test_single_quoted_docstring_normalized_to_triple(config):
    source = """def f():
    "Summary."
"""
    expected = '''def f():
    """
    Summary.
    """
'''
    assert format_source(source, config) == expected


def test_one_line_kept_without_summary_on_own_line():
    config = Config()
    source = '''def f():
    """Summary."""
'''
    assert format_source(source, config) == source


def test_long_summary_is_wrapped(config):
    source = f'''def f():
    """
    {"word " * 30}
    """
'''
    result = format_source(source, config)
    body = [line for line in result.splitlines() if line.strip() not in ('"""',)]
    assert all(len(line) <= 88 for line in body)


def test_short_paragraph_line_breaks_are_preserved(config):
    # docfmt does not refill prose that already fits; this keeps it a drop-in
    source = '''def f():
    """
    Summary.

    A short line.
    Another short line.
    """
'''
    assert format_source(source, config) == source


def test_force_reflow_refills_prose(config):
    config = replace(config, force_reflow=True)
    source = '''def f():
    """
    Summary.

    A short line.
    Another short line.
    """
'''
    result = format_source(source, config)
    assert "A short line. Another short line." in result


def test_no_text_mutation_by_default(config):
    # no trailing period added, no case change
    source = '''def f():
    """
    lowercase summary with no period
    """
'''
    assert format_source(source, config) == source


def test_add_summary_period_opt_in(config):
    config = replace(config, add_summary_period=True)
    source = '''def f():
    """
    summary
    """
'''
    assert "summary." in format_source(source, config)


def test_doctest_is_verbatim(config):
    source = '''def f():
    """
    Summary.

    >>> f()
    1
    """
'''
    assert format_source(source, config) == source


def test_field_list_is_verbatim(config):
    source = '''def f():
    """
    Summary.

    :param x: some parameter with a fairly long description that keeps going on
    :returns: something
    """
'''
    assert format_source(source, config) == source


def test_bullet_list_is_verbatim(config):
    source = '''def f():
    """
    Summary.

    - first item
    - second item
    """
'''
    assert format_source(source, config) == source


def test_docstring_without_docstrings_untouched(config):
    source = """import os

x = 1
y = 2
"""
    assert format_source(source, config) == source


def test_raw_docstring_prefix_preserved(config):
    source = '''def f():
    r"""
    Summary with \\n escape.
    """
'''
    assert format_source(source, config).startswith('def f():\n    r"""')


def test_docstring_containing_triple_quote_is_not_requoted(config):
    source = """def f():
    '''
    Contains \"\"\" inside.
    '''
"""
    assert "'''" in format_source(source, config)


def test_empty_lines_between_attribute_pairs_preserved(config):
    source = '''class Thing:
    """
    Class.
    """

    a: int
    """
    A.
    """

    b: int
    """
    B.
    """
'''
    assert format_source(source, config) == source


def test_empty_docstring_is_untouched(config):
    source = '''def f():
    """"""
'''
    assert format_source(source, config) == source


def test_whitespace_only_docstring_is_emptied(config):
    source = '''def f():
    """

    """
'''
    expected = '''def f():
    """"""
'''
    assert format_source(source, config) == expected


def test_docstring_without_summary_starts_on_own_line():
    source = '''def f():
    """- one
    - two"""
'''
    expected = '''def f():
    """
    - one
    - two
    """
'''
    assert format_source(source, Config()) == expected


def test_surrounding_blank_lines_are_removed(config):
    source = '''def f():
    """

    Summary.

    Description.

    """
'''
    expected = '''def f():
    """
    Summary.

    Description.
    """
'''
    assert format_source(source, config) == expected


def test_zero_line_length_preserves_long_lines(config):
    source = f'''def f():
    """
    {"word " * 40}end.
    """
'''
    assert format_source(source, replace(config, line_length=0)) == source
    assert format_source(source, config) != source


def test_indented_code_is_verbatim(config):
    source = '''def f():
    """
    Summary.

        first = 1
        second = 2
    """
'''
    assert format_source(source, replace(config, force_reflow=True)) == source


@pytest.mark.parametrize("char", NON_BREAKS, ids=ascii)
def test_docstring_after_unusual_character_is_formatted(config, char):
    before = f"# é{char}é\nx = 'é{char}é'\n"
    source = f'''{before}

def f():
    """Summary."""
    return "é{char}é"  # é{char}é
'''
    expected = f'''{before}

def f():
    """
    Summary.
    """
    return "é{char}é"  # é{char}é
'''
    assert format_source_checked(source, config) == expected


def test_form_feed_line_is_kept(config):
    source = '''"""Module."""
\f
class Thing:
\f
    """Class."""
\f
    a: int
'''
    expected = '''"""
Module.
"""
\f
class Thing:
\f
    """
    Class.
    """
\f
    a: int
'''
    rules = BlankLineRules(before_class=0, after_class=1, after_module=2)
    for blank_lines in (config.blank_lines, rules):
        profile = replace(config, blank_lines=blank_lines)
        assert format_source_checked(source, profile) == expected


def test_form_feed_before_docstring_is_not_repeated(config):
    source = '''def f():
\f    """Summary."""
'''
    expected = '''def f():
\f    """
    Summary.
    """
'''
    assert format_source_checked(source, config) == expected


@pytest.mark.parametrize("newline", ["\r\n", "\r"])
def test_result_is_the_same_for_any_line_ending(config, newline):
    source = '''class Thing:
    """Summary of é.

      - one
      - two

    ```
    code

    ```
    """


    a: int
'''
    profile = replace(config, blank_lines=BlankLineRules(before_class=1, after_class=1))
    expected = format_source_checked(source, profile)
    assert expected != source

    result = format_source_checked(source.replace("\n", newline), profile)
    assert result == expected.replace("\n", newline)


def test_docstring_keeps_its_own_line_ending(config):
    # the rest of the file uses another
    source = 'x = 1\r\ndef f():\n    """Summary.\n    """\n'
    expected = 'x = 1\r\ndef f():\n    """\n    Summary.\n    """\n'
    assert format_source_checked(source, config) == expected


@pytest.mark.parametrize(
    "char", ["\xa0", "\x1c", "\x85", "\u2028", "\u202f", "\u3000"], ids=ascii
)
def test_non_ascii_whitespace_is_preserved(config, char):
    # within, at the start and end of, and as the only content of lines
    source = f'''def f():
    """
    {char}Summary of 10{char}km.{char}

    {char}Some{char}prose which{char}
    continues.

    {char}

    - item{char}
    """
'''
    assert format_source_checked(source, config) == source

    # rewrapped
    expected = source.replace(f"which{char}\n    continues", f"which{char} continues")
    profile = replace(config, force_reflow=True)
    assert format_source_checked(source, profile) == expected


def test_add_summary_period_ignores_trailing_non_breaking_space(config):
    source = '''def f():
    """
    Summary.\xa0
    """
'''
    profile = replace(config, add_summary_period=True)
    assert format_source_checked(source, profile) == source
