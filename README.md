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
requests. The earlier one wins ties.

Use `-` to read from a pipe. To check just the API requests in the sample:

```sh
grep ' /api/' examples/access.txt | python3 log_window.py -
```

Both requests failed, one with a 503 and one with a 502. The busiest
window now starts at 10:05:01 UTC.

The script reads common or combined logs, sorts timestamps in memory and
checks a rolling window starting at each request. It exits with code 1
if there are no valid requests.

Run the tests with `python3 -m unittest`.
