"""Run sql/integrity_checks.sql against an SQLite DB and print any violations."""
import sqlite3
import sys
from pathlib import Path

db_path = sys.argv[1] if len(sys.argv) > 1 else "orders.db"
sql = (Path(__file__).resolve().parent.parent / "sql" / "integrity_checks.sql").read_text()

statements = [s.strip() for s in sql.split(";") if "SELECT" in s]
conn = sqlite3.connect(db_path)
violations = 0
for stmt in statements:
    cur = conn.execute(stmt)
    rows = cur.fetchall()
    name = stmt.split("'")[1] if "'" in stmt else "check"
    if rows:
        violations += len(rows)
        print(f"FAIL  {name}: {len(rows)} row(s)")
        for r in rows:
            print("      ", r)
    else:
        print(f"PASS  {name}")
print(f"\n{violations} violating row(s) total")
sys.exit(1 if violations else 0)
