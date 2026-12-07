"""Request, find, and download dispatch CSV exports from a local journal."""

import argparse
from contextlib import closing
import json
import math
from queue import Empty, Queue
import sys

from jobs import Jobs


def process_next(jobs, notifications, interval):
    """Use a notification immediately or scan the journal after the wait interval."""
    try:
        key = notifications.get(timeout=interval)
    except Empty:
        key = jobs.scan()
    if key is not None and jobs.work(key):
        return key
    return None


def demo(jobs, other):
    """Run notified, scanned, and deleted requests using two database connections."""
    notifications = Queue()
    first = jobs.submit("north", notifications.put)
    process_next(jobs, notifications, 0.01)
    second = jobs.submit("south")
    process_next(jobs, notifications, 0.01)
    removed = jobs.submit("north")

    def delete_before_publish():
        """Delete the pending request through a separate connection during generation."""
        other.delete(removed)

    published = jobs.work(removed, delete_before_publish)
    return {"notified": other.download(first), "scanned": other.download(second),
            "deleted": other.download(removed), "deleted_published": published}


def main():
    """Execute a dispatch export command against the chosen local database."""
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("demo", "submit", "scan", "worker", "download", "delete"):
        sub = commands.add_parser(command)
        sub.add_argument("database")
        if command == "submit":
            sub.add_argument("sector", choices=["north", "south"])
        if command == "worker":
            sub.add_argument("--interval", type=float, default=1.0)
        if command in {"download", "delete"}:
            sub.add_argument("id", type=int)
    args = parser.parse_args()
    if args.command == "worker" and (not math.isfinite(args.interval) or args.interval <= 0):
        parser.error("worker interval must be positive and finite")
    jobs = Jobs(args.database)
    with closing(jobs.db):
        return execute(args, jobs)


def execute(args, jobs):
    """Run the user command and expose unavailable downloads as a failed exit."""
    if args.command == "demo":
        other = Jobs(args.database)
        try:
            print(json.dumps(demo(jobs, other), sort_keys=True))
        finally:
            other.db.close()
    elif args.command == "submit":
        print(jobs.submit(args.sector))
    elif args.command == "scan":
        key = jobs.scan()
        if key is not None and jobs.work(key):
            print(key)
    elif args.command == "worker":
        notifications = Queue()
        try:
            while True:
                key = process_next(jobs, notifications, args.interval)
                if key is not None:
                    print(key, flush=True)
        except KeyboardInterrupt:
            return 0
    elif args.command == "delete":
        jobs.delete(args.id)
    else:
        artifact = jobs.download(args.id)
        if artifact is None:
            print("report unavailable", file=sys.stderr)
            return 1
        print(artifact, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
