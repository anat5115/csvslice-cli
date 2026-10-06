# csvslice-cli

nginx access logs exported to CSV are wide and mostly noise when you are
chasing one status code. csvslice keeps only the rows that match a single
`column=value` predicate and prints only the columns you ask for, using the
Python standard library and nothing else.

## Behaviour

- `--where status=active` keeps rows whose `status` field is exactly `active`.
- Only one predicate is supported; chain with `sort` or `awk` for more.
- `--columns id,name` projects and reorders columns in the order given.
- Output column order follows `--columns`, never the input header.
- Missing columns are an error instead of empty cells.
- Header-only input yields a header-only result and exit code 0.
- Comparison is byte-exact: no trimming, no case folding, no globbing.
- `-` reads from stdin, so pipelines work without temp files.
- Duplicate names in `--columns` collapse to the first occurrence.

## Usage

    csvslice data.csv --where status=active --columns id,name

    id,name
    3,edge-a
    7,edge-b

Project without filtering:

    csvslice data.csv --columns id,status,bytes

Read from a pipe:

    cut -d, -f1-4 access.csv | csvslice - --where status=503

## Exit codes

- `0` success
- `2` bad arguments or malformed predicate
- `3` unknown column, missing header, or unreadable file

## Caveats

- Quoting is whatever the `csv` module does; ragged rows are not repaired.
- No type coercion. `bytes=1024` compares strings.
- The whole file is read into memory before anything is written.

## Tests

    python -m unittest discover -s tests -v
