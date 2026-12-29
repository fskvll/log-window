import argparse
import json
import re
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit


WINDOW = timedelta(minutes=5)
ACCESS = re.compile(
    r'^\S+ \S+ \S+ \[([^\]]+)\] "((?:[^"\\]|\\.)*)" ([1-5][0-9]{2}) (?:[0-9]+|-)(?:\s|$)'
)


def request_path(request):
    fields = request.partition("?")[0].partition("#")[0].split()
    if len(fields) < 2:
        return "(unknown)"
    target = fields[1]
    if not target.isprintable():
        return "(unknown)"
    if target.startswith("/") or target == "*":
        return target
    if target.lower().startswith(("http://", "https://")):
        try:
            return urlsplit(target).path or "/"
        except ValueError:
            return "(unknown)"
    return "(unknown)"


def parse(line, *, include_path=False):
    match = ACCESS.match(line)
    if not match:
        return None
    timestamp, request, status = match.groups()
    try:
        when = datetime.strptime(timestamp, "%d/%b/%Y:%H:%M:%S %z")
    except ValueError:
        return None
    when = when.astimezone(timezone.utc)
    failed = status.startswith("5")
    if include_path:
        return when, failed, request_path(request) if failed else None
    return when, failed


def busiest(events):
    events.sort()
    left = errors = best_count = 0
    best = None
    for right, event in enumerate(events):
        when, failed = event[:2]
        errors += failed
        while when - events[left][0] >= WINDOW:
            errors -= events[left][1]
            left += 1
        count = right - left + 1
        if count > best_count:
            best_count = count
            best = events[left][0], count, errors
    return best


def main():
    parser = argparse.ArgumentParser(description="Find the busiest five minutes in an access log.")
    parser.add_argument("--json", action="store_true", help="print the report and 5xx counts by path as JSON")
    parser.add_argument("--by-path", action="store_true", help="show 5xx counts by request path")
    parser.add_argument("log", type=argparse.FileType("r", encoding="utf-8", errors="replace"),
                        help="Apache or nginx access log, or - for stdin")
    args = parser.parse_args()
    include_path = args.json or args.by_path
    events = []
    skipped = 0
    for line in args.log:
        event = parse(line, include_path=include_path)
        if event is None:
            skipped += 1
        else:
            events.append(event)

    if skipped:
        print(f"Skipped malformed lines: {skipped}", file=sys.stderr)
    if not events:
        print("No valid requests found.", file=sys.stderr)
        return 1

    start, count, errors = busiest(events)
    end = start + WINDOW
    if include_path:
        paths = Counter(path for when, failed, path in events if failed and start <= when < end)
    if args.json:
        print(json.dumps({
            "start": start.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "end": end.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "requests": count,
            "errors_5xx": errors,
            "errors_by_path": paths,
        }))
        return 0

    print(f"{start:%Y-%m-%d %H:%M:%S} to {end:%Y-%m-%d %H:%M:%S} UTC")
    print(f"Requests: {count}")
    print(f"5xx responses: {errors}")
    if args.by_path:
        for path, hits in paths.most_common():
            print(f"  {hits} {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
