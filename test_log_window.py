import json
import subprocess
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

from log_window import busiest, parse


ROOT = Path(__file__).parent


class LogWindowTests(unittest.TestCase):
    def test_errors_by_path_in_busiest_window(self):
        log = (
            '192.0.2.1 - - [23/Dec/2026:10:01:00 +0000] "GET /items?token=dummy-token HTTP/1.1" 503 84\n'
            '192.0.2.1 - - [23/Dec/2026:09:55:00 +0000] "GET /old HTTP/1.1" 500 84\n'
            '192.0.2.1 - - [23/Dec/2026:10:00:00 +0000] "GET /ok HTTP/1.1" 499 84\n'
            '192.0.2.1 - - [23/Dec/2026:10:02:00 +0000] "POST /items?page=2 HTTP/1.1" 500 84\n'
            '192.0.2.1 - - [23/Dec/2026:10:04:59 +0000] "GET /cart HTTP/1.1" 599 84\n'
            '192.0.2.1 - - [23/Dec/2026:10:05:00 +0000] "GET /next HTTP/1.1" 502 84\n'
            'broken?token=dummy-token\n'
        )
        for flag in ("--json", "--by-path"):
            with self.subTest(flag=flag):
                run = subprocess.run(
                    [sys.executable, "log_window.py", flag, "-"], cwd=ROOT,
                    input=log, capture_output=True, text=True, check=True,
                )
                self.assertNotIn("dummy-token", run.stdout + run.stderr)
                self.assertEqual(run.stderr, "Skipped malformed lines: 1\n")
                if flag == "--json":
                    self.assertEqual(json.loads(run.stdout), {
                        "start": "2026-12-23T10:00:00Z",
                        "end": "2026-12-23T10:05:00Z",
                        "requests": 4,
                        "errors_5xx": 3,
                        "errors_by_path": {"/items": 2, "/cart": 1},
                    })
                else:
                    self.assertTrue(run.stdout.endswith("5xx responses: 3\n  2 /items\n  1 /cart\n"))

    def test_json_without_errors(self):
        run = subprocess.run(
            [sys.executable, "log_window.py", "--json", "-"], cwd=ROOT,
            input='192.0.2.1 - - [01/Jan/2027:00:00:00 +0000] "GET / HTTP/1.1" 200 12\n',
            capture_output=True, text=True, check=True,
        )
        report = json.loads(run.stdout)
        self.assertEqual(report["errors_5xx"], 0)
        self.assertEqual(report["errors_by_path"], {})

    def test_absolute_url_and_missing_request(self):
        log = (
            '192.0.2.1 - - [01/Jan/2027:00:00:00 +0000] "GET https://example.org/a?x=1 HTTP/1.1" 500 - "-" "test"\n'
            '192.0.2.2 - - [01/Jan/2027:00:00:00 +0000] "-" 502 70\n'
        )
        run = subprocess.run(
            [sys.executable, "log_window.py", "--json", "-"], cwd=ROOT,
            input=log, capture_output=True, text=True, check=True,
        )
        self.assertEqual(json.loads(run.stdout)["errors_by_path"], {"/a": 1, "(unknown)": 1})

    def test_sample(self):
        run = subprocess.run(
            [sys.executable, "log_window.py", "examples/access.txt"],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        self.assertEqual(run.stdout, (
            "2026-12-23 10:04:59 to 2026-12-23 10:09:59 UTC\n"
            "Requests: 4\n"
            "5xx responses: 2\n"
        ))
        self.assertEqual(run.stderr, "Skipped malformed lines: 1\n")

    def test_piped_api_requests(self):
        lines = (ROOT / "examples/access.txt").read_text().splitlines(keepends=True)
        run = subprocess.run(
            [sys.executable, "log_window.py", "-"], cwd=ROOT,
            input="".join(line for line in lines if " /api/" in line),
            capture_output=True, text=True, check=True,
        )
        self.assertEqual(run.stdout, (
            "2026-12-23 10:05:01 to 2026-12-23 10:10:01 UTC\n"
            "Requests: 2\n"
            "5xx responses: 2\n"
        ))
        self.assertEqual(run.stderr, "")

    def test_window_across_new_year(self):
        log = (
            '192.0.2.1 - - [31/Dec/2026:23:58:00 +0000] "GET / HTTP/1.1" 503 84\n'
            '192.0.2.2 - - [31/Dec/2026:23:59:59 +0000] "GET / HTTP/1.1" 200 120\n'
            '192.0.2.3 - - [01/Jan/2027:00:00:00 +0000] "GET / HTTP/1.1" 502 70\n'
            '192.0.2.4 - - [01/Jan/2027:00:02:59 +0000] "GET / HTTP/1.1" 200 120\n'
            '192.0.2.5 - - [01/Jan/2027:00:03:00 +0000] "GET / HTTP/1.1" 200 120\n'
        )
        run = subprocess.run(
            [sys.executable, "log_window.py", "-"], cwd=ROOT,
            input=log, capture_output=True, text=True, check=True,
        )
        self.assertEqual(run.stdout, (
            "2026-12-31 23:58:00 to 2027-01-01 00:03:00 UTC\n"
            "Requests: 4\n"
            "5xx responses: 2\n"
        ))
        self.assertEqual(run.stderr, "")

    def test_unsorted_and_expired_errors(self):
        def at(minute):
            return datetime(2026, 12, 23, 10, minute, tzinfo=timezone.utc)

        events = [(at(7), True), (at(0), True), (at(5), False), (at(5), False)]
        self.assertEqual(busiest(events), (at(5), 3, 1))

    def test_combined_log_with_offset(self):
        line = '192.0.2.1 - - [01/Jan/2027:00:02:00 +0100] "GET / HTTP/1.1" 500 - "-" "test"'
        self.assertEqual(parse(line), (datetime(2026, 12, 31, 23, 2, tzinfo=timezone.utc), True))

    def test_invalid_date(self):
        self.assertIsNone(parse('192.0.2.1 - - [32/Dec/2026:01:00:00 +0000] "GET / HTTP/1.1" 200 0'))

    def test_no_requests(self):
        run = subprocess.run(
            [sys.executable, "log_window.py", "-"], cwd=ROOT,
            input="broken\n", capture_output=True, text=True,
        )
        self.assertEqual(run.returncode, 1)
        self.assertEqual(run.stdout, "")
        self.assertIn("No valid requests found.", run.stderr)
