"""
Command-line interface.

Exit codes:

- `0`: nothing to do, or changes were written in in-place mode
- `1`: check mode found files which would change
- `2`: an error occurred; files with errors were not modified, but others may have been
"""

from __future__ import annotations

import argparse
import difflib
import sys
import tokenize
from dataclasses import replace
from importlib.metadata import version
from pathlib import Path

from .config import Config, config_from_table, find_config_file, load_table
from .errors import DocfmtError, InternalError, ParseError
from .formatter import format_source_checked
from .splice import split_lines

__all__ = [
    "main",
]

_EXIT_OK = 0
_EXIT_WOULD_CHANGE = 1
_EXIT_ERROR = 2


def main(argv: list[str] | None = None) -> int:
    """
    Run the docfmt command line.
    """
    parser = _build_parser()
    args = parser.parse_args(argv)

    try:
        config = _load_config(args)
    except (DocfmtError, OSError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return _EXIT_ERROR

    if config.line_length < 0:
        parser.error(f"invalid line-length: {config.line_length}")
    if config.in_place and config.check:
        parser.error("in-place and check are mutually exclusive")

    paths = _collect(args.files, config.recursive, config.exclude)

    changed = False
    errored = False

    for path in paths:
        try:
            source, encoding = _read_source(path)
        except (OSError, ParseError) as exc:
            print(f"Error: {path}: {exc}", file=sys.stderr)
            errored = True
            continue

        try:
            result = format_source_checked(source, config)
        except ParseError as exc:
            print(f"Error: {path}: {exc}", file=sys.stderr)
            errored = True
            continue
        except InternalError as exc:
            print(
                f"Internal error: {path}: {exc} (file left unchanged)",
                file=sys.stderr,
            )
            errored = True
            continue

        if result == source:
            continue

        changed = True

        if config.diff or not (config.in_place or config.check):
            diff = difflib.unified_diff(
                split_lines(source),
                split_lines(result),
                fromfile=str(path),
                tofile=str(path),
            )
            sys.stdout.writelines(diff)

        if config.in_place:
            try:
                path.write_bytes(result.encode(encoding))
            except OSError as exc:
                print(f"Error: {path}: {exc}", file=sys.stderr)
                errored = True
        elif config.check:
            print(str(path), file=sys.stderr)

    if errored:
        return _EXIT_ERROR
    if config.check and changed:
        return _EXIT_WOULD_CHANGE
    return _EXIT_OK


def _read_source(path: Path) -> tuple[str, str]:
    """
    Get the text of a file and the encoding with which to write it back.

    The encoding is determined as Python does: from a byte order mark or a declaration
    such as `# coding: latin-1`, else UTF-8. Line endings are kept as they are. A byte
    order mark isn't part of the text, but is restored by the encoding.

    Raises `ParseError` if the file can't be decoded, or if encoding it again wouldn't
    restore its exact content.
    """
    data = path.read_bytes()

    try:
        # split here rather than by reading lines, which doesn't split at `\r`
        lines = iter(data.splitlines(keepends=True))
        encoding, _ = tokenize.detect_encoding(lambda: next(lines))
        source = data.decode(encoding)
        reversible = source.encode(encoding) == data
    except (SyntaxError, LookupError, UnicodeError) as exc:
        raise ParseError(f"Cannot decode file: {exc}") from exc

    if not reversible:
        raise ParseError(f"Cannot decode file: {encoding} isn't reversible")

    return source, encoding


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="docfmt", description="Format docstrings in Python source files."
    )

    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "-i",
        "--in-place",
        action="store_true",
        default=None,
        help="write changes to files instead of printing a diff",
    )
    mode.add_argument(
        "-c",
        "--check",
        action="store_true",
        default=None,
        help="only report files which would change",
    )

    parser.add_argument(
        "-d", "--diff", action="store_true", default=None, help="print a unified diff"
    )
    parser.add_argument(
        "-r",
        "--recursive",
        action="store_true",
        default=None,
        help="recurse into directories",
    )
    parser.add_argument(
        "-e", "--exclude", nargs="*", help="path fragments to skip when recursing"
    )
    parser.add_argument("--config", help="path to a configuration file")
    parser.add_argument(
        "--line-length",
        type=int,
        metavar="length",
        help="wrap docstrings at this length; 0 disables wrapping",
    )
    parser.add_argument("--summary-on-own-line", action="store_true", default=None)
    parser.add_argument("--blank-after-description", action="store_true", default=None)
    parser.add_argument("--force-reflow", action="store_true", default=None)
    parser.add_argument("--add-summary-period", action="store_true", default=None)
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {version('docfmt')}"
    )
    parser.add_argument("files", nargs="+", help="files or directories to format")

    return parser


_OVERRIDABLE = (
    "line_length",
    "summary_on_own_line",
    "blank_after_description",
    "force_reflow",
    "add_summary_period",
    "in_place",
    "check",
    "diff",
    "recursive",
)


def _load_config(args: argparse.Namespace) -> Config:
    """
    Build the effective config from the config file plus CLI overrides.

    Passing `--in-place` or `--check` selects that mode outright, so a mode configured
    in the config file does not survive alongside it.
    """
    path = Path(args.config) if args.config else find_config_file(Path.cwd())

    config = Config()

    if path is not None:
        table, black_line_length = load_table(path)
        config = config_from_table(table, black_line_length=black_line_length)

    updates = {
        name: getattr(args, name)
        for name in _OVERRIDABLE
        if getattr(args, name, None) is not None
    }
    if args.exclude:
        updates["exclude"] = tuple(args.exclude)

    if args.in_place:
        updates["check"] = False
    elif args.check:
        updates["in_place"] = False

    if updates:
        config = replace(config, **updates)

    return config


def _collect(paths: list[str], recursive: bool, exclude: tuple[str, ...]) -> list[Path]:
    """
    Expand the given paths into a sorted list of Python files.
    """
    found: list[Path] = []

    for raw in paths:
        path = Path(raw)
        if path.is_dir():
            if not recursive:
                continue
            for child in sorted(path.rglob("*.py")):
                if any(part in exclude for part in child.parts):
                    continue
                found.append(child)
        else:
            found.append(path)

    return found


if __name__ == "__main__":
    sys.exit(main())
