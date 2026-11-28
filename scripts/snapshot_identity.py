"""Identify the source snapshot the test fixtures were derived from, and detect when the database or the BOR release has changed.

tests/snapshot.yaml records the identity (database name, data-through dates, row counts, content fingerprints of the smaller tables, the pinned
BOR release). scripts/run_tests.py compares it with the live database before running any check, so a changed snapshot gives one clear message
instead of many failures. Read-only. Prints no credentials.

  uv run python scripts/snapshot_identity.py            # print the live identity and compare it with tests/snapshot.yaml (exit 1 if different)
  uv run python scripts/snapshot_identity.py --write    # record the live identity in tests/snapshot.yaml (after the fixtures are re-derived)

The fingerprint method is the BOR manifest's: count plus the sum of the first 60 bits of md5(row::text) per row, as numeric.
Fingerprints are computed only for tables up to FINGERPRINT_MAX_ROWS rows; larger tables are identified by their row count.
"""

import os
import sys
from pathlib import Path

import psycopg
import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
SNAPSHOT_FILE = ROOT / "tests" / "snapshot.yaml"
TABLES = [
    "pluto_latest", "hpd_registrations", "hpd_contacts", "hpd_violations", "hpd_complaints_and_problems", "hpd_litigations",
    "dos_active_corporations", "real_property_master", "real_property_parties", "real_property_legals",
]
FINGERPRINT_MAX_ROWS = 3_000_000
HEADER = (
    "# The source snapshot the test fixtures were derived from (scripts/snapshot_identity.py). scripts/run_tests.py compares it with the live\n"
    "# database and the pinned BOR release before running checks. After the database or release changes: re-derive the fixtures, then run\n"
    "# `make snapshot` to record the new identity.\n"
)


def live_identity() -> dict:
    load_dotenv(ROOT / ".env")
    url = os.environ.get("JUSTFIX_DATABASE_URL")
    if not url:
        raise SystemExit("JUSTFIX_DATABASE_URL is not set")
    sources = yaml.safe_load((ROOT / "data/sources.yaml").read_text())
    pin = sources.get("sources", sources)["bor_layers"]
    ident: dict = {"bor": {k: str(pin[k]) for k in ("release", "run_id", "snapshot_id", "schema_version", "sha256")}, "tables": {}}
    with psycopg.connect(url) as conn:
        conn.read_only = True
        ident["database"] = conn.execute("SELECT current_database()").fetchone()[0]
        ident["data_through"] = {
            "real_property_master.recordedfiled": str(conn.execute("SELECT max(recordedfiled)::date FROM real_property_master").fetchone()[0]),
            "hpd_registrations.lastregistrationdate": str(conn.execute("SELECT max(lastregistrationdate)::date FROM hpd_registrations").fetchone()[0]),
        }
        for t in TABLES:
            n = conn.execute(f'SELECT count(*) FROM public."{t}"').fetchone()[0]
            fp = None
            if n <= FINGERPRINT_MAX_ROWS:
                fp = conn.execute(f"SELECT sum(('x'||substr(md5(t::text),1,15))::bit(60)::bigint::numeric)::text FROM public.\"{t}\" t").fetchone()[0]
            ident["tables"][t] = {"rows": n, "fingerprint": fp}
    return ident


def differences(recorded: dict, live: dict) -> list[str]:
    out = []
    for key in ("database", "data_through", "bor"):
        if recorded.get(key) != live.get(key):
            out.append(f"{key}: recorded {recorded.get(key)} vs live {live.get(key)}")
    for t in sorted(set(recorded.get("tables", {})) | set(live["tables"])):
        a, b = recorded.get("tables", {}).get(t), live["tables"].get(t)
        if a != b:
            out.append(f"table {t}: recorded {a} vs live {b}")
    return out


def main() -> int:
    live = live_identity()
    if "--write" in sys.argv:
        SNAPSHOT_FILE.write_text(HEADER + yaml.safe_dump(live, sort_keys=False))
        print(f"recorded {SNAPSHOT_FILE.relative_to(ROOT)}: database {live['database']}, data through {live['data_through']}, BOR run {live['bor']['run_id']}")
        return 0
    if not SNAPSHOT_FILE.exists():
        print("tests/snapshot.yaml is missing: run `make snapshot` once the fixtures match the database")
        return 1
    diffs = differences(yaml.safe_load(SNAPSHOT_FILE.read_text()), live)
    print("\n".join(diffs) if diffs else f"snapshot matches: database {live['database']}, BOR run {live['bor']['run_id']}")
    return 1 if diffs else 0


if __name__ == "__main__":
    sys.exit(main())
