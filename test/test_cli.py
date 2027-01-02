import runpy
import sys
from codecs import BOM_UTF8
from importlib.metadata import version
from pathlib import Path

import pytest

from docfmt.cli import main
from docfmt.errors import InternalError

PYPROJECT = """
[tool.docfmt]
summary-on-own-line = true
"""

UNFORMATTED = '''def f():
    """Summary."""
'''

FORMATTED = '''def f():
    """
    Summary.
    """
'''


@pytest.fixture
def project(tmp_path, monkeypatch):
    (tmp_path / "pyproject.toml").write_text(PYPROJECT)
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_in_place_writes_and_returns_ok(project):
    path = project / "a.py"
    path.write_text(UNFORMATTED)

    assert main(["--in-place", str(path)]) == 0
    assert path.read_text() == FORMATTED


def test_in_place_on_formatted_file_is_a_noop(project):
    path = project / "a.py"
    path.write_text(FORMATTED)

    assert main(["--in-place", str(path)]) == 0
    assert path.read_text() == FORMATTED


def test_check_returns_one_when_changes_needed(project):
    path = project / "a.py"
    path.write_text(UNFORMATTED)

    assert main(["--check", str(path)]) == 1
    assert path.read_text() == UNFORMATTED, "check mode must not write"


def test_check_returns_zero_when_clean(project):
    path = project / "a.py"
    path.write_text(FORMATTED)

    assert main(["--check", str(path)]) == 0


def test_syntax_error_returns_error_and_leaves_file(project):
    path = project / "bad.py"
    path.write_text("def f(\n")

    assert main(["--in-place", str(path)]) == 2
    assert path.read_text() == "def f(\n"


def test_missing_file_returns_error(project):
    assert main(["--in-place", str(project / "nope.py")]) == 2


def test_recursive_collects_files(project):
    package = project / "pkg"
    package.mkdir()
    (package / "a.py").write_text(UNFORMATTED)
    (package / "b.py").write_text(UNFORMATTED)

    assert main(["--in-place", "--recursive", str(package)]) == 0
    assert (package / "a.py").read_text() == FORMATTED
    assert (package / "b.py").read_text() == FORMATTED


def test_non_recursive_skips_directories(project):
    package = project / "pkg"
    package.mkdir()
    (package / "a.py").write_text(UNFORMATTED)

    assert main(["--in-place", str(package)]) == 0
    assert (package / "a.py").read_text() == UNFORMATTED


def test_exclude_skips_paths(project):
    package = project / "pkg"
    vendor = package / "vendor"
    vendor.mkdir(parents=True)
    (package / "a.py").write_text(UNFORMATTED)
    (vendor / "b.py").write_text(UNFORMATTED)

    # -e takes a variable number of values, so the paths must precede it
    assert main(["--in-place", "-r", str(package), "-e", "vendor"]) == 0
    assert (package / "a.py").read_text() == FORMATTED
    assert (vendor / "b.py").read_text() == UNFORMATTED


def test_diff_is_printed_without_writing(project, capsys):
    path = project / "a.py"
    path.write_text(UNFORMATTED)

    assert main([str(path)]) == 0
    assert path.read_text() == UNFORMATTED

    out = capsys.readouterr().out
    assert "---" in out and "+++" in out


def test_check_lists_file_on_stderr(project, capsys):
    path = project / "a.py"
    path.write_text(UNFORMATTED)

    main(["--check", str(path)])
    assert "a.py" in capsys.readouterr().err


def test_config_is_read_from_pyproject(project):
    # summary-on-own-line comes from the config file, not the command line
    path = project / "a.py"
    path.write_text(UNFORMATTED)

    main(["--in-place", str(path)])
    assert path.read_text() == FORMATTED


def test_explicit_config_path(project, tmp_path):
    other = tmp_path / "other.toml"
    other.write_text("[tool.docfmt]\nline-length = 88\n")

    path = project / "a.py"
    path.write_text(UNFORMATTED)

    # the explicit config lacks summary-on-own-line, so the one-liner stays
    assert main(["--in-place", "--config", str(other), str(path)]) == 0
    assert path.read_text() == UNFORMATTED

    # ...whereas the project config would have expanded it
    assert main(["--in-place", str(path)]) == 0
    assert path.read_text() == FORMATTED


def test_in_place_is_read_from_config(tmp_path, monkeypatch):
    (tmp_path / "pyproject.toml").write_text(
        "[tool.docfmt]\nsummary-on-own-line = true\nin-place = true\n"
    )
    monkeypatch.chdir(tmp_path)

    path = tmp_path / "a.py"
    path.write_text(UNFORMATTED)

    assert main([str(path)]) == 0
    assert path.read_text() == FORMATTED


