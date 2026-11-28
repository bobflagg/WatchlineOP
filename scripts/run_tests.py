"""Run the sub-question checks (tests/q*_*/check_*.py) in parallel and report timings.

Every check is read-only (graph and source), so they can run side by side. Output of each check is kept and printed only for failures, so
the log is short. A timing table lists the slowest checks. Any nonzero exit, error or timeout is a failure.

Usage: uv run python scripts/run_tests.py [-j N] [-k PATTERN] [--slowest N] [--timings FILE]
  -j N         workers (default JOBS env, else 4; 1 = serial)
  -k PATTERN   run only checks whose path contains PATTERN (for example q17 or q9_), repeatable
  --timeout S  kill a check after S seconds and count it as a failure (default TEST_TIMEOUT or 1800)
  --failed     rerun only the checks that failed last time (read from .test-last-failed)
  --no-gate    skip the snapshot gate (also SKIP_SNAPSHOT_GATE=1)

Snapshot gate: before any check runs, the live database and pinned BOR release are compared with tests/snapshot.yaml (the snapshot the
fixtures were derived from). A difference stops the run with one message, because the fixtures are stale; re-derive them, then `make snapshot`.
"""

import argparse
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FAILED = ROOT / ".test-last-failed"
sys.path.insert(0, str(ROOT / "scripts"))


def snapshot_gate() -> bool:
    """True when the live database and BOR pin are the snapshot the fixtures were derived from (prints why not)."""
    import yaml
    from snapshot_identity import SNAPSHOT_FILE, differences, live_identity

    if not SNAPSHOT_FILE.exists():
        print("snapshot gate: tests/snapshot.yaml is missing. Run `make snapshot` once the fixtures match the database (or --no-gate).")
        return False
    diffs = differences(yaml.safe_load(SNAPSHOT_FILE.read_text()), live_identity())
    if diffs:
        print("snapshot gate: the fixtures were derived from a different snapshot than the one now in use, so many checks would fail as stale.")
        print("\n".join(f"  {d}" for d in diffs))
        print("Re-derive the fixtures, then run `make snapshot`. To run anyway: --no-gate or SKIP_SNAPSHOT_GATE=1.")
        return False
    return True


def run(path: Path, timeout: float | None = None) -> tuple[Path, int, float, str]:
    t = time.monotonic()
    try:
        p = subprocess.run([sys.executable, str(path)], cwd=ROOT, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired as e:
        out = (e.stdout or b"").decode(errors="replace") if isinstance(e.stdout, bytes) else (e.stdout or "")
        return path, 124, time.monotonic() - t, f"{out}\nTIMEOUT: killed after {timeout:.0f}s (set --timeout or TEST_TIMEOUT)"
    return path, p.returncode, time.monotonic() - t, p.stdout + p.stderr


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("-j", type=int, default=int(os.environ.get("JOBS", "4")))
    ap.add_argument("-k", action="append", default=[])
    ap.add_argument("--timeout", type=float, default=float(os.environ.get("TEST_TIMEOUT", "1800")), help="seconds per check (default 1800)")
    ap.add_argument("--failed", action="store_true")
    ap.add_argument("--no-gate", action="store_true", help="skip the snapshot gate")
    ap.add_argument("--slowest", type=int, default=8)
    a = ap.parse_args()
    if not (a.no_gate or os.environ.get("SKIP_SNAPSHOT_GATE")) and not snapshot_gate():
        return 2
    files = sorted(ROOT.glob("tests/q*_*/check_*.py"))
    if a.failed and FAILED.exists():
        keep = set(FAILED.read_text().split())
        files = [f for f in files if str(f.relative_to(ROOT)) in keep]
    if a.k:
        files = [f for f in files if any(k in str(f) for k in a.k)]
    if not files:
        print("no checks selected")
        return 1
    t0 = time.monotonic()
    done: list[tuple[Path, int, float, str]] = []
    with ThreadPoolExecutor(max_workers=max(1, a.j)) as ex:
        for fut in as_completed([ex.submit(run, f, a.timeout) for f in files]):
            r = fut.result()
            done.append(r)
            print(f"[{len(done):>3}/{len(files)} {time.monotonic() - t0:5.0f}s] {'ok  ' if r[1] == 0 else 'FAIL'} {r[2]:6.1f}s  {r[0].relative_to(ROOT)}", flush=True)
    bad = [r for r in done if r[1] != 0]
    for path, _rc, _t, out in sorted(bad):
        print(f"\n== {path.relative_to(ROOT)}\n{out}")
    FAILED.write_text("\n".join(str(r[0].relative_to(ROOT)) for r in bad))
    print(f"\nslowest: " + ", ".join(f"{r[0].parent.name} {r[2]:.0f}s" for r in sorted(done, key=lambda r: -r[2])[: a.slowest]))
    print(f"{len(done) - len(bad)}/{len(done)} check files passed in {time.monotonic() - t0:.0f}s (sum of checks {sum(r[2] for r in done):.0f}s, {a.j} workers)")
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
