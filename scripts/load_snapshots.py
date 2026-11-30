"""Write one SourceSnapshot node per source into the POC graph, so answers cite each source's own cut-off from the graph.

Each node holds: sourceKey (unique, the key in data/sources.yaml), sourceTable, dataThrough (date, absent when the source has none),
dataThroughBasis (how dataThrough was measured, or why it is absent), rowCount (absent for the BOR release), database, loadedAt.
The BOR node adds borRunId, borSnapshotId, borSha256. dataThrough is measured from the source database here, never copied from
data/sources.yaml (those values are history). Cut-offs differ per source; no global date is stored.
Dates after today are excluded where the source holds source errors (litigations, DOS filings).

Safe to rerun: MERGE on sourceKey. Reads the source read-only and writes only to the POC database.
Run: uv run python scripts/load_snapshots.py
"""

import os
import sys
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from neo4j import GraphDatabase

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from watchline.bor_release import BorRelease  # noqa: E402

POC_DATABASE = "watchline"
REQUIRED_ENV = ("JUSTFIX_DATABASE_URL", "NEO4J_URI", "NEO4J_USER", "NEO4J_PASSWORD", "NEO4J_DATABASE")
CONSTRAINT = "CREATE CONSTRAINT source_snapshot_key_unique IF NOT EXISTS FOR (s:SourceSnapshot) REQUIRE s.sourceKey IS UNIQUE"

# (sourceKey, table, date column or None, extra WHERE, basis). A None column means the table has no date of its own.
SOURCES = [
    ("pluto", "pluto_latest", None, None, "no record date in the table; PLUTO release 26v1"),
    ("acris_master", "real_property_master", "recordedfiled", None, "max(recordedfiled)"),
    ("acris_parties", "real_property_parties", "goodthroughdate", None, "max(goodthroughdate)"),
    ("acris_legals", "real_property_legals", "goodthroughdate", None, "max(goodthroughdate)"),
    ("hpd_registrations", "hpd_registrations", "lastregistrationdate", None, "max(lastregistrationdate)"),
    ("hpd_contacts", "hpd_contacts", None, None, "no date column; same snapshot as hpd_registrations, whose cut-off is not copied here"),
    ("hpd_violations", "hpd_violations", "inspectiondate", None, "max(inspectiondate)"),
    ("hpd_complaints", "hpd_complaints_and_problems", "receiveddate", None, "max(receiveddate)"),
    ("hpd_litigations", "hpd_litigations", "caseopendate", "caseopendate <= current_date", "max(caseopendate), excluding dates after the load date (source errors)"),
    ("nys_corporations", "dos_active_corporations", "initialdosfilingdate", "initialdosfilingdate <= current_date", "max(initialdosfilingdate), excluding dates after the load date"),
]

MERGE = """
MERGE (s:SourceSnapshot {sourceKey: $key})
SET s.sourceTable = $table, s.dataThroughBasis = $basis, s.database = $database, s.loadedAt = datetime(),
    s.dataThrough = CASE WHEN $through IS NULL THEN null ELSE date($through) END,
    s.rowCount = $rows, s.borRunId = $run, s.borSnapshotId = $snap, s.borSha256 = $sha
"""


def main() -> int:
    load_dotenv(ROOT / ".env")
    missing = [k for k in REQUIRED_ENV if not os.environ.get(k)]
    if missing:
        print(f"missing in .env: {', '.join(missing)}", file=sys.stderr)
        return 1
    if os.environ["NEO4J_DATABASE"] != POC_DATABASE:
        print(f"refusing: NEO4J_DATABASE is not the POC database '{POC_DATABASE}'", file=sys.stderr)
        return 1
    rows = []
    with psycopg.connect(os.environ["JUSTFIX_DATABASE_URL"]) as conn:
        conn.read_only = True
        db = conn.execute("SELECT current_database()").fetchone()[0]
        for key, table, col, where, basis in SOURCES:
            n = conn.execute(f'SELECT count(*) FROM public."{table}"').fetchone()[0]
            through = None
            if col:
                w = f" WHERE {where}" if where else ""
                v = conn.execute(f'SELECT max("{col}")::date FROM public."{table}"{w}').fetchone()[0]
                through = str(v) if v else None
            rows.append(dict(key=key, table=table, basis=basis, database=db, through=through, rows=n, run=None, snap=None, sha=None))
    rel = BorRelease()
    m = rel.manifest
    rows.append(dict(key="bor_layers", table=None, basis="manifest snapshot_date of the pinned BOR release", database=db,
                     through=str(m["snapshot_date"])[:10], rows=None, run=str(m.get("run_id")), snap=str(m.get("snapshot_id")),
                     sha=rel.source["sha256"]))
    driver = GraphDatabase.driver(os.environ["NEO4J_URI"], auth=(os.environ["NEO4J_USER"], os.environ["NEO4J_PASSWORD"]))
    try:
        driver.verify_connectivity()
    except Exception as exc:
        print(f"cannot reach Neo4j ({type(exc).__name__}). Is the DBMS started in Neo4j Desktop?", file=sys.stderr)
        return 1
    with driver, driver.session(database=POC_DATABASE) as session:
        session.run(CONSTRAINT).consume()
        for r in rows:
            session.run(MERGE, **r).consume()
        got = session.run("MATCH (s:SourceSnapshot) RETURN count(s) AS n").single()["n"]
    for r in rows:
        print(f"{r['key']:20} through {r['through']}  rows {r['rows']}")
    if got != len(rows):
        print(f"MISMATCH: wrote {len(rows)} nodes, graph has {got}", file=sys.stderr)
        return 1
    print(f"OK: {got} SourceSnapshot nodes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