def test_recursive_is_read_from_config(tmp_path, monkeypatch):
    (tmp_path / "pyproject.toml").write_text(
        "[tool.docfmt]\nsummary-on-own-line = true\nin-place = true\nrecursive = true\n"
    )
    monkeypatch.chdir(tmp_path)

    package = tmp_path / "pkg"
    package.mkdir()
    (package / "a.py").write_text(UNFORMATTED)

    assert main([str(package)]) == 0
    assert (package / "a.py").read_text() == FORMATTED


def test_check_flag_overrides_configured_in_place(tmp_path, monkeypatch):
    (tmp_path / "pyproject.toml").write_text(
        "[tool.docfmt]\nsummary-on-own-line = true\nin-place = true\n"
    )
    monkeypatch.chdir(tmp_path)

    path = tmp_path / "a.py"
    path.write_text(UNFORMATTED)

    assert main(["--check", str(path)]) == 1
    assert path.read_text() == UNFORMATTED, "check mode must not write"


def test_configured_in_place_and_check_is_an_error(tmp_path, monkeypatch, capsys):
    (tmp_path / "pyproject.toml").write_text(
        "[tool.docfmt]\nin-place = true\ncheck = true\n"
    )
    monkeypatch.chdir(tmp_path)

    path = tmp_path / "a.py"
    path.write_text(UNFORMATTED)

    with pytest.raises(SystemExit):
        main([str(path)])
    assert "mutually exclusive" in capsys.readouterr().err
    assert path.read_text() == UNFORMATTED


def test_unknown_config_key_returns_error(tmp_path, monkeypatch, capsys):
    (tmp_path / "pyproject.toml").write_text("[tool.docfmt]\nreflow = true\n")
    monkeypatch.chdir(tmp_path)

    path = tmp_path / "a.py"
    path.write_text(UNFORMATTED)

    assert main(["--in-place", str(path)]) == 2
    assert "'reflow'" in capsys.readouterr().err
    assert path.read_text() == UNFORMATTED


def test_negative_line_length_is_an_error(project, capsys):
    path = project / "a.py"
    path.write_text(UNFORMATTED)

    with pytest.raises(SystemExit) as info:
        main(["--in-place", "--line-length", "-1", str(path)])

    assert info.value.code == 2
    assert "invalid line-length: -1" in capsys.readouterr().err
    assert path.read_text() == UNFORMATTED


def test_internal_error_leaves_file_and_continues(project, monkeypatch, capsys):
    import docfmt.cli as cli

    bad = project / "bad.py"
    bad.write_text("x = 1\n" + UNFORMATTED)
    good = project / "good.py"
    good.write_text(UNFORMATTED)

    original = cli.format_source_checked

    def failing(source, config):
        if source.startswith("x = 1"):
            raise InternalError("simulated")
        return original(source, config)

    monkeypatch.setattr(cli, "format_source_checked", failing)

    assert main(["--in-place", str(bad), str(good)]) == 2
    assert bad.read_text() == "x = 1\n" + UNFORMATTED
    assert good.read_text() == FORMATTED

    err = capsys.readouterr().err
    assert f"Internal error: {bad}: simulated (file left unchanged)" in err


def test_write_failure_returns_error(project, monkeypatch, capsys):
    path = project / "a.py"
    path.write_text(UNFORMATTED)

    # simulated rather than using permissions, which don't apply to root
    def failing(self, *args, **kwargs):
        raise PermissionError("read-only")

    monkeypatch.setattr(Path, "write_bytes", failing)

    assert main(["--in-place", str(path)]) == 2
    assert f"Error: {path}: read-only" in capsys.readouterr().err
    assert path.read_text() == UNFORMATTED


def test_run_as_module_exits_with_return_code(project, monkeypatch):
    path = project / "a.py"
    path.write_text(UNFORMATTED)

    monkeypatch.setattr(sys, "argv", ["docfmt", "--check", str(path)])
    # run a fresh copy, as the module is already imported
    monkeypatch.delitem(sys.modules, "docfmt.cli")

    with pytest.raises(SystemExit) as info:
        runpy.run_module("docfmt.cli", run_name="__main__")
    assert info.value.code == 1


def test_version_is_that_of_installed_package(capsys):
    with pytest.raises(SystemExit) as info:
        main(["--version"])

    assert info.value.code == 0
    assert capsys.readouterr().out == f"docfmt {version('docfmt')}\n"


def test_diff_does_not_split_lines_at_form_feed(project, capsys):
    path = project / "a.py"
    path.write_text(f"# a\fb\n{UNFORMATTED}")

    assert main([str(path)]) == 0
    assert " # a\fb\n def f():\n" in capsys.readouterr().out


