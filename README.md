# Dispatcher CSV Export

A dispatcher requests a CSV of synthetic calls and can retrieve it once the worker completes. The demo handles a notified request, a lost notification, and a request deleted while its report is being generated.

[Run and verify the demo](#run-and-verify-the-demo).

## Run and verify the demo

Use CPython 3.12.x with its SQLite module and Bash. Verified on Linux with CPython 3.12.3 and SQLite 3.45.1. In a Bash shell, start in the repository root.
The zipapp is installed as an executable in a temporary directory, and the
demo calls it from that directory.

```bash
set -euo pipefail
project=$(pwd)
demo_dir=$(mktemp -d)
trap 'rm -rf -- "$demo_dir"' EXIT
tool="$demo_dir/dispatcher-csv-export"
python3.12 -B -m zipapp src -p '/usr/bin/env python3.12' -o "$tool"
cd "$demo_dir"
"$tool" demo demo.sqlite | diff -u "$project/examples/expected.json" -
cd "$project"
python3.12 -B -m unittest discover -s tests -v
```

The comparison prints nothing. Both surviving requests have their expected CSV bytes. A request deleted after rendering began has no downloadable CSV. Run `dispatcher-csv-export worker jobs.sqlite --interval 1` for repeated scans, and press Ctrl+C to stop the worker. Use `submit`, `download`, and `delete` with that database path to manage individual requests.

## Why the CSV is stored with its request

A separate output file can outlive a removed request. The [job journal](src/jobs.py) keeps the small demo CSV in the request row and publishes through a conditional update. A persisted pending request can be found by a scan even if its notification is lost. The [tests](tests/test_cli.py) exercise the ordinary commands in separate processes.
