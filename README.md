# csvslice-cli

nginx access logs exported to CSV are wide and mostly noise when you are
chasing one status code. csvslice keeps only the rows matching a single
`column=value` predicate and prints only the columns you ask for.

python -m csvslice data.csv --where status=503 --columns id,name