@pytest.mark.parametrize("newline", ["\n", "\r\n", "\r"])
def test_line_endings_are_preserved(project, newline):
    path = project / "a.py"
    before = "# é\f\x85\u2028é\n"
    after = "    return 'é\x1cé'  # é\u2029é\n"

    def encode(text):
        return text.replace("\n", newline).encode()

    path.write_bytes(encode(before + UNFORMATTED + after))

    assert main(["--in-place", str(path)]) == 0
    assert path.read_bytes() == encode(before + FORMATTED + after)


def test_mixed_line_endings_are_preserved_outside_docstrings(project):
    path = project / "a.py"
    path.write_bytes(
        b'x = 1\r\ny = 2\n\ndef f():\n    """Summary."""\n    return 1\r\n'
    )

    assert main(["--in-place", str(path)]) == 0
    assert path.read_bytes() == (
        b"x = 1\r\ny = 2\n\ndef f():\n"
        b'    """\r\n    Summary.\r\n    """\n    return 1\r\n'
    )


@pytest.mark.parametrize("newline", ["\n", "\r\n"])
@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ('"""é."""\n', '"""\né.\n"""\n'),
        # code before the docstring on the first line
        ('é = 1; """é."""\n' + UNFORMATTED, 'é = 1; """é."""\n' + FORMATTED),
        ("# coding: utf-8\n" + UNFORMATTED, "# coding: utf-8\n" + FORMATTED),
    ],
    ids=["docstring", "code", "declaration"],
)
def test_byte_order_mark_is_kept(project, source, expected, newline):
    path = project / "a.py"

    def encode(text):
        return BOM_UTF8 + text.replace("\n", newline).encode()

    path.write_bytes(encode(source))

    assert main(["--in-place", str(path)]) == 0
    assert path.read_bytes() == encode(expected)
    assert main(["--check", str(path)]) == 0


def test_byte_order_mark_is_not_in_diff(project, capsys):
    path = project / "a.py"
    path.write_bytes(BOM_UTF8 + UNFORMATTED.encode())

    assert main([str(path)]) == 0
    out = capsys.readouterr().out
    assert " def f():\n" in out
    assert "\ufeff" not in out


@pytest.mark.parametrize(
    ("declaration", "encoding"),
    [
        ("# -*- coding: latin-1 -*-", "latin-1"),
        ("#!/usr/bin/env python\n# vim: set fileencoding=cp1252 :", "cp1252"),
    ],
)
@pytest.mark.parametrize("newline", ["\n", "\r\n", "\r"])
def test_declared_encoding_is_kept(project, declaration, encoding, newline):
    path = project / "a.py"

    def encode(text):
        text = f"{declaration}\nx = 'é'; y = 1\n{text}"
        return text.replace("Summary", "Résumé").replace("\n", newline).encode(encoding)

    path.write_bytes(encode(UNFORMATTED))

    assert main(["--in-place", str(path)]) == 0
    assert path.read_bytes() == encode(FORMATTED)


def test_declaration_outside_first_two_lines_is_ignored(project):
    path = project / "a.py"
    source = "x = 'é'\r\r# coding: latin-1\r"
    path.write_bytes((source + UNFORMATTED.replace("\n", "\r")).encode())

    assert main(["--in-place", str(path)]) == 0
    assert path.read_bytes() == (source + FORMATTED.replace("\n", "\r")).encode()


@pytest.mark.parametrize(
    "header",
    [
        pytest.param(b"# \xe9\n", id="invalid-utf-8"),
        pytest.param(b"x = 1\ny = 2\n# \xe9\n", id="invalid-utf-8-later"),
        pytest.param(b"# coding: ascii\n# \xe9\n", id="invalid-for-declared"),
        pytest.param(b"# coding: nope\n", id="unknown"),
        pytest.param(b"# coding: rot13\n", id="not-a-text-encoding"),
        pytest.param(BOM_UTF8 + b"# coding: latin-1\n", id="conflicting-mark"),
        # "+AGE-" decodes to "a", which encodes to just "a"
        pytest.param(b"# coding: utf-7\n# +AGE-\n", id="not-reversible"),
    ],
)
@pytest.mark.parametrize("mode", ["--in-place", "--check", "--diff"])
def test_undecodable_file_is_reported_and_others_continue(
    project, capsys, header, mode
):
    bad = project / "bad.py"
    bad.write_bytes(header + UNFORMATTED.encode())
    good = project / "good.py"
    good.write_text(UNFORMATTED)

    assert main([mode, str(bad), str(good)]) == 2
    assert bad.read_bytes() == header + UNFORMATTED.encode()
    assert good.read_text() == (FORMATTED if mode == "--in-place" else UNFORMATTED)

    captured = capsys.readouterr()
    assert f"Error: {bad}: Cannot decode file: " in captured.err
    if mode == "--check":
        assert str(good) in captured.err
    if mode == "--diff":
        assert str(good) in captured.out
