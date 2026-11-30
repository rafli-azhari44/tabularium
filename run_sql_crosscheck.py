#!/usr/bin/env python3
"""
TABULARIUM SQL cross-check runner (v1.0)

Runs sql/tabularium_crosscheck.sql with DuckDB:
  * the "setup" block creates typed views over data/raw/*.csv
  * every "<module>__<check>" block is saved to findings_sql/<module>__<check>.csv
  * every "summary__..." block is printed as a table
  * blocks that still have a line starting with "-- TODO" are skipped

Requirement: pip install duckdb   (inside your virtual environment)

Usage (run from the project root folder)
    python run_sql_crosscheck.py
    python validate_findings.py --findings findings_sql
"""

import argparse
import csv
import re
import sys
from pathlib import Path

try:
    import duckdb
except ImportError:
    sys.exit("DuckDB is not installed. Run: pip install duckdb")

NAME_PATTERN = re.compile(r"^--\s*name:\s*(\S+)\s*$", re.MULTILINE)
TODO_PATTERN = re.compile(r"^\s*--\s*TODO", re.MULTILINE)


def split_blocks(sql_text):
    matches = list(NAME_PATTERN.finditer(sql_text))
    blocks = []
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(sql_text)
        blocks.append((match.group(1), sql_text[match.end():end].strip()))
    return blocks


def print_table(columns, rows):
    widths = [max(len(str(c)), *(len(str(r[i])) for r in rows)) if rows else len(str(c))
              for i, c in enumerate(columns)]
    line = "  ".join(str(c).ljust(w) for c, w in zip(columns, widths))
    print(line)
    print("-" * len(line))
    for row in rows:
        print("  ".join(str(v).ljust(w) for v, w in zip(row, widths)))


def main():
    parser = argparse.ArgumentParser(description="Run the TABULARIUM SQL cross-check.")
    parser.add_argument("--sql", default="sql/tabularium_crosscheck.sql")
    parser.add_argument("--out", default="findings_sql")
    args = parser.parse_args()

    blocks = split_blocks(Path(args.sql).read_text(encoding="utf-8"))
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    saved, skipped = 0, []
    for name, body in blocks:
        if name == "setup":
            con.execute(body)
            continue
        if TODO_PATTERN.search(body):
            skipped.append(name)
            continue
        result = con.execute(body)
        columns = [d[0] for d in result.description]
        rows = result.fetchall()
        if name.startswith("summary__"):
            print(f"\n[{name}]")
            print_table(columns, rows)
            continue
        if columns[0].lower() != "id":
            sys.exit(f"Block {name} must return a first column named id")
        with (out_dir / f"{name}.csv").open("w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(["id"])
            for row in rows:
                writer.writerow([row[0]])
        print(f"{name:<52} {len(rows):>5} ids")
        saved += 1
    print(f"\nSaved {saved} check files to {out_dir}. Skipped (still TODO): {len(skipped)}")


if __name__ == "__main__":
    main()
