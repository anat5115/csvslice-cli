import io
import tempfile
import unittest
from pathlib import Path

import csvslice


SAMPLE = (
    "id,name,status,bytes\n"
    "3,edge-a,active,1024\n"
    "7,edge-b,active,2048\n"
    "9,edge-c,stale,0\n"
)


class PredicateTest(unittest.TestCase):
    def test_parse_keeps_value_verbatim(self):
        predicate = csvslice.parse_predicate("status=active")
        self.assertEqual(predicate.column, "status")
        self.assertEqual(predicate.value, "active")

    def test_parse_splits_on_first_equals(self):
        predicate = csvslice.parse_predicate("query=a=b")
        self.assertEqual(predicate.value, "a=b")

    def test_parse_rejects_missing_equals(self):
        with self.assertRaises(csvslice.SliceError):
            csvslice.parse_predicate("status")

    def test_parse_rejects_empty_column(self):
        with self.assertRaises(csvslice.SliceError):
            csvslice.parse_predicate("=active")

    def test_matches_missing_column_is_false(self):
        predicate = csvslice.parse_predicate("status=active")
        self.assertFalse(predicate.matches({"id": "3"}))


class ColumnsTest(unittest.TestCase):
    def test_dedupes_and_preserves_order(self):
        self.assertEqual(csvslice.parse_columns("id, name,id"), ["id", "name"])

    def test_rejects_blank_spec(self):
        with self.assertRaises(csvslice.SliceError):
            csvslice.parse_columns(" , ")


class TableTest(unittest.TestCase):
    def test_read_table_normalises_rows(self):
        fieldnames, rows = csvslice.read_table(io.StringIO(SAMPLE))
        self.assertEqual(fieldnames, ["id", "name", "status", "bytes"])
        self.assertEqual(rows[0]["name"], "edge-a")
        self.assertEqual(len(rows), 3)

    def test_select_filters_and_projects(self):
        _, rows = csvslice.read_table(io.StringIO(SAMPLE))
        predicate = csvslice.parse_predicate("status=active")
        out = csvslice.select(rows, predicate, ["id", "name"])
        self.assertEqual(
            out,
            [{"id": "3", "name": "edge-a"}, {"id": "7", "name": "edge-b"}],
        )

    def test_select_without_predicate_keeps_all(self):
        _, rows = csvslice.read_table(io.StringIO(SAMPLE))
        out = csvslice.select(rows, None, ["status"])
        self.assertEqual([row["status"] for row in out], ["active", "active", "stale"])

    def test_check_columns_lists_every_missing_name(self):
        with self.assertRaises(csvslice.SliceError) as ctx:
            csvslice.check_columns(["id"], ["id", "nope", "alsonope"])
        self.assertIn("nope, alsonope", str(ctx.exception))


class RunTest(unittest.TestCase):
    def test_run_filters_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "access.csv"
            path.write_text(SAMPLE, encoding="utf-8")
            out = io.StringIO()
            code = csvslice.run(
                [str(path), "--where", "status=active", "--columns", "id,name"],
                stdout=out,
            )
        self.assertEqual(code, csvslice.EXIT_OK)
        self.assertEqual(out.getvalue(), "id,name\n3,edge-a\n7,edge-b\n")

    def test_run_reports_unknown_column(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "access.csv"
            path.write_text(SAMPLE, encoding="utf-8")
            out = io.StringIO()
            err = io.StringIO()
            code = csvslice.run([str(path), "--columns", "id,missing"], stdout=out, stderr=err)
        self.assertEqual(code, csvslice.EXIT_DATA)
        self.assertIn("missing", err.getvalue())
        self.assertEqual(out.getvalue(), "")

    def test_run_defaults_to_all_columns(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "access.csv"
            path.write_text(SAMPLE, encoding="utf-8")
            out = io.StringIO()
            code = csvslice.run([str(path)], stdout=out)
        self.assertEqual(code, csvslice.EXIT_OK)
        self.assertTrue(out.getvalue().startswith("id,name,status,bytes\n"))

    def test_run_reads_stdin(self):
        out = io.StringIO()
        code = csvslice.run(
            ["-", "--where", "status=stale"],
            stdin=io.StringIO(SAMPLE),
            stdout=out,
        )
        self.assertEqual(code, csvslice.EXIT_OK)
        self.assertEqual(out.getvalue(), "id,name,status,bytes\n9,edge-c,stale,0\n")
