"""Restore the committed dataset snapshot into data/ (see dataset/README.md)."""
import argparse, gzip, pathlib, shutil, sys

root = pathlib.Path(__file__).resolve().parent.parent
snap, data = root / "dataset", root / "data"

ap = argparse.ArgumentParser()
ap.add_argument("--force", action="store_true", help="overwrite an existing data/ids.db")
args = ap.parse_args()

db = data / "ids.db"
if db.exists() and not args.force:
    sys.exit(f"{db} already exists; pass --force to overwrite")
data.mkdir(exist_ok=True)
with gzip.open(snap / "ids.db.gz", "rb") as f, open(db, "wb") as g:
    shutil.copyfileobj(f, g)
for sub in ("normal", "attacks"):
    shutil.copytree(snap / "frames" / sub, data / sub, dirs_exist_ok=True)
(data / "models").mkdir(exist_ok=True)
shutil.copy2(snap / "models" / "stage7_rf.joblib", data / "models" / "stage7_rf.joblib")
print("restored into", data)
