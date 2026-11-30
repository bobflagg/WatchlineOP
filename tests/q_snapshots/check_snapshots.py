"""Check the SourceSnapshot nodes against the source database and the pinned BOR release. Read-only on both.

One node per source in scripts/load_snapshots.py; each dataThrough is re-measured from the source, never from a fixture. Run after `make load`.
Run: uv run python tests/q_snapshots/check_snapshots.py
"""

import os
import sys
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from neo4j import GraphDatabase

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))
from load_snapshots import SOURCES  # noqa: E402
from watchline.bor_release import BorRelease  # noqa: E402

failed = 0


def check(name, ok, detail=""):
    global failed
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else f"  ({detail})"))
    failed += 0 if ok else 1


def main() -> int:
    load_dotenv(ROOT / ".env")
    driver = GraphDatabase.driver(os.environ["NEO4J_URI"], auth=(os.environ["NEO4J_USER"], os.environ["NEO4J_PASSWORD"]))
    with driver, driver.session(database=os.environ["NEO4J_DATABASE"]) as s, psycopg.connect(os.environ["JUSTFIX_DATABASE_URL"]) as conn:
        conn.read_only = True
        nodes = {r["k"]: r for r in s.run("MATCH (n:SourceSnapshot) RETURN n.sourceKey AS k, toString(n.dataThrough) AS d, n.rowCount AS rows, n.borRunId AS run")}
        check("one node per source plus the BOR release", set(nodes) == {x[0] for x in SOURCES} | {"bor_layers"}, str(sorted(nodes)))
        for key, table, col, where, _ in SOURCES:
            n = nodes.get(key)
            if not n:
                continue
            exp = None
            if col:
                w = f" WHERE {where}" if where else ""
                v = conn.execute(f'SELECT max("{col}")::date FROM public."{table}"{w}').fetchone()[0]
                exp = str(v) if v else None
            check(f"{key}: dataThrough equals the source", n["d"] == exp, f"{n['d']} vs {exp}")
            cnt = conn.execute(f'SELECT count(*) FROM public."{table}"').fetchone()[0]
            check(f"{key}: rowCount equals the source", n["rows"] == cnt, f"{n['rows']} vs {cnt}")
        m = BorRelease().manifest
        b = nodes.get("bor_layers")
        check("bor_layers: dataThrough and run id equal the manifest", bool(b) and b["d"] == str(m["snapshot_date"])[:10] and b["run"] == str(m["run_id"]))
    print(f"{len(SOURCES) * 2 + 2 - failed}/{len(SOURCES) * 2 + 2} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
