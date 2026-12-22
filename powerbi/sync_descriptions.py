#!/usr/bin/env python3
"""Copy dbt model and column descriptions into a Power BI semantic model (TMDL).

Power BI's PostgreSQL connector ignores database comments, so descriptions written by
dbt's persist_docs never reach the model. This script reads them from dbt's
manifest.json instead and writes them as TMDL `///` description lines.

Matching:
  table  -> dbt model, via the partition's  Item="<model>"  navigation step
  column -> dbt column, via the column's  sourceColumn
so renaming tables or columns in Power BI does not break the link.

Usage (close Power BI Desktop first; it locks the files):
  python powerbi/sync_descriptions.py                      # defaults below
  python powerbi/sync_descriptions.py --manifest dbt/target/manifest.json \
      --tables powerbi/medicare-hospital-value.SemanticModel/definition/tables
  add --check to report what would change without writing.

Run `dbt docs generate` (or any dbt build) first so the manifest is current.
"""
import argparse
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DEFAULT_MANIFEST = REPO / "dbt/target/manifest.json"
DEFAULT_TABLES = REPO / "powerbi/medicare-hospital-value.SemanticModel/definition/tables"

DECL = re.compile(r"^(\t*)(table|column|measure|hierarchy|partition|annotation|calculationGroup)\b")
ITEM = re.compile(r'Item\s*=\s*"([^"]+)"')
SOURCE_COL = re.compile(r"^\t+sourceColumn:\s*(.+?)\s*$")


def load_models(manifest_path):
    manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    models = {}
    for node in manifest["nodes"].values():
        if node["resource_type"] != "model":
            continue
        name = node.get("alias") or node["name"]
        models[name] = {
            "description": node.get("description", ""),
            "columns": {c: v.get("description", "") for c, v in node["columns"].items()},
        }
    return models


def doc_lines(text, indent):
    # One /// line per line of description; blank lines dropped (TMDL ends the block on them).
    return [f"{indent}/// {ln.strip()}" for ln in text.strip().splitlines() if ln.strip()]


def sync_file(path, models):
    raw = path.read_bytes().decode("utf-8")
    eol = "\r\n" if "\r\n" in raw else "\n"
    lines = raw.split(eol)

    item = ITEM.search(raw)
    if not item or item.group(1) not in models:
        return None, f"skip {path.name}: no matching dbt model"
    model = models[item.group(1)]

    # Strip existing /// lines; they are regenerated from dbt.
    lines = [ln for ln in lines if not ln.lstrip("\t").startswith("///")]

    # Find declarations, and each column's sourceColumn.
    decls = [(i, m.group(1), m.group(2)) for i, ln in enumerate(lines) if (m := DECL.match(ln))]
    inserts = {}  # line index -> description lines to put above it
    missing = []
    for n, (i, indent, kind) in enumerate(decls):
        if kind == "table":
            if model["description"]:
                inserts[i] = doc_lines(model["description"], indent)
        elif kind == "column":
            end = decls[n + 1][0] if n + 1 < len(decls) else len(lines)
            src = next((m.group(1).strip("'\"") for ln in lines[i:end] if (m := SOURCE_COL.match(ln))), None)
            desc = model["columns"].get(src, "") if src else ""
            if desc:
                inserts[i] = doc_lines(desc, indent)
            elif src:
                missing.append(src)

    out = []
    for i, ln in enumerate(lines):
        out.extend(inserts.get(i, []))
        out.append(ln)
    new = eol.join(out)
    note = f"{path.name}: {len(inserts)} descriptions" + (f", no dbt description for {missing}" if missing else "")
    return (new if new != raw else None), note


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", default=DEFAULT_MANIFEST)
    ap.add_argument("--tables", default=DEFAULT_TABLES)
    ap.add_argument("--check", action="store_true", help="report only; exit 1 if anything would change")
    args = ap.parse_args()

    models = load_models(args.manifest)
    changed = 0
    for path in sorted(Path(args.tables).glob("*.tmdl")):
        new, note = sync_file(path, models)
        print(("would update " if args.check and new else "") + note)
        if new:
            changed += 1
            if not args.check:
                path.write_bytes(new.encode("utf-8"))
    print(f"{changed} file(s) {'need updating' if args.check else 'updated'}")
    return 1 if args.check and changed else 0


if __name__ == "__main__":
    sys.exit(main())
