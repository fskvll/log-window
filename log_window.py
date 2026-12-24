import argparse
import re
import sys
from datetime import datetime, timedelta, timezone


WINDOW = timedelta(minutes=5)
ACCESS = re.compile(
    r'^\S+ \S+ \S+ \[([^\]]+)\] "(?:[^"\\]|\\.)*" ([1-5][0-9]{2}) (?:[0-9]+|-)(?:\s|$)'
)


def parse(line):
    match = ACCESS.match(line)
    if not match:
        return None
    timestamp, status = match.groups()
    try:
        when = datetime.strptime(timestamp, "%d/%b/%Y:%H:%M:%S %z")
    except ValueError:
        return None
    return when.astimezone(timezone.utc), status.startswith("5")


def busiest(events):
    events.sort()
    left = errors = best_count = 0
    best = None
    for right, (when, failed) in enumerate(events):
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
    parser.add_argument("log", type=argparse.FileType("r", encoding="utf-8", errors="replace"),
                        help="Apache or nginx access log, or - for stdin")
    args = parser.parse_args()
    events = []
    skipped = 0
    for line in args.log:
        event = parse(line)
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
    print(f"{start:%Y-%m-%d %H:%M:%S} to {start + WINDOW:%Y-%m-%d %H:%M:%S} UTC")
    print(f"Requests: {count}")
    print(f"5xx responses: {errors}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
