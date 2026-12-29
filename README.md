# log-window

Find the busiest five minutes in an Apache or nginx access log and count
the 5xx responses in that window. Uses the Python standard library.

```sh
python3 log_window.py examples/access.txt
```

```text
2026-12-23 10:04:59 to 2026-12-23 10:09:59 UTC
Requests: 4
5xx responses: 2
```

The sample has one malformed line. The script reports it on stderr and
keeps going. The request at 10:09:59 falls exactly five minutes after the
first one, so it belongs to the next window. Both windows have four
requests. The earlier one wins ties. All timestamps are converted to UTC,
so a window can span midnight or a change of year.

Use `-` to read from a pipe. To check just the API requests in the sample:

```sh
grep ' /api/' examples/access.txt | python3 log_window.py -
```

Both requests failed, one with a 503 and one with a 502. The busiest
window now starts at 10:05:01 UTC.

Use `--by-path` to see which paths returned 5xx responses, or `--json`
to include the same counts in a JSON report.

```sh
python3 log_window.py --by-path examples/access.txt
python3 log_window.py --json examples/access.txt
```

The sample has two failures on `/api/items`. Query strings are stripped
before counting, so `/api/items?page=2` counts toward the same path.
Requests without a usable path appear under `(unknown)`.

The script reads common or combined logs, sorts timestamps in memory and
checks a rolling window starting at each request. It exits with code 1
if there are no valid requests.

The tool loads valid requests into memory before sorting them. For large
logs, filter the input first or use a smaller log file.

Exit codes: `0` for a successful report, `1` for no valid requests, and
`2` for command-line errors. A 5xx response does not itself change the exit code.

Run the tests with `python3 -m unittest`.
