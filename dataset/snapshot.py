"""Refresh the committed dataset snapshot from data/ (the inverse of restore.py).

    python dataset/snapshot.py --dry-run     # show what would change
    python dataset/snapshot.py

Run this after any new recording, labelling or model retrain, then commit
`dataset/`. It gzips `data/ids.db` to `dataset/ids.db.gz`, copies new or changed
parquet frames, copies the Stage 7 model, and rewrites the counts table in
`dataset/README.md`. Existing snapshot files that no longer exist in `data/` are
left alone (the snapshot is a backup, not a mirror) and reported.

The database is copied through SQLite's backup API, not read as a file, so a
snapshot taken while `ids.run` is writing is still consistent.
"""
from __future__ import annotations

import argparse
import gzip
import pathlib
import re
import shutil
import sqlite3
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
SNAP, DATA = ROOT / "dataset", ROOT / "data"


def _counts(db_path: pathlib.Path) -> dict[str, int]:
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        return {t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                for t in ("attack_runs", "incidents", "stage_verdicts")}
    finally:
        con.close()


def _copy_db(dry: bool) -> dict[str, int]:
    src = DATA / "ids.db"
    if not src.exists():
        sys.exit(f"{src} not found -- nothing to snapshot (run this on the IDS laptop)")
    counts = _counts(src)
    print(f"ids.db: {counts['attack_runs']} attack_runs, {counts['incidents']} incidents, "
          f"{counts['stage_verdicts']} stage_verdicts")
    if dry:
        print(f"  would write {SNAP / 'ids.db.gz'}")
        return counts
    # Consistent copy even while the pipeline is writing (WAL mode).
    with tempfile.TemporaryDirectory() as tmp:
        tmp_db = pathlib.Path(tmp) / "ids.db"
        src_con = sqlite3.connect(f"file:{src}?mode=ro", uri=True)
        dst_con = sqlite3.connect(tmp_db)
        try:
            src_con.backup(dst_con)
        finally:
            dst_con.close()
            src_con.close()
        with open(tmp_db, "rb") as f, gzip.open(SNAP / "ids.db.gz", "wb", compresslevel=6) as g:
            shutil.copyfileobj(f, g)
    size_mb = (SNAP / "ids.db.gz").stat().st_size / 1e6
    print(f"  wrote {SNAP / 'ids.db.gz'} ({size_mb:.1f} MB)")
    return counts


def _copy_frames(dry: bool) -> tuple[list[str], int]:
    days: set[str] = set()
    new = changed = 0
    for sub in ("normal", "attacks"):
        for src in sorted((DATA / sub).glob("*/*.parquet")):
            rel = src.relative_to(DATA)
            dst = SNAP / "frames" / rel
            days.add(f"{sub}/{rel.parts[1]}")
            if not dst.exists():
                new += 1
            elif src.stat().st_size != dst.stat().st_size:
                changed += 1
            else:
                continue
            if not dry:
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
    orphans = sum(1 for p in (SNAP / "frames").glob("*/*/*.parquet")
                  if not (DATA / p.relative_to(SNAP / "frames")).exists())
    verb = "would copy" if dry else "copied"
    print(f"frames: {verb} {new} new, {changed} changed"
          + (f"; {orphans} snapshot file(s) no longer in data/ (left alone)" if orphans else ""))
    return sorted(days), new + changed


def _copy_model(dry: bool) -> None:
    src = DATA / "models" / "stage7_rf.joblib"
    if not src.exists():
        print("model: data/models/stage7_rf.joblib missing -- skipped")
        return
    dst = SNAP / "models" / "stage7_rf.joblib"
    same = dst.exists() and dst.stat().st_size == src.stat().st_size
    print(f"model: {'unchanged' if same else ('would copy' if dry else 'copied')}")
    if not same and not dry:
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)


def _update_readme(counts: dict[str, int], days: list[str], dry: bool) -> None:
    """Keep the README's counts and date range honest, since they are the thing
    a future reader trusts without checking."""
    readme = SNAP / "README.md"
    text = readme.read_text(encoding="utf-8")
    normal = [d.split("/")[1] for d in days if d.startswith("normal/")]
    span = f"{normal[0]} .. {normal[-1]}" if normal else "(none)"
    new = re.sub(r"(committed snapshot of it \(taken )[\d-]+(\))",
                 lambda m: f"{m.group(1)}{__import__('datetime').date.today().isoformat()}{m.group(2)}", text)
    new = re.sub(r"(\| `ids\.db\.gz` \|[^|]*?): [\d,]+ `attack_runs`, [\d,]+ `incidents`, [\d,]+ `stage_verdicts` \|",
                 lambda m: f"{m.group(1)}: {counts['attack_runs']:,} `attack_runs`, "
                           f"{counts['incidents']:,} `incidents`, {counts['stage_verdicts']:,} `stage_verdicts` |",
                 new)
    new = re.sub(r"(10 Hz feature frames, )[\d-]+ \.\. [\d-]+", lambda m: f"{m.group(1)}{span}", new)
    if new == text:
        print("README.md: no change needed")
        return
    print(f"README.md: {'would update' if dry else 'updated'} counts and date range ({span})")
    if not dry:
        readme.write_text(new, encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true", help="report what would change, write nothing")
    args = ap.parse_args()
    print(f"=== dataset snapshot ({'dry run' if args.dry_run else 'writing'}) ===")
    counts = _copy_db(args.dry_run)
    days, _ = _copy_frames(args.dry_run)
    _copy_model(args.dry_run)
    _update_readme(counts, days, args.dry_run)
    print("=== done ===" + ("" if args.dry_run else "  -> now commit dataset/"))


if __name__ == "__main__":
    main()
