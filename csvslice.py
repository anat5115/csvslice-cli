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
