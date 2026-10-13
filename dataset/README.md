# dataset/ -- backup of the project's recorded data

The live pipeline writes to `data/`, which is git-ignored. This folder is a
committed snapshot of it (taken 2026-10-13) so the dataset survives a lost
laptop or a new Claude account. The repo is private.

| Path | Content |
|---|---|
| `ids.db.gz` | gzip of `data/ids.db` (SQLite): 87 `attack_runs`, 33,077 `incidents`, 3,184,888 `stage_verdicts` |
| `frames/normal/<date>/*.parquet` | 10 Hz feature frames, 2026-09-15 .. 2026-10-13 (the 6 Oct and 8 Oct Kali sessions are here; 6 Oct has no `attack_runs` labels yet) |
| `frames/attacks/<date>/*.parquet` | frames recorded in the attack-subtree sessions (2026-09-17) |
| `models/stage7_rf.joblib` | the deployed Stage 7 classifier (ExtraTrees, 40 features) |

Not included, on purpose: `ids/config.local.yaml` (per-machine IPs and COM port;
regenerate with `python -m ids.netfix`).

## Restore on a new machine

```
python dataset/restore.py
```

This unzips `ids.db.gz` to `data/ids.db`, copies the frames to `data/normal` and
`data/attacks`, and the model to `data/models/`. It refuses to overwrite an
existing `data/ids.db` unless you pass `--force`.
