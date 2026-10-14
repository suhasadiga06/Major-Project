# dataset/ -- backup of the project's recorded data

The live pipeline writes to `data/`, which is git-ignored. This folder is a
committed snapshot of it (taken 2026-10-14) so the dataset survives a lost
laptop or a new Claude account. The repo is private.

| Path | Content |
|---|---|
| `ids.db.gz` | gzip of `data/ids.db` (SQLite): 201 `attack_runs`, 33,222 `incidents`, 3,383,212 `stage_verdicts` |
| `frames/normal/<date>/*.parquet` | 10 Hz feature frames, 2026-09-15 .. 2026-10-14 (the 6 Oct and 8 Oct Kali sessions are here; 6 Oct has no `attack_runs` labels yet) |
| `frames/attacks/<date>/*.parquet` | frames recorded in the attack-subtree sessions (2026-09-17) |
| `models/stage7_rf.joblib` | the deployed Stage 7 classifier (ExtraTrees, 40 features) |

Not included, on purpose: `ids/config.local.yaml` (per-machine IPs and COM port;
regenerate with `python -m ids.netfix`).

## Refresh the snapshot (after new recordings, labelling or a retrain)

```
python dataset/snapshot.py --dry-run     # what would change
python dataset/snapshot.py               # then commit dataset/
```

It gzips `data/ids.db` through SQLite's backup API (safe to run while
`ids.run` is writing), copies new or changed parquet frames and the model, and
updates the counts and date range in this file. Snapshot files no longer
present in `data/` are left alone -- this is a backup, not a mirror.

## Restore on a new machine

```
python dataset/restore.py
```

This unzips `ids.db.gz` to `data/ids.db`, copies the frames to `data/normal` and
`data/attacks`, and the model to `data/models/`. It refuses to overwrite an
existing `data/ids.db` unless you pass `--force`.
