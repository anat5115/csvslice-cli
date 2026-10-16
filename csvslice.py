"""csvslice: filter CSV rows by equality predicates and project columns."""

from __future__ import annotations

import argparse
import csv
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence, TextIO

EXIT_OK = 0
EXIT_USAGE = 2
EXIT_DATA = 3


class SliceError(Exception):
    """Raised for malformed query expressions or unusable input data."""


@dataclass(frozen=True)
class Predicate:
    """A single column=value equality check."""

    column: str
    value: str

    def matches(self, row: dict[str, str]) -> bool:
        return row.get(self.column) == self.value


def parse_predicate(expr: str) -> Predicate:
    """Turn ``status=active`` into a Predicate."""
    if "=" not in expr:
        raise SliceError(f"predicate must look like column=value: {expr!r}")
    column, _, value = expr.partition("=")
    column = column.strip()
    if not column:
        raise SliceError("predicate column is empty")
    return Predicate(column=column, value=value)


def parse_columns(spec: str) -> list[str]:
    """Split ``id,name`` into an ordered, de-duplicated column list."""
    columns: list[str] = []
    for raw in spec.split(","):
        name = raw.strip()
        if not name:
            raise SliceError(f"empty column name in {spec!r}")
        if name not in columns:
            columns.append(name)
    if not columns:
        raise SliceError("at least one column is required")
    return columns


def read_table(stream: TextIO) -> tuple[list[str], list[dict[str, str]]]:
    """Read a header and all rows from a text stream."""
    reader = csv.DictReader(stream)
    if reader.fieldnames is None:
        raise SliceError("input has no header row")
    fieldnames = [name.strip() for name in reader.fieldnames]
    rows: list[dict[str, str]] = []
    for raw in reader:
        row = {}
        for key, value in raw.items():
            if key is None:
                continue
            row[key.strip()] = value or ""
        rows.append(row)
    return fieldnames, rows


def check_columns(fieldnames: Sequence[str], columns: Iterable[str]) -> None:
    """Fail loudly when a requested column is absent from the header."""
    known = set(fieldnames)
    missing = [name for name in columns if name not in known]
    if missing:
        raise SliceError(f"unknown column(s): {', '.join(missing)}")


def select(
    rows: Iterable[dict[str, str]],
    predicate: Predicate | None,
    columns: Sequence[str],
) -> list[dict[str, str]]:
    """Filter rows by the predicate, then keep only the requested columns."""
    out: list[dict[str, str]] = []
    for row in rows:
        if predicate is not None and not predicate.matches(row):
            continue
        out.append({name: row.get(name, "") for name in columns})
    return out


def write_table(stream: TextIO, columns: Sequence[str], rows: Iterable[dict[str, str]]) -> None:
    """Emit the projected rows with a stable column order."""
    writer = csv.DictWriter(
        stream,
        fieldnames=list(columns),
        extrasaction="ignore",
        lineterminator="\n",
    )
    writer.writeheader()
    for row in rows:
        writer.writerow(row)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="csvslice",
        description="Filter CSV rows by an equality predicate and project columns.",
    )
    parser.add_argument("source", help="CSV file path, or - to read stdin")
    parser.add_argument("--where", metavar="COL=VALUE", default=None, help="keep rows where COL equals VALUE")
    parser.add_argument("--columns", metavar="A,B,C", default=None, help="columns to emit, in output order")
    return parser


def resolve_columns(args: argparse.Namespace, fieldnames: Sequence[str]) -> list[str]:
    """Pick the projection list and verify it against the header once."""
    columns = parse_columns(args.columns) if args.columns else list(fieldnames)
    check_columns(fieldnames, columns)
    return columns


def run(
    argv: Sequence[str] | None = None,
    stdin: TextIO | None = None,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
) -> int:
    """Run one invocation and return a process exit code."""
    stdin = stdin or sys.stdin
    stdout = stdout or sys.stdout
    stderr = stderr or sys.stderr
    args = build_parser().parse_args(argv)
    try:
        predicate = parse_predicate(args.where) if args.where else None
        if args.source == "-":
            fieldnames, rows = read_table(stdin)
        else:
            with Path(args.source).open(newline="", encoding="utf-8") as handle:
                fieldnames, rows = read_table(handle)
        columns = resolve_columns(args, fieldnames)
        if predicate is not None:
            check_columns(fieldnames, [predicate.column])
        write_table(stdout, columns, select(rows, predicate, columns))
    except SliceError as exc:
        print(f"csvslice: {exc}", file=stderr)
        return EXIT_DATA
    except OSError as exc:
        print(f"csvslice: {exc}", file=stderr)
        return EXIT_DATA
    return EXIT_OK


def main() -> int:
    return run()


if __name__ == "__main__":
    raise SystemExit(main())
